"""Voiceover processing. The input file is never modified.

1. decode to 48 kHz mono
2. detect pauses (ffmpeg silencedetect)
3. shorten pauses longer than `max_pause` to `keep_pause` (cut from the middle, 12 ms crossfades)
4. speed up with pitch preserved (ffmpeg atempo) + gentle cleanup (high-pass, 3:1 compression, limiter)
5. map every original timestamp to the new timeline; write phrases and a loudness envelope
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from ..util import ff, ffmpeg, run, write_json
from . import SR, read_wav, write_wav


def detect_silences(path: Path, noise_db: float = -38.0, min_dur: float = 0.16) -> list[tuple[float, float]]:
    r = run([ffmpeg(), "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d={min_dur}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    if len(ends) < len(starts):
        ends.append(float("inf"))
    return [(max(0.0, a), b) for a, b in zip(starts, ends)]


class TimeMap:
    """Maps raw-voice time → processed-voice time (after cuts and speed change)."""

    def __init__(self, keep: list[tuple[float, float]], speed: float):
        self.keep, self.speed = keep, speed

    def __call__(self, x: float) -> float:
        acc = 0.0
        for a, b in self.keep:
            if x < a:
                return acc / self.speed
            if x <= b:
                return (acc + x - a) / self.speed
            acc += b - a
        return acc / self.speed

    def to_json(self):
        return {"keep": [[round(a, 4), round(b, 4)] for a, b in self.keep], "speed": self.speed}


def process_voice(src: Path, build: Path, *, trim: bool = True, max_pause: float = 0.35, keep_pause: float = 0.2,
                  speed: float = 1.0, noise_db: float = -38.0, cleanup: bool = True) -> dict:
    build.mkdir(parents=True, exist_ok=True)
    raw = build / "voice_raw48k.wav"
    ff("-i", str(src), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(raw))
    audio, sr = read_wav(raw)
    dur = len(audio) / sr
    sil = [(a, min(b, dur)) for a, b in detect_silences(raw, noise_db)]

    cuts = []
    if trim:
        for a, b in sil:
            if a <= 0.01:                       # leading silence → keep 0.08 s
                if b > 0.08:
                    cuts.append((0.0, b - 0.08))
            elif b >= dur - 0.01:               # trailing silence → keep 0.25 s
                if b - a > 0.25:
                    cuts.append((a + 0.25, dur))
            elif b - a > max_pause:
                mid, half = (a + b) / 2, (b - a - keep_pause) / 2
                cuts.append((mid - half, mid + half))
    keep, t = [], 0.0
    for a, b in cuts:
        if a > t:
            keep.append((t, a))
        t = b
    if t < dur:
        keep.append((t, dur))

    # splice with short fades so no click remains at any cut
    fade = int(0.012 * sr)
    parts = []
    for a, b in keep:
        seg = audio[int(a * sr):int(b * sr)].copy()
        if len(seg) > 2 * fade:
            ramp = np.linspace(0, 1, fade, dtype=np.float32)
            if a > 0:
                seg[:fade] *= ramp
            if b < dur:
                seg[-fade:] *= ramp[::-1]
        parts.append(seg)
    spliced = np.concatenate(parts) if parts else audio
    tmp = build / "voice_spliced.wav"
    write_wav(tmp, spliced, sr)

    speed = float(max(0.5, min(2.0, speed)))
    chain = []
    if abs(speed - 1) > 1e-3:
        chain.append(f"atempo={speed:.4f}")
    if cleanup:
        chain += ["highpass=f=70", "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2",
                  "alimiter=limit=0.89"]
    clean = build / "voice_clean.wav"
    ff("-i", str(tmp), *(["-af", ",".join(chain)] if chain else []), "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(clean))
    tmp.unlink(missing_ok=True)

    tm = TimeMap(keep, speed)
    clean_audio, _ = read_wav(clean)
    clean_dur = len(clean_audio) / SR

    # phrases = speech between pauses, in processed time; remember each pause's raw length
    bounds = sorted((tm(a), tm(b), b - a) for a, b in sil)
    phrases, gaps, cur, pending = [], [], 0.0, 0.0
    for a, b, raw_len in bounds:
        if a - cur > 0.08:
            if phrases:
                gaps.append(round(pending, 3))
            phrases.append([round(cur, 3), round(a, 3)])
            pending = 0.0
        pending = max(pending, raw_len)
        cur = max(cur, b)
    if clean_dur - cur > 0.08:
        if phrases:
            gaps.append(round(pending, 3))
        phrases.append([round(cur, 3), round(clean_dur, 3)])
    keep_ph = [i for i, p in enumerate(phrases) if p[1] - p[0] > 0.12]
    phrases = [phrases[i] for i in keep_ph]
    gaps = [gaps[i - 1] for i in keep_ph[1:]]

    env = envelope(clean_audio, SR)
    meta = {
        "source": str(src), "raw_duration": round(dur, 3), "duration": round(clean_dur, 3),
        "removed_seconds": round(dur - sum(b - a for a, b in keep), 3), "pauses_trimmed": len(cuts),
        "speed": speed, "timemap": tm.to_json(), "phrases": phrases, "pause_lengths": gaps,
        "silences_raw": [[round(a, 3), round(b, 3)] for a, b in sil],
    }
    write_json(build / "voice.json", meta)
    write_json(build / "voice_env.json", {"rate": 100, "values": [round(float(v), 3) for v in env]})
    return meta


def envelope(a: np.ndarray, sr: int, rate: int = 100) -> np.ndarray:
    """0..1 loudness per 10 ms with fast attack / slower release (for lip sync and accents)."""
    hop = sr // rate
    n = len(a) // hop
    if n == 0:
        return np.zeros(1, np.float32)
    rms = np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    lvl = np.clip((db + 45) / 33, 0, 1)
    out = np.empty_like(lvl)
    v = 0.0
    for i, x in enumerate(lvl):
        v = v + (x - v) * (0.6 if x > v else 0.18)
        out[i] = v
    return out.astype(np.float32)
