"""Vector geometry: affine matrices, paths built from contours, morphing and trimming.

Paths are lists of contours (N×2 float arrays). Everything stays vector until the
canvas rasterizes it, so scale, rotation and morphs stay sharp at any resolution.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


# ------------------------------------------------------------------ matrices
class Mat:
    __slots__ = ("m",)

    def __init__(self, m=None):
        self.m = np.eye(3) if m is None else np.asarray(m, float)

    def __matmul__(self, o: "Mat") -> "Mat":
        return Mat(self.m @ o.m)

    @staticmethod
    def translate(x, y=0.0):
        return Mat([[1, 0, x], [0, 1, y], [0, 0, 1]])

    @staticmethod
    def scale(sx, sy=None):
        sy = sx if sy is None else sy
        return Mat([[sx, 0, 0], [0, sy, 0], [0, 0, 1]])

    @staticmethod
    def rotate(deg):
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        return Mat([[c, -s, 0], [s, c, 0], [0, 0, 1]])

    @staticmethod
    def skew(kx_deg=0.0, ky_deg=0.0):
        return Mat([[1, math.tan(math.radians(kx_deg)), 0], [math.tan(math.radians(ky_deg)), 1, 0], [0, 0, 1]])

    @staticmethod
    def around(cx, cy, m: "Mat") -> "Mat":
        """Apply m around the pivot (cx, cy)."""
        return Mat.translate(cx, cy) @ m @ Mat.translate(-cx, -cy)

    def apply(self, pts: np.ndarray) -> np.ndarray:
        p = np.asarray(pts, float)
        return p @ self.m[:2, :2].T + self.m[:2, 2]

    @property
    def uniform_scale(self) -> float:
        return math.sqrt(abs(np.linalg.det(self.m[:2, :2])))

    @property
    def rotation(self) -> float:
        return math.degrees(math.atan2(self.m[1, 0], self.m[0, 0]))

    @property
    def is_axis_aligned(self) -> bool:
        return abs(self.m[0, 1]) < 1e-9 and abs(self.m[1, 0]) < 1e-9


# ------------------------------------------------------------------ paths
@dataclass
class Path:
    contours: list = field(default_factory=list)   # list of (N, 2) arrays
    closed: list = field(default_factory=list)     # bool per contour
    holes: list = field(default_factory=list)      # bool per contour (drawn as cut-outs)

    def add(self, pts, closed=True, hole=False) -> "Path":
        self.contours.append(np.asarray(pts, float))
        self.closed.append(closed)
        self.holes.append(hole)
        return self

    def __add__(self, o: "Path") -> "Path":
        return Path(self.contours + o.contours, self.closed + o.closed, self.holes + o.holes)

    def transformed(self, m: Mat) -> "Path":
        return Path([m.apply(c) for c in self.contours], list(self.closed), list(self.holes))

    def bounds(self):
        if not self.contours:
            return (0, 0, 0, 0)
        a = np.concatenate(self.contours)
        return float(a[:, 0].min()), float(a[:, 1].min()), float(a[:, 0].max()), float(a[:, 1].max())

    def center(self):
        x0, y0, x1, y1 = self.bounds()
        return (x0 + x1) / 2, (y0 + y1) / 2

    @property
    def main(self) -> np.ndarray:
        return self.contours[0]


def _arc(cx, cy, r, a0, a1, n=None):
    n = n or max(8, int(abs(a1 - a0) / 360 * max(48, min(720, r * 2.2))))
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], axis=1)


def circle(cx, cy, r, n=None) -> Path:
    pts = _arc(cx, cy, r, 0, 360, n)[:-1]
    return Path().add(pts)


def ellipse(cx, cy, rx, ry, n=None) -> Path:
    n = n or max(48, min(720, int(max(rx, ry) * 2.2)))
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Path().add(np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1))


def rect(x, y, w, h) -> Path:
    return Path().add([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


def rrect(cx, cy, w, h, r=0.0, corners=None) -> Path:
    """Rounded rectangle centred on (cx, cy). corners = (tl, tr, br, bl) radii override r."""
    tl, tr, br, bl = corners if corners is not None else (r, r, r, r)
    m = min(w, h) / 2
    tl, tr, br, bl = (max(0.0, min(v, m)) for v in (tl, tr, br, bl))
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    parts = []
    for (px, py, rr, a0) in ((x1 - tr, y0 + tr, tr, -90), (x1 - br, y1 - br, br, 0), (x0 + bl, y1 - bl, bl, 90), (x0 + tl, y0 + tl, tl, 180)):
        if rr < 0.5:
            corner = {-90: (x1, y0), 0: (x1, y1), 90: (x0, y1), 180: (x0, y0)}[a0]
            parts.append(np.array([corner]))
        else:
            parts.append(_arc(px, py, rr, a0, a0 + 90))
    return Path().add(np.concatenate(parts))


def half_disc(cx, cy, r, facing="right") -> Path:
    """Half of a disc; the flat side sits on (cx, ·) and the bowl faces `facing`."""
    a0 = {"right": -90, "down": 0, "left": 90, "up": 180}[facing]
    pts = _arc(cx, cy, r, a0, a0 + 180)
    return Path().add(pts)


def polygon(cx, cy, r, sides=3, rot=-90.0) -> Path:
    a = np.radians(rot + np.arange(sides) * 360 / sides)
    return Path().add(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1))


def star(cx, cy, r, inner=0.45, points=5, rot=-90.0) -> Path:
    a = np.radians(rot + np.arange(points * 2) * 180 / points)
    rr = np.where(np.arange(points * 2) % 2 == 0, r, r * inner)
    return Path().add(np.stack([cx + rr * np.cos(a), cy + rr * np.sin(a)], 1))


def ring(cx, cy, r, width) -> Path:
    p = circle(cx, cy, r + width / 2)
    return p.add(circle(cx, cy, max(0.1, r - width / 2)).main, hole=True)


def line(*pts) -> Path:
    return Path().add(np.asarray(pts, float), closed=False)


def bezier(p0, p1, p2, p3, n=64) -> np.ndarray:
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


# ------------------------------------------------------------------ measurement / resampling
def _lengths(pts, closed):
    p = np.vstack([pts, pts[:1]]) if closed else pts
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    return p, np.concatenate([[0.0], np.cumsum(seg)])


def length(pts, closed=True) -> float:
    return float(_lengths(np.asarray(pts, float), closed)[1][-1])


def resample(pts, n, closed=True) -> np.ndarray:
    p, cum = _lengths(np.asarray(pts, float), closed)
    total = cum[-1]
    if total <= 0:
        return np.repeat(p[:1], n, axis=0)
    s = np.linspace(0, total, n, endpoint=not closed)
    x = np.interp(s, cum, p[:, 0])
    y = np.interp(s, cum, p[:, 1])
    return np.stack([x, y], 1)


def point_at(pts, u, closed=True):
    """Point and tangent angle (deg) at fraction u of the length."""
    p, cum = _lengths(np.asarray(pts, float), closed)
    s = (u % 1 if closed else min(max(u, 0), 1)) * cum[-1]
    i = int(np.clip(np.searchsorted(cum, s) - 1, 0, len(p) - 2))
    k = (s - cum[i]) / max(1e-9, cum[i + 1] - cum[i])
    q = p[i] + (p[i + 1] - p[i]) * k
    d = p[i + 1] - p[i]
    return (float(q[0]), float(q[1])), math.degrees(math.atan2(d[1], d[0]))


def trim(pts, a: float, b: float, closed=True) -> np.ndarray:
    """Sub-polyline between fractions a..b of the length (for draw-on strokes)."""
    a, b = max(0.0, a), min(1.0, b)
    if b <= a:
        return np.zeros((0, 2))
    p, cum = _lengths(np.asarray(pts, float), closed)
    total = cum[-1]
    s = np.linspace(a * total, b * total, max(2, int((b - a) * len(p) * 2) + 2))
    return np.stack([np.interp(s, cum, p[:, 0]), np.interp(s, cum, p[:, 1])], 1)


def _area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def morph(a, b, k: float, n: int = 240) -> np.ndarray:
    """Interpolate between two closed contours with matched orientation and start point."""
    A = resample(a.main if isinstance(a, Path) else a, n)
    B = resample(b.main if isinstance(b, Path) else b, n)
    if (_area(A) > 0) != (_area(B) > 0):
        B = B[::-1]
    # rotate B's start so the total travel is minimal (coarse search, then refine)
    best, off = None, 0
    for o in range(0, n, max(1, n // 48)):
        d = float(np.sum((np.roll(B, -o, axis=0) - A) ** 2))
        if best is None or d < best:
            best, off = d, o
    for o in range(off - n // 48, off + n // 48 + 1):
        d = float(np.sum((np.roll(B, -o, axis=0) - A) ** 2))
        if d < best:
            best, off = d, o
    B = np.roll(B, -off, axis=0)
    return A + (B - A) * k


def morph_path(a: Path, b: Path, k: float, n: int = 240) -> Path:
    return Path().add(morph(a, b, k, n))
