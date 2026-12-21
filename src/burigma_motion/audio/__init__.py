"""Audio pipeline: voice cleanup, alignment, procedural SFX/music and the final mix."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 48000


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    """Mono float32 [-1, 1] from a 16-bit PCM wav."""
    with wave.open(str(path), "rb") as w:
        sr, ch, n, sw = w.getframerate(), w.getnchannels(), w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("expected 16-bit PCM")
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def write_wav(path: str | Path, a: np.ndarray, sr: int = SR, stereo: bool = False):
    a = np.clip(np.asarray(a, np.float32), -1, 1)
    if stereo and a.ndim == 1:
        a = np.stack([a, a], axis=1)
    data = (a * 32767).astype("<i2")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2 if (stereo or a.ndim == 2) else 1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())
