"""Procedural, original sound: SFX and a music bed synthesized with NumPy.

Everything here is generated from code at render time, so the toolkit ships no
third-party audio and every output is license-clean (MIT, like the code).
Variation comes from a seed: no two cues are bit-identical.
"""

from __future__ import annotations

import math

import numpy as np

from . import SR

SFX_KINDS = ("whoosh", "swish", "pop", "click", "tick", "riser", "impact", "chime", "type")


def _t(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def _env(n, attack, release, curve=3.0):
    t = np.arange(n, dtype=np.float32) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    r = np.exp(-curve * np.clip(t - attack, 0, None) / max(release, 1e-4))
    return a * r


def shaped_noise(dur, fc_start, fc_peak, fc_end, width=0.7, rng=None, peak_at=0.5):
    """Noise whose spectral center sweeps start→peak→end (Hz), synthesized by STFT overlap-add."""
    rng = rng or np.random.default_rng(0)
    n = int(dur * SR)
    nfft, hop = 1024, 256
    frames = n // hop + 4
    x = np.linspace(0, 1, frames)
    lf = np.where(x < peak_at, np.interp(x, [0, peak_at], [math.log2(fc_start), math.log2(fc_peak)]),
                  np.interp(x, [peak_at, 1], [math.log2(fc_peak), math.log2(fc_end)]))
    freqs = np.fft.rfftfreq(nfft, 1 / SR)
    lfr = np.log2(freqs + 20)
    mag = np.exp(-0.5 * ((lfr[None, :] - lf[:, None]) / width) ** 2)
    spec = mag * np.exp(1j * rng.uniform(0, 2 * np.pi, mag.shape))
    blocks = np.fft.irfft(spec, nfft, axis=1) * np.hanning(nfft)[None, :]
    out = np.zeros(frames * hop + nfft, np.float32)
    for i in range(frames):
        out[i * hop:i * hop + nfft] += blocks[i]
    out = out[nfft // 2: nfft // 2 + n]
    return out / (np.abs(out).max() + 1e-9)


def sfx(kind: str, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    k = float(rng.uniform(0.92, 1.08))  # pitch / length variation
    if kind == "whoosh":
        d = 0.55 * k
        x = shaped_noise(d, 250 * k, 2600 * k, 700 * k, 0.8, rng, peak_at=0.62)
        n = len(x)
        e = np.concatenate([np.linspace(0, 1, int(n * 0.62)) ** 2.2, np.linspace(1, 0, n - int(n * 0.62)) ** 1.6])
        return (x * e * 0.9).astype(np.float32)
    if kind == "swish":
        d = 0.26 * k
        x = shaped_noise(d, 1800 * k, 5200 * k, 3000 * k, 0.6, rng, peak_at=0.45)
        n = len(x)
        e = np.concatenate([np.linspace(0, 1, int(n * 0.45)) ** 2, np.linspace(1, 0, n - int(n * 0.45)) ** 2])
        return (x * e * 0.8).astype(np.float32)
    if kind == "pop":
        t = _t(0.16)
        f = 760 * k * np.exp(-t * 14) + 230 * k
        ph = 2 * np.pi * np.cumsum(f) / SR
        return (np.sin(ph) * _env(len(t), 0.002, 0.05, 2.5) * 0.9).astype(np.float32)
    if kind == "click":
        t = _t(0.05)
        noise = rng.uniform(-1, 1, len(t)).astype(np.float32) * _env(len(t), 0.0005, 0.004)
        tone = np.sin(2 * np.pi * 2100 * k * t) * _env(len(t), 0.001, 0.012)
        return ((noise * 0.6 + tone * 0.7) * 0.8).astype(np.float32)
    if kind == "tick":
        t = _t(0.07)
        return (np.sin(2 * np.pi * 1650 * k * t) * _env(len(t), 0.001, 0.02) * 0.6).astype(np.float32)
    if kind == "riser":
        d = 1.2 * k
        x = shaped_noise(d, 300, 5500, 6500, 0.7, rng, peak_at=0.98)
        t = _t(d)[: len(x)]
        f = 180 * np.exp(np.log(1400 / 180) * t / d)
        sw = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
        e = (t / d) ** 2.4
        e[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
        return ((x * 0.7 + sw) * e * 0.8).astype(np.float32)
    if kind == "impact":
        t = _t(0.9)
        f = 46 + 80 * np.exp(-t * 18)
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.32, 2.2)
        hit = shaped_noise(0.9, 900, 400, 120, 0.9, rng, 0.05)[: len(t)] * _env(len(t), 0.001, 0.08)
        return ((body * 0.95 + hit * 0.45) * 0.9).astype(np.float32)
    if kind == "chime":
        t = _t(1.1)
        base = 880 * k
        x = sum(np.sin(2 * np.pi * base * r * t) * a * _env(len(t), 0.003, 0.5 / r ** 0.5)
                for r, a in ((1, 0.6), (1.5, 0.35), (2.0, 0.25), (3.0, 0.12)))
        return (x * 0.7).astype(np.float32)
    if kind == "type":
        out = np.zeros(int(0.5 * SR), np.float32)
        for i in range(6):
            c = sfx("click", seed * 31 + i)
            at = int((i * 0.075 + rng.uniform(0, 0.02)) * SR)
            out[at:at + len(c)] += c[: len(out) - at] * float(rng.uniform(0.5, 0.9))
        return out
    raise ValueError(f"unknown sfx {kind!r}")


# ------------------------------------------------------------------ music

PROGRESSIONS = {
    "bright": [[0, 4, 7, 11], [7, 11, 14, 16], [9, 12, 16, 19], [5, 9, 12, 16]],
    "tech": [[0, 3, 7, 10], [8, 12, 15, 19], [3, 7, 10, 14], [10, 14, 17, 21]],
    "calm": [[0, 4, 7, 14], [4, 7, 11, 16], [5, 9, 12, 16], [0, 4, 9, 14]],
    "punchy": [[0, 3, 7, 12], [5, 8, 12, 15], [8, 12, 15, 20], [7, 11, 14, 19]],
}


def _note(semi, root):
    return root * 2 ** (semi / 12)


def music_bed(duration: float, bpm: float = 108, mood: str = "tech", root_hz: float = 110.0, seed: int = 0,
              intro_end: float = 2.0, outro_start: float | None = None, energy: float = 0.7) -> np.ndarray:
    """Original loop-free bed: pad + bass + drums + arp, arranged by sections from the plan."""
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bar = beat * 4
    total = duration + 1.0
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    prog = PROGRESSIONS.get(mood, PROGRESSIONS["tech"])
    snap = lambda x: round(x / beat) * beat  # noqa: E731
    intro_end = snap(intro_end)
    outro_start = snap(outro_start if outro_start is not None else duration - bar)
    t_all = np.arange(n, dtype=np.float32) / SR

    # pad: one chord per bar, soft additive saw with slow attack and overlapping release
    nbars = int(math.ceil(total / bar)) + 1
    for b in range(nbars):
        st = b * bar
        if st >= total:
            break
        chord = prog[b % len(prog)]
        L = int(min(bar + 0.6, total - st) * SR)
        i0 = int(st * SR)
        tt = np.arange(L, dtype=np.float32) / SR
        env = np.clip(tt / 0.35, 0, 1) * np.clip((bar + 0.6 - tt) / 0.6, 0, 1)
        sig = np.zeros(L, np.float32)
        for semi in chord:
            f = _note(semi, root_hz * 2)
            for det in (-0.0018, 0.0018):
                for h in range(1, 6):
                    sig += np.sin(2 * np.pi * f * (1 + det) * h * tt + rng.uniform(0, 6.28)) / h ** 1.5
        out[i0:i0 + L] += sig * env * 0.032

    def place(i0, sig, gain):
        if i0 >= n:
            return
        m = min(len(sig), n - i0)
        out[i0:i0 + m] += sig[:m] * gain

    kick = None
    t_k = _t(0.32)
    kick = np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-t_k * 30)) / SR) * _env(len(t_k), 0.001, 0.12, 2.5)
    hat_noise = np.diff(rng.uniform(-1, 1, int(0.06 * SR) + 1)).astype(np.float32)
    hat = hat_noise * _env(len(hat_noise), 0.0005, 0.012)
    nbeats = int(total / beat) + 1
    for k in range(nbeats):
        tb = k * beat
        if tb >= total:
            break
        in_groove = intro_end <= tb < outro_start
        chord = prog[int(tb // bar) % len(prog)]
        # bass on beats 1 and 3 (and an eighth push when energetic)
        if in_groove and k % 2 == 0:
            f = _note(chord[0], root_hz / 2)
            tl = _t(beat * 1.6)
            bs = (np.sin(2 * np.pi * f * tl) + 0.3 * np.sin(4 * np.pi * f * tl)) * _env(len(tl), 0.006, 0.4, 2.2)
            place(int(tb * SR), bs, 0.22)
        if in_groove:
            place(int(tb * SR), kick, 0.32 if k % 4 in (0, 2) else 0.2 * energy)
        if tb < outro_start:
            place(int((tb + beat / 2) * SR), hat, 0.05 + 0.04 * energy if tb >= intro_end else 0.035)
        # arp: eighth notes over chord tones, from the groove on, fading in the outro
        if energy > 0.5 and tb >= intro_end:
            for e in range(2):
                tone = chord[(k * 2 + e) % len(chord)] + 12
                f = _note(tone, root_hz * 2)
                tl = _t(beat * 0.5)
                tri = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * tl))
                g = 0.03 if tb < outro_start else 0.03 * max(0, 1 - (tb - outro_start) / (bar * 1.5))
                place(int((tb + e * beat / 2) * SR), tri * _env(len(tl), 0.003, 0.09, 2.0), g)

    # gentle ending: fade over the final 1.6 s
    f_len = int(1.6 * SR)
    end = int(duration * SR + 0.6 * SR)
    end = min(end, n)
    out[max(0, end - f_len):end] *= np.linspace(1, 0, min(f_len, end))
    out[end:] = 0
    # normalize to about -20 dBFS RMS
    rms = np.sqrt(np.mean(out[: int(duration * SR)] ** 2) + 1e-12)
    out *= 10 ** (-20 / 20) / rms
    return np.clip(out, -0.98, 0.98)
