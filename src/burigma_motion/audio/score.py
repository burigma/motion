"""Original stereo score for films, synthesized with NumPy and arranged by sections.

    s = Score(bpm=120, duration=22, root="D")
    s.section(0, 2, "intro"); s.section(2, 14, "groove"); s.section(14, 16, "build")
    s.hit(16.0)                     # impact + sub drop + chord stab on the lock-up
    s.section(16, 22, "outro")
    s.sfx(3.0, "whoosh", gain=0.2, pan=-0.6, pan_to=0.6)
    stereo = s.render()             # (N, 2) float32 at 48 kHz

Sections: intro (filtered pad, sparse plucks), groove (kick, clap, hats, bass, arp),
build (riser, snare roll, rising filter), outro (pad + bells, no drums).
Everything is generated from code: no samples, no third-party audio.
"""

from __future__ import annotations

import math

import numpy as np

from . import SR
from .synth import sfx as make_sfx
from .synth import shaped_noise

NOTES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
# bright, modern progression (semitones from the root): Imaj9 – vi9 – IVmaj7(9) – Vsus
PROG = [[0, 4, 7, 11, 14], [-3, 0, 4, 7, 11], [-7, -3, 0, 4, 7], [-5, 0, 2, 7, 9]]


def _env(n, a, d, sustain=0.0, curve=4.0):
    t = np.arange(n, dtype=np.float32) / SR
    att = np.clip(t / max(a, 1e-4), 0, 1)
    dec = sustain + (1 - sustain) * np.exp(-curve * np.clip(t - a, 0, None) / max(d, 1e-4))
    return att * dec


def _pan(sig, p):
    p = float(np.clip(p, -1, 1))
    a = (p + 1) * math.pi / 4
    return np.stack([sig * math.cos(a), sig * math.sin(a)], 1)


class Score:
    def __init__(self, bpm: float = 120, duration: float = 20.0, root: str = "D", octave: int = 3, seed: int = 7,
                 progression=None, music_gain: float = 0.5, sfx_gain: float = 1.6):
        self.bpm, self.duration, self.seed = bpm, duration, seed
        self.music_gain, self.sfx_gain = music_gain, sfx_gain   # bed vs effects balance
        self.beat = 60.0 / bpm
        self.bar = self.beat * 4
        self.root_hz = 440.0 * 2 ** ((NOTES[root] + 12 * (octave + 1) - 69) / 12)
        self.prog = progression or PROG
        self.sections: list[tuple[float, float, str]] = []
        self.hits: list[tuple[float, float]] = []
        self.cues: list[dict] = []
        self.n = int((duration + 0.05) * SR)
        self.dry = np.zeros((self.n, 2), np.float32)
        self.send = np.zeros((self.n, 2), np.float32)
        self.pumpable = np.zeros((self.n, 2), np.float32)
        self.kicks: list[float] = []
        self.rng = np.random.default_rng(seed)

    # ---------------------------------------------------------- arrangement API
    def section(self, start: float, end: float, kind: str):
        self.sections.append((start, end, kind))
        return self

    def hit(self, t: float, strength: float = 1.0):
        self.hits.append((t, strength))
        return self

    # effect level relative to the music bed at that moment (dB); used when no explicit gain is given
    SFX_LEVEL = {"whoosh": -3.0, "swish": -4.0, "pop": -5.0, "click": -7.0, "tick": -7.0, "type": -8.0,
                 "riser": -4.0, "impact": -1.0, "chime": -3.0}

    def sfx(self, t: float, kind: str, gain: float | None = None, pan: float = 0.0, pan_to: float | None = None,
            level: float = 0.0):
        """Place an effect. With gain=None it is auto-balanced against the music bed at that moment
        (per-kind target from SFX_LEVEL, plus `level` dB trim) so effects stay audible but never dominate."""
        self.cues.append({"t": t, "sfx": kind, "gain": None if gain is None else min(0.5, gain), "pan": pan,
                          "pan_to": pan_to, "level": level})
        return self

    # ---------------------------------------------------------- helpers
    def hz(self, semi: float, octave_shift: int = 0) -> float:
        return self.root_hz * 2 ** (semi / 12 + octave_shift)

    def chord(self, t: float):
        return self.prog[int(t / self.bar) % len(self.prog)]

    def _place(self, t, stereo, bus="dry", send=0.0, pump=False):
        i0 = int(round(t * SR))
        if i0 >= self.n:
            return
        s = stereo
        if i0 < 0:
            s = s[-i0:]
            i0 = 0
        m = min(len(s), self.n - i0)
        if m <= 0:
            return
        (self.pumpable if pump else self.dry)[i0:i0 + m] += s[:m]
        if send:
            self.send[i0:i0 + m] += s[:m] * send

    # ---------------------------------------------------------- instruments
    def pad(self, t0, t1, chord, cutoff=6, gain=0.05):
        n = int((t1 - t0 + 0.8) * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        env = np.clip(tt / 0.6, 0, 1) * np.clip((t1 - t0 + 0.8 - tt) / 0.8, 0, 1)
        L = np.zeros(n, np.float32)
        R = np.zeros(n, np.float32)
        for k, semi in enumerate(chord):
            f = self.hz(semi, 1)
            for det, side in ((-0.004, 0), (0.0035, 1), (0.0, 2)):
                sig = np.zeros(n, np.float32)
                ph = self.rng.uniform(0, 6.28)
                for h in range(1, cutoff + 1):
                    sig += np.sin(2 * np.pi * f * (1 + det) * h * tt + ph * h) / (h ** 1.25)
                if side == 0:
                    L += sig
                elif side == 1:
                    R += sig
                else:
                    L += sig * 0.5
                    R += sig * 0.5
        st = np.stack([L, R], 1) * env[:, None] * gain / len(chord)
        self._place(t0, st, send=0.35, pump=True)

    def pluck(self, t, semi, octave=1, gain=0.09, pan=0.0, decay=0.35):
        n = int((decay * 3 + 0.05) * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        f = self.hz(semi, octave)
        sig = np.zeros(n, np.float32)
        for h in range(1, 9):
            sig += np.sin(2 * np.pi * f * h * tt) * np.exp(-tt * (3 + h * 2.2) / decay) / h ** 0.9
        sig *= np.clip(tt / 0.002, 0, 1)
        self._place(t, _pan(sig * gain, pan), send=0.4)

    def bell(self, t, semi, octave=2, gain=0.05, pan=0.0):
        n = int(3.0 * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        f = self.hz(semi, octave)
        sig = sum(np.sin(2 * np.pi * f * r * tt) * a * np.exp(-tt * d)
                  for r, a, d in ((1, 1.0, 1.2), (2.0, 0.45, 2.0), (3.01, 0.25, 3.2), (4.2, 0.12, 5.0)))
        sig *= np.clip(tt / 0.003, 0, 1)
        self._place(t, _pan(sig * gain, pan), send=0.6)

    def bass(self, t, semi, dur, gain=0.16):
        n = int((dur + 0.05) * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        f = self.hz(semi % 12 - 12 if semi % 12 > 5 else semi % 12, -1)
        sig = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.12 * np.sin(6 * np.pi * f * tt)
        sig = np.tanh(sig * 1.3) * _env(n, 0.005, dur * 0.8, 0.25, 3) * np.clip((dur + 0.05 - tt) / 0.04, 0, 1)
        self._place(t, _pan(sig * gain, 0), pump=True)

    def kick(self, t, gain=0.42):
        n = int(0.45 * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        f = 44 + 110 * np.exp(-tt * 28)
        sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.001, 0.32, 0, 3.2)
        click = self.rng.uniform(-1, 1, n).astype(np.float32) * _env(n, 0.0002, 0.004) * 0.3
        self._place(t, _pan((sig + click) * gain, 0))
        self.kicks.append(t)

    def clap(self, t, gain=0.12, pan=0.0):
        n = int(0.35 * SR)
        nz = shaped_noise(0.35, 1400, 1700, 1100, 0.55, self.rng, 0.1)[:n]
        e = np.zeros(n, np.float32)
        for off in (0.0, 0.011, 0.023):
            i = int(off * SR)
            e[i:] += _env(n - i, 0.0005, 0.03, 0, 3)
        e += _env(n, 0.03, 0.16, 0, 3) * 0.6
        self._place(t, _pan(nz * e * gain, pan), send=0.25)

    def hat(self, t, gain=0.035, pan=0.0, open_=False):
        n = int((0.18 if open_ else 0.05) * SR)
        w = self.rng.uniform(-1, 1, n + 1).astype(np.float32)
        sig = np.diff(w) * _env(n, 0.0004, 0.06 if open_ else 0.012, 0, 3)
        self._place(t, _pan(sig * gain, pan))

    def riser(self, t0, t1, gain=0.08):
        d = t1 - t0
        x = shaped_noise(d, 300, 7000, 8000, 0.8, self.rng, 0.98)
        n = len(x)
        tt = np.arange(n, dtype=np.float32) / SR
        e = (tt / d) ** 2.2
        st = np.stack([x * e, np.roll(x, 97) * e], 1) * gain
        self._place(t0, st, send=0.3)

    def impact(self, t, strength=1.0):
        n = int(2.2 * SR)
        tt = np.arange(n, dtype=np.float32) / SR
        boom = np.sin(2 * np.pi * np.cumsum(38 + 70 * np.exp(-tt * 9)) / SR) * _env(n, 0.002, 1.1, 0, 2.2)
        wash = shaped_noise(2.2, 5000, 2500, 900, 0.9, self.rng, 0.02)[:n] * _env(n, 0.001, 0.9, 0, 2.5)
        st = np.stack([boom * 0.3 + wash * 0.12, boom * 0.3 + np.roll(wash, 211) * 0.12], 1) * strength
        self._place(t, st, send=0.35)

    # ---------------------------------------------------------- arrangement
    def _arrange(self):
        b = self.beat
        for (s0, s1, kind) in self.sections:
            bar_t = s0
            while bar_t < s1 - 1e-6:
                bar_end = min(s1, bar_t + self.bar)
                ch = self.chord(bar_t)
                if kind in ("intro", "groove", "build", "outro"):
                    self.pad(bar_t, bar_end, ch, cutoff={"intro": 3, "groove": 6, "build": 8, "outro": 5}[kind],
                             gain={"intro": 0.045, "groove": 0.035, "build": 0.04, "outro": 0.05}[kind])
                beats = int(round((bar_end - bar_t) / b))
                for k in range(beats):
                    tb = bar_t + k * b
                    if kind == "intro":
                        if k in (0, 3):
                            self.pluck(tb, ch[(k + 2) % len(ch)], 1, 0.07, pan=-0.3 if k else 0.3)
                    elif kind in ("groove", "build"):
                        roll = kind == "build"
                        if not (roll and tb > s1 - b * 2):
                            self.kick(tb)
                        if k % 2 == 1:
                            self.clap(tb, pan=0.05)
                        for e in range(2):
                            self.hat(tb + e * b / 2 + b / 4, 0.03 + 0.012 * e, pan=0.35 if e else -0.25,
                                     open_=(e == 1 and k == 3))
                        self.bass(tb, ch[0], b * 0.45)
                        self.bass(tb + b / 2, ch[0], b * 0.4, gain=0.12)
                        for e in range(4 if kind == "groove" else 2):
                            note = ch[(k * 4 + e) % len(ch)]
                            self.pluck(tb + e * b / 4, note, 2, 0.035, pan=(-0.5 + e * 0.33), decay=0.18)
                        if roll:
                            prog_ = (tb - s0) / max(1e-6, s1 - s0)
                            divs = 2 if prog_ < 0.5 else 4
                            for e in range(divs):
                                self.clap(tb + e * b / divs, gain=0.03 + 0.07 * prog_, pan=0.1)
                    elif kind == "outro":
                        if k == 0:
                            for j, note in enumerate(ch[1:4]):
                                self.bell(tb + j * 0.09, note, 2, 0.04, pan=(-0.4 + j * 0.4))
                bar_t = bar_end
            if kind == "build":
                self.riser(s0, s1, 0.07)
        for t, s in self.hits:
            self.impact(t, s)
            for j, note in enumerate(self.chord(t)[:4]):
                self.pluck(t, note, 1, 0.06, pan=(-0.45 + j * 0.3), decay=0.9)

    def _sidechain(self):
        g = np.ones(self.n, np.float32)
        rel = int(self.beat * 0.6 * SR)
        curve = 1 - 0.55 * np.exp(-np.arange(rel) / (rel / 4))
        for t in self.kicks:
            i = int(t * SR)
            m = min(rel, self.n - i)
            if m > 0:
                g[i:i + m] = np.minimum(g[i:i + m], curve[:m])
        return g

    def _reverb(self, x):
        L = int(2.4 * SR)
        tt = np.arange(L, dtype=np.float32) / SR
        out = np.zeros_like(x)
        for ch in range(2):
            ir = self.rng.standard_normal(L).astype(np.float32) * np.exp(-tt / 0.55)
            ir = np.convolve(ir, np.ones(24) / 24, mode="same")  # darken
            ir[: int(0.012 * SR)] = 0                             # pre-delay
            ir /= np.sqrt(np.sum(ir ** 2))
            nfft = 1 << int(np.ceil(np.log2(len(x) + L)))
            y = np.fft.irfft(np.fft.rfft(x[:, ch], nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
            out[:, ch] = y
        return out * 0.5

    def render(self) -> np.ndarray:
        self._arrange()
        mix = self.dry + self.pumpable * self._sidechain()[:, None]
        mix += self._reverb(self.send)
        mix *= self.music_gain
        bed = mix.copy()
        for k, c in enumerate(self.cues):
            s = make_sfx(c["sfx"], seed=self.seed * 101 + k)
            if c.get("gain") is None:
                i = int((c["t"] - (len(s) / SR if c["sfx"] == "riser" else 0)) * SR)
                w = bed[max(0, i): max(0, i) + len(s)]
                bed_db = max(-42.0, 20 * np.log10(np.sqrt(np.mean(w ** 2)) + 1e-9)) if len(w) else -42.0
                s_db = 20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-9) - 3.0   # mono → stereo pan loss
                target = bed_db + self.SFX_LEVEL.get(c["sfx"], -5.0) + c.get("level", 0.0)
                s = s * float(np.clip(10 ** ((target - s_db) / 20), 0.02, 1.2))
            else:
                s = s * c["gain"] * self.sfx_gain
            n = len(s)
            if c.get("pan_to") is not None:
                p = np.linspace(c["pan"], c["pan_to"], n)
                a = (np.clip(p, -1, 1) + 1) * math.pi / 4
                st = np.stack([s * np.cos(a), s * np.sin(a)], 1)
            else:
                st = _pan(s, c["pan"])
            t = c["t"] - (n / SR if c["sfx"] == "riser" else 0)
            self._place_master(mix, t, st)
        # end: fade the last 1.2 s, then gentle saturation
        f = min(len(mix), int(min(1.2, self.duration / 4) * SR))
        mix[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5
        mix = np.tanh(mix * 1.4) / np.tanh(1.4)
        return mix.astype(np.float32)

    def _place_master(self, mix, t, st):
        i0 = max(0, int(t * SR))
        m = min(len(st), len(mix) - i0)
        if m > 0:
            mix[i0:i0 + m] += st[:m]
