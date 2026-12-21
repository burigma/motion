"""Scene transitions drawn as an overlay around a cut.

p runs 0..1 across the transition window; the cut happens at p = 0.5, when the
overlay fully covers the frame (or, for "flash", when it is brightest).
"""

from __future__ import annotations

import math

from ..engine import ease as E
from ..engine.canvas import Canvas

TRANSITIONS = ("wipe_up", "wipe_down", "wipe_left", "wipe_right", "diagonal", "iris", "blinds", "flash", "cut")


def draw(cv: Canvas, kind: str, p: float, color, color2=None, u: float = 8.0):
    if kind == "cut" or p <= 0 or p >= 1:
        return
    W, H = cv.W, cv.H
    cover = p < 0.5
    q = E.in_cubic(p * 2) if cover else E.out_cubic((p - 0.5) * 2)  # 0..1 cover, then 0..1 uncover
    c2 = color2 or color
    if kind.startswith("wipe_"):
        d = kind[5:]
        if d in ("up", "down"):
            h = H * (q if cover else 1 - q)
            top = (H - h if d == "up" else 0) if cover else (0 if d == "up" else H - h)
            cv.rect(0, top, W, top + h, color)
            edge = top if (d == "up") == cover else top + h
            cv.rect(0, edge - u * 0.8, W, edge + u * 0.8, c2) if 0 < h < H else None
        else:
            w = W * (q if cover else 1 - q)
            left = (W - w if d == "left" else 0) if cover else (0 if d == "left" else W - w)
            cv.rect(left, 0, left + w, H, color)
    elif kind == "diagonal":
        k = q if cover else 1 - q
        span = W + H
        x = -H + span * k if cover else W - span * k
        if cover:
            pts = [(-H, 0), (x + H, 0), (x, H), (-H - W, H)]
        else:
            pts = [(x, 0), (W + H, 0), (W + H, H), (x - H, H)]
        cv.polys([pts], color, ss=2)
    elif kind == "iris":
        R = math.hypot(W, H) / 2 * 1.02
        if cover:
            r = R * q
            if r > 1:
                cv.disc(W / 2, H / 2, r, color)
        else:
            # ring that opens: draw the frame as color minus a growing hole
            r = R * q
            if r < 2:
                cv.rect(0, 0, W, H, color)
            else:
                band = R * 1.05 - r
                cv.arc(W / 2, H / 2, r + band / 2, band, 0, 359.99, color, caps=False)  # ring = frame minus hole
    elif kind == "blinds":
        n = 7
        bh = H / n
        for i in range(n):
            lag = i / n * 0.5
            k = E.clamp((q - lag * (1 if cover else 0.5)) / (1 - lag * 0.5))
            k = E.out_cubic(k)
            h = bh * (k if cover else 1 - k) + 1
            y = i * bh + (bh - h) / 2
            cv.rect(0, y, W, y + h, color if i % 2 == 0 else c2)
    elif kind == "flash":
        a = 1 - abs(p - 0.5) * 2
        cv.overlay(color, E.out_cubic(a) * 0.85)
