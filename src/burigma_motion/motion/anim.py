"""Timing for films: cubic-bezier curves, keyframes, springs, staggers and a beat grid.

All functions are pure functions of time, so frames can render in any order.
"""

from __future__ import annotations

import math
from functools import lru_cache

from ..engine.ease import (clamp, in_back, in_cubic, in_expo, in_out_cubic, in_out_sine, lerp, out_back,  # noqa: F401
                           out_cubic, out_expo, out_quad, smooth, spring)


@lru_cache(maxsize=64)
def bezier(x1: float, y1: float, x2: float, y2: float):
    """CSS-style cubic-bezier easing, e.g. bezier(.2, 0, 0, 1) for a fast start and long settle."""
    def sample(t, a1, a2):
        return 3 * (1 - t) ** 2 * t * a1 + 3 * (1 - t) * t * t * a2 + t ** 3

    def f(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(28):
            mid = (lo + hi) / 2
            if sample(mid, x1, x2) < x:
                lo = mid
            else:
                hi = mid
        return sample((lo + hi) / 2, y1, y2)
    return f


# named curves used across the toolkit's motion language
SNAP = bezier(0.2, 0.0, 0.0, 1.0)        # decisive start, long settle (default for entrances)
GLIDE = bezier(0.45, 0.0, 0.15, 1.0)     # smooth travel between two rests
PUSH = bezier(0.7, 0.0, 0.84, 0.0)       # accelerate out of frame
SETTLE = bezier(0.16, 1.0, 0.3, 1.0)     # very fast arrival


def seg(t: float, a: float, b: float, curve=SNAP) -> float:
    """Eased 0..1 progress of t through [a, b]."""
    if b <= a:
        return 1.0 if t >= a else 0.0
    return curve(clamp((t - a) / (b - a)))


def keys(t: float, frames: list, curve=GLIDE):
    """Keyframes [(time, value[, curve]), …]; values may be numbers or tuples."""
    if t <= frames[0][0]:
        return frames[0][1]
    for i in range(len(frames) - 1):
        t0, v0 = frames[i][0], frames[i][1]
        t1, v1 = frames[i + 1][0], frames[i + 1][1]
        if t <= t1:
            c = frames[i + 1][2] if len(frames[i + 1]) > 2 else curve
            k = c(clamp((t - t0) / max(1e-9, t1 - t0)))
            if isinstance(v0, (tuple, list)):
                return tuple(a + (b - a) * k for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * k
    return frames[-1][1]


def damped(t: float, start: float, freq: float = 2.4, decay: float = 6.0) -> float:
    """Spring offset that starts at 1 and rings down to 0 (multiply by an amplitude)."""
    if t < start:
        return 0.0
    x = t - start
    return math.exp(-decay * x) * math.cos(2 * math.pi * freq * x)


def stagger(i: int, n: int, span: float, curve=None) -> float:
    """Start offset for item i of n spread across `span` seconds (optionally eased)."""
    if n <= 1:
        return 0.0
    k = i / (n - 1)
    return span * (curve(k) if curve else k)


def window(t: float, a: float, b: float, fin: float = 0.3, fout: float = 0.3, curve=SNAP) -> float:
    return min(seg(t, a, a + fin, curve), 1 - seg(t, b - fout, b, PUSH))


class Beat:
    """Beat grid: Beat(120)(4) → time of beat 4; .bar(2) → time of bar 2."""

    def __init__(self, bpm: float, offset: float = 0.0, per_bar: int = 4):
        self.bpm, self.offset, self.per_bar = bpm, offset, per_bar
        self.dur = 60.0 / bpm

    def __call__(self, n: float) -> float:
        return self.offset + n * self.dur

    def bar(self, n: float) -> float:
        return self(n * self.per_bar)

    def snap(self, t: float, div: int = 1) -> float:
        d = self.dur / div
        return self.offset + round((t - self.offset) / d) * d
