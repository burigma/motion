"""Final mix: voice + ducked music + SFX cues, then two-pass loudness normalization.

Voice always stays on top: music is ducked ~18 dB under speech, SFX are capped
and kept well below the voice.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from ..util import ff, ffmpeg, run, write_json
from . import SR, read_wav, write_wav
from .synth import music_bed, sfx


def _duck_curve(voice: np.ndarray, duck_db: float = 18.0) -> np.ndarray:
    hop = SR // 100
    n = len(voice) // hop + 1
    pad = np.zeros(n * hop, np.float32)
    pad[: len(voice)] = np.abs(voice)
    lvl = pad.reshape(n, hop).max(axis=1)
    speaking = (lvl > 0.02).astype(np.float32)
    # attack 40 ms, release 450 ms
    g = np.empty(n, np.float32)
    v = 0.0
    for i, s in enumerate(speaking):
        v += (s - v) * (0.35 if s > v else 0.022)
        g[i] = v
    gain_db = -duck_db * g
    curve = 10 ** (gain_db / 20)
    return np.repeat(curve, hop)


def load_music_file(path: Path, duration: float, build: Path) -> np.ndarray:
    tmp = build / "music_src.wav"
    ff("-i", str(path), "-ac", "1", "-ar", str(SR), "-t", f"{duration + 1:.2f}", "-c:a", "pcm_s16le", str(tmp))
    m, _ = read_wav(tmp)
    rms = np.sqrt(np.mean(m ** 2) + 1e-12)
    m = m * (10 ** (-20 / 20) / rms)
    fl = int(1.6 * SR)
    end = min(len(m), int((duration + 0.6) * SR))
    m[max(0, end - fl):end] *= np.linspace(1, 0, min(fl, end))
    m[end:] = 0
    return m


def build_mix(plan: dict, build: Path, voice_wav: Path | None, music: str | None = "auto",
              music_gain_db: float = -6.0, sfx_on: bool = True, target_lufs: float = -14.0) -> dict:
    dur = float(plan["duration"])
    n = int((dur + 0.05) * SR)
    voice = np.zeros(n, np.float32)
    off = float(plan.get("voice_offset", 0.0))
    if voice_wav and Path(voice_wav).exists():
        v, _ = read_wav(voice_wav)
        i0 = int(off * SR)
        m = min(len(v), n - i0)
        voice[i0:i0 + m] = v[:m]

    # music
    mus = np.zeros(n, np.float32)
    ms = plan.get("music", {})
    if music and music != "none":
        if music == "auto":
            bed = music_bed(dur, bpm=ms.get("bpm", 108), mood=ms.get("mood", "tech"), root_hz=ms.get("root_hz", 110.0),
                            seed=int(plan.get("seed", 0)), intro_end=ms.get("intro_end", 2.0),
                            outro_start=ms.get("outro_start"), energy=ms.get("energy", 0.7))
        else:
            bed = load_music_file(Path(music), dur, build)
        m = min(n, len(bed))
        mus[:m] = bed[:m]
        write_wav(build / "music.wav", mus)
        mus *= 10 ** (music_gain_db / 20)
        duck = _duck_curve(voice)
        mus *= np.pad(duck, (0, max(0, n - len(duck))), constant_values=1.0)[:n]

    # sfx: one pre-mixed track
    fx = np.zeros(n, np.float32)
    if sfx_on:
        for k, cue in enumerate(plan.get("cues", [])):
            s = sfx(cue["sfx"], seed=int(plan.get("seed", 0)) * 101 + k)
            g = min(0.35, float(cue.get("gain", 0.22)))
            t = float(cue["t"])
            if cue["sfx"] == "riser":
                t -= len(s) / SR  # risers end on the cue
            i0 = max(0, int(t * SR))
            m = min(len(s), n - i0)
            if m > 0:
                fx[i0:i0 + m] += s[:m] * g
        write_wav(build / "sfx.wav", fx)

    pre = voice + mus + fx
    peak = np.abs(pre).max()
    if peak > 0.98:
        pre *= 0.98 / peak
    mix_pre = build / "mix_pre.wav"
    write_wav(mix_pre, pre, stereo=True)
    out = build / "mix.wav"
    stats = loudnorm(mix_pre, out, target_lufs)
    write_json(build / "mix.json", stats)
    return stats


def _measure(path: Path, target: float) -> dict:
    r = run([ffmpeg(), "-hide_banner", "-i", str(path), "-af", f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json",
             "-f", "null", "-"])
    s = r.stderr
    return json.loads(s[s.rindex("{"): s.rindex("}") + 1])


def loudnorm(src: Path, dst: Path, target: float = -14.0) -> dict:
    m = _measure(src, target)
    try:
        silent = float(m["input_i"]) < -70        # e.g. no voice, no music and no SFX: nothing to normalize
    except (TypeError, ValueError):
        silent = True
    if silent:
        ff("-i", str(src), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(dst))
        return {"target_lufs": target, "input_lufs": float("-inf"), "output_lufs": float("-inf"),
                "output_true_peak": float("-inf"), "silent": True}
    ff("-i", str(src), "-af",
       f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
       f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true",
       "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(dst))
    after = _measure(dst, target)
    return {"target_lufs": target, "input_lufs": float(m["input_i"]), "output_lufs": float(after["input_i"]),
            "output_true_peak": float(after["input_tp"])}
