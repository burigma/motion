"""Easing and timing helpers. Every animation value is a pure function of time."""

from __future__ import annotations

import math


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else b if x > b else x


def prog(t: float, start: float, dur: float) -> float:
    """0..1 progress of t through [start, start+dur]."""
    if dur <= 0:
        return 1.0 if t >= start else 0.0
    return clamp((t - start) / dur)


def lerp(a: float, b: float, k: float) -> float:
    return a + (b - a) * k


def linear(x): return clamp(x)
def in_quad(x): x = clamp(x); return x * x
def out_quad(x): x = clamp(x); return 1 - (1 - x) * (1 - x)
def in_cubic(x): x = clamp(x); return x ** 3
def out_cubic(x): x = clamp(x); return 1 - (1 - x) ** 3
def in_out_cubic(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def out_expo(x): x = clamp(x); return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def in_expo(x): x = clamp(x); return 0.0 if x <= 0 else 2 ** (10 * x - 10)
def in_out_sine(x): x = clamp(x); return -(math.cos(math.pi * x) - 1) / 2
def smooth(x): x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10)


def out_back(x, s: float = 1.70158):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def in_back(x, s: float = 1.70158):
    x = clamp(x)
    return (s + 1) * x ** 3 - s * x ** 2


def spring(x, damping: float = 7.0, freq: float = 2.2):
    """Damped spring from 0 to 1 that overshoots and settles."""
    x = clamp(x)
    if x >= 1:
        return 1.0
    return 1 - math.exp(-damping * x) * math.cos(freq * 2 * math.pi * x)


def out_bounce(x):
    x = clamp(x)
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d; return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d; return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


EASES = {
    "linear": linear, "in_quad": in_quad, "out_quad": out_quad, "in_cubic": in_cubic, "out_cubic": out_cubic,
    "in_out_cubic": in_out_cubic, "out_expo": out_expo, "in_expo": in_expo, "in_out_sine": in_out_sine,
    "smooth": smooth, "out_back": out_back, "in_back": in_back, "spring": spring, "out_bounce": out_bounce,
}


def window(t: float, a: float, b: float, fade_in: float = 0.25, fade_out: float = 0.25) -> float:
    """Visibility 0..1 for something shown during [a, b] with soft edges."""
    return min(out_cubic(prog(t, a, fade_in)), 1 - in_cubic(prog(t, b - fade_out, fade_out)))


def wave(t: float, period: float = 2.0, phase: float = 0.0) -> float:
    return math.sin((t / period + phase) * 2 * math.pi)
