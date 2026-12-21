"""Reusable 2D pieces: vector icons, badges, progress ring, bars, burst, cards, logo."""

from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image

from ..engine import ease as E
from ..engine.canvas import LANCZOS, Canvas

ICONS = ("check", "cross", "arrow", "bolt", "play", "star", "mic", "clock", "plus", "spark", "wave", "question")


def icon(cv: Canvas, name: str, cx: float, cy: float, r: float, color, p: float = 1.0, opacity: float = 1.0):
    """Draw a simple icon of radius r. p (0..1) animates the draw-on."""
    if p <= 0 or opacity <= 0:
        return
    w = r * 0.22
    s = r
    if name == "check":
        pts = [(cx - 0.55 * s, cy + 0.02 * s), (cx - 0.15 * s, cy + 0.42 * s), (cx + 0.6 * s, cy - 0.4 * s)]
        cv.stroke(_partial(pts, p), w, color, opacity)
    elif name == "cross":
        a = [(cx - 0.45 * s, cy - 0.45 * s), (cx + 0.45 * s, cy + 0.45 * s)]
        b = [(cx + 0.45 * s, cy - 0.45 * s), (cx - 0.45 * s, cy + 0.45 * s)]
        cv.stroke(_partial(a, min(1, p * 2)), w, color, opacity)
        if p > 0.5:
            cv.stroke(_partial(b, (p - 0.5) * 2), w, color, opacity)
    elif name == "arrow":
        cv.stroke(_partial([(cx - 0.6 * s, cy), (cx + 0.5 * s, cy)], p), w, color, opacity)
        if p > 0.6:
            cv.stroke([(cx + 0.1 * s, cy - 0.42 * s), (cx + 0.55 * s, cy), (cx + 0.1 * s, cy + 0.42 * s)], w, color, opacity)
    elif name == "plus":
        cv.stroke(_partial([(cx - 0.5 * s, cy), (cx + 0.5 * s, cy)], p), w, color, opacity)
        cv.stroke(_partial([(cx, cy - 0.5 * s), (cx, cy + 0.5 * s)], p), w, color, opacity)
    elif name == "bolt":
        pts = [(0.1, -0.7), (-0.45, 0.08), (-0.02, 0.08), (-0.12, 0.7), (0.45, -0.12), (0.02, -0.12)]
        cv.poly([(cx + x * s * p ** 0.3, cy + y * s * p ** 0.3) for x, y in pts], color, opacity)
    elif name == "play":
        k = E.out_back(p)
        cv.poly([(cx - 0.35 * s * k, cy - 0.5 * s * k), (cx + 0.55 * s * k, cy), (cx - 0.35 * s * k, cy + 0.5 * s * k)], color, opacity)
    elif name in ("star", "spark"):
        n, inner = (5, 0.42) if name == "star" else (4, 0.22)
        k = E.out_back(p)
        pts = []
        for i in range(n * 2):
            a = -math.pi / 2 + i * math.pi / n
            rr = s * 0.62 * k * (1 if i % 2 == 0 else inner)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        cv.poly(pts, color, opacity)
    elif name == "mic":
        cv.rect(cx - 0.2 * s, cy - 0.6 * s, cx + 0.2 * s, cy + 0.15 * s, color, r=0.2 * s, opacity=opacity * p)
        cv.arc(cx, cy - 0.05 * s, 0.38 * s, w * 0.8, 90 + 180 * (1 - p), 270, color, opacity)
        cv.stroke([(cx, cy + 0.34 * s), (cx, cy + 0.6 * s)], w * 0.8, color, opacity * p)
    elif name == "clock":
        cv.arc(cx, cy, 0.6 * s, w * 0.8, 0, 360 * p, color, opacity, caps=False)
        cv.stroke([(cx, cy - 0.32 * s), (cx, cy), (cx + 0.25 * s, cy + 0.12 * s)], w * 0.8, color, opacity * p)
    elif name == "wave":
        n = 5
        for i in range(n):
            h = s * (0.25 + 0.5 * abs(math.sin(i * 1.7 + 0.6))) * E.out_back(E.clamp(p * 1.6 - i * 0.12))
            x = cx + (i - (n - 1) / 2) * s * 0.28
            cv.stroke([(x, cy - h / 2), (x, cy + h / 2)], w * 0.9, color, opacity)
    elif name == "question":
        cv.arc(cx, cy - 0.25 * s, 0.3 * s, w, -90, 170 * p, color, opacity)
        if p > 0.6:
            cv.circle(cx, cy + 0.55 * s, w * 0.75, color, opacity)


def _partial(pts, p):
    """First fraction p of a polyline (by length)."""
    if p >= 1:
        return pts
    segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(segs) * max(0.0, p)
    out = [pts[0]]
    for i, L in enumerate(segs):
        if total <= 0:
            break
        if total >= L:
            out.append(pts[i + 1])
            total -= L
        else:
            k = total / L
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k))
            total = 0
    return out if len(out) > 1 else [pts[0], pts[0]]


def badge(cv: Canvas, name: str, cx, cy, r, fill, ink, p: float = 1.0, opacity: float = 1.0):
    """Icon inside a popping disc."""
    k = E.out_back(E.clamp(p * 1.4), 2.4)
    if k <= 0:
        return
    cv.circle(cx, cy, r * k, fill, opacity)
    icon(cv, name, cx, cy, r * 0.62 * k, ink, E.clamp(p * 1.4 - 0.3), opacity)


def ring(cv: Canvas, cx, cy, r, width, frac: float, color, track, opacity: float = 1.0):
    cv.arc(cx, cy, r, width, 0, 359.9, track, opacity, caps=False)
    if frac > 0.002:
        cv.arc(cx, cy, r, width, 0, 360 * min(1, frac), color, opacity)


def burst(cv: Canvas, cx, cy, r, p: float, color, n: int = 10, width: float = 6, opacity: float = 1.0, rot: float = 0):
    """Radial lines that shoot out and vanish (accent on an impact)."""
    if p <= 0 or p >= 1:
        return
    a = E.out_expo(p)
    b = E.out_cubic(max(0, p - 0.15) / 0.85)
    for i in range(n):
        ang = rot + i * 2 * math.pi / n
        r0, r1 = r * (0.55 + 0.45 * b), r * (0.6 + 0.6 * a)
        if r1 - r0 < 1:
            continue
        cv.stroke([(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)), (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))],
                  width * (1 - p * 0.6), color, opacity * (1 - p ** 3))


def card(cv: Canvas, x0, y0, x1, y1, fill, r, opacity: float = 1.0, shadow: float = 0.25, u: float = 8):
    if shadow > 0:
        cv.shadow(x0, y0, x1, y1, r=r, blur=int(u * 2.2), opacity=shadow * opacity, dy=u * 1.2)
    cv.rect(x0, y0, x1, y1, fill, r=r, opacity=opacity)


@lru_cache(maxsize=8)
def _logo(path: str, h: int) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    w = max(1, int(im.width * h / im.height))
    return im.resize((w, h), LANCZOS)


def logo(cv: Canvas, path: str | None, cx, cy, h, opacity: float = 1.0, scale: float = 1.0) -> bool:
    if not path:
        return False
    try:
        spr = _logo(path, int(h))
    except OSError:
        return False
    cv.sprite(spr, cx, cy, opacity=opacity, scale=scale)
    return True
