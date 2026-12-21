"""Organic and textural effects: procedural textures, noisy blobs, paint splashes, particles.

All deterministic (seeded) and time-pure, so they render identically in parallel workers.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image

from .canvas import rgb
from .geom import Path


# ------------------------------------------------------------------ noise & textures
@lru_cache(maxsize=32)
def fbm(w: int, h: int, seed: int = 0, base: int = 6, octaves: int = 5, gain: float = 0.5) -> np.ndarray:
    """Fractal value noise in 0..1 at w×h (smooth, tileless, cached)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = base * 2 ** o
        gw, gh = max(2, int(cells * w / max(w, h)) + 2), max(2, int(cells * h / max(w, h)) + 2)
        g = rng.random((gh, gw)).astype(np.float32)
        up = np.asarray(Image.fromarray(g, mode="F").resize((w, h), Image.Resampling.BICUBIC), np.float32)
        out += up * amp
        total += amp
        amp *= gain
    out /= total
    lo, hi = np.percentile(out, 1), np.percentile(out, 99)
    return np.clip((out - lo) / max(1e-6, hi - lo), 0, 1)


class Texture:
    """A paint that mixes two colours through fractal noise — paper, stone, ink wash, film stock.

    Texture("#F3EFE6", "#DDD5C4", scale=5, contrast=0.6, fibers=0.25)"""

    def __init__(self, c0, c1, scale: float = 6, contrast: float = 0.5, seed: int = 0, fibers: float = 0.0,
                 speckle: float = 0.0):
        self.c0, self.c1 = rgb(c0), rgb(c1)
        self.scale, self.contrast, self.seed, self.fibers, self.speckle = scale, contrast, seed, fibers, speckle
        self._cache: dict = {}

    def _full(self, W, H):
        key = (W, H)
        if key not in self._cache:
            n = fbm(W, H, self.seed, base=max(2, int(self.scale)))
            k = np.clip(0.5 + (n - 0.5) * (1 + 3 * self.contrast), 0, 1)
            if self.fibers:
                f = fbm(W, H // 8 + 1, self.seed + 1, base=48, octaves=2)
                f = np.asarray(Image.fromarray(f, mode="F").resize((W, H), Image.Resampling.BILINEAR))
                k = np.clip(k + (f - 0.5) * self.fibers, 0, 1)
            if self.speckle:
                r = np.random.default_rng(self.seed + 2).random((H, W)).astype(np.float32)
                k = np.clip(k + (r > 1 - 0.004) * self.speckle, 0, 1)
            self._cache[key] = (self.c0 + (self.c1 - self.c0) * k[..., None]).astype(np.float32)
        return self._cache[key]

    def sample(self, cv, x0, y0, w, h):
        return self._full(cv.W, cv.H)[y0:y0 + h, x0:x0 + w]


# ------------------------------------------------------------------ organic shapes
def _noise1(seed, n=64):
    r = np.random.default_rng(seed)
    return r.uniform(0, 2 * np.pi, n), r.uniform(0.6, 1.0, n)


def blob(cx: float, cy: float, r: float, t: float = 0.0, seed: int = 0, wobble: float = 0.16, lobes: int = 5,
         n: int = 160, speed: float = 1.0) -> Path:
    """A living, organic blob: a circle whose radius flows with layered sine noise over time."""
    ph, amp = _noise1(seed, 8)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rr = np.ones(n)
    for k in range(4):
        f = lobes + k * 2 - 1
        rr += wobble * amp[k] / (k + 1) * np.sin(f * a + ph[k] + t * speed * (1.3 + 0.7 * k) * (1 if k % 2 else -1))
    return Path().add(np.stack([cx + r * rr * np.cos(a), cy + r * rr * np.sin(a)], 1))


def splash(cx: float, cy: float, r: float, k: float, seed: int = 0, spikes: int = 13, t: float = 0.0):
    """Paint splash at growth k (0..1+): returns (body Path, droplets as (xs, ys, rs)).
    The body is a blob with spiky tendrils; droplets fly out ballistically and shrink."""
    rng = np.random.default_rng(seed)
    k = max(0.0, k)
    grow = 1 - math.exp(-4.0 * k)
    n = 360
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rr = np.ones(n) * 0.55
    for _ in range(spikes):
        c, w, h = rng.uniform(0, 2 * np.pi), rng.uniform(0.05, 0.16), rng.uniform(0.3, 0.95)
        d = np.angle(np.exp(1j * (a - c)))
        rr += h * np.exp(-(d / w) ** 2) * (0.5 + 0.5 * grow)
    for f in (3, 5, 9):
        rr += 0.05 * np.sin(f * a + rng.uniform(0, 6.28) + t)
    R = r * grow * rr
    body = Path().add(np.stack([cx + R * np.cos(a), cy + R * np.sin(a)], 1))
    m = 26
    ang = rng.uniform(0, 2 * np.pi, m)
    spd = rng.uniform(0.9, 2.1, m) * r
    size = rng.uniform(0.02, 0.07, m) * r
    tt = k * 0.9
    xs = cx + np.cos(ang) * spd * (1 - np.exp(-3 * tt))
    ys = cy + np.sin(ang) * spd * (1 - np.exp(-3 * tt)) + 0.6 * r * tt * tt
    rs = size * np.clip(1.3 - k * 0.6, 0, 1) * (k > 0.02)
    return body, (xs, ys, rs)


# ------------------------------------------------------------------ particles
class Particles:
    """Deterministic particle system evaluated analytically at any time (no state).

    p = Particles(n=300, seed=1, origin=(540, 900), speed=(200, 900), angle=(-180, 0), gravity=1200,
                  drag=1.2, life=(0.8, 1.6), size=(2, 7), t0=3.0, spread=1.0)
    xs, ys, rs, alphas = p.at(t)"""

    def __init__(self, n=200, seed=0, origin=(0.0, 0.0), speed=(100.0, 400.0), angle=(0.0, 360.0), gravity=0.0,
                 drag=0.0, life=(1.0, 2.0), size=(2.0, 6.0), t0=0.0, spread=0.0, area=None):
        r = np.random.default_rng(seed)
        self.n, self.t0, self.g, self.drag = n, t0, gravity, drag
        self.birth = t0 + r.uniform(0, spread, n)
        if area is not None:   # emit from a rectangle (x0, y0, x1, y1)
            self.ox = r.uniform(area[0], area[2], n)
            self.oy = r.uniform(area[1], area[3], n)
        else:
            self.ox = np.full(n, origin[0], float)
            self.oy = np.full(n, origin[1], float)
        a = np.radians(r.uniform(angle[0], angle[1], n))
        v = r.uniform(speed[0], speed[1], n)
        self.vx, self.vy = np.cos(a) * v, np.sin(a) * v
        self.life = r.uniform(life[0], life[1], n)
        self.size = r.uniform(size[0], size[1], n)
        self.phase = r.uniform(0, 6.28, n)

    def at(self, t):
        age = np.maximum(0.0, t - self.birth)
        alive = (t >= self.birth) & (age <= self.life)
        if self.drag > 0:
            k = (1 - np.exp(-self.drag * age)) / self.drag
        else:
            k = age
        xs = self.ox + self.vx * k
        ys = self.oy + self.vy * k + 0.5 * self.g * age ** 2
        u = np.clip(age / self.life, 0, 1)
        alphas = np.where(alive, np.clip(1.2 - u, 0, 1), 0.0)
        rs = self.size * (1 - 0.6 * u)
        return xs, ys, rs, alphas


def flow_points(n: int, t: float, seed: int, box, swirl: float = 1.0, speed: float = 60.0):
    """Particles drifting through a smooth curl-like flow field (for ambient motion)."""
    r = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    px, py = r.uniform(x0, x1, n), r.uniform(y0, y1, n)
    ph = r.uniform(0, 6.28, n)
    xs = px + np.sin(py / 180 + t * 0.6 * swirl + ph) * speed + t * speed * 0.2
    ys = py + np.cos(px / 210 - t * 0.5 * swirl + ph) * speed - t * speed * 0.35
    w, h = x1 - x0, y1 - y0
    return x0 + (xs - x0) % w, y0 + (ys - y0) % h


def _inside(poly: np.ndarray, pts: np.ndarray) -> np.ndarray:
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    xi, yi = poly[:, 0][None, :], poly[:, 1][None, :]
    xj, yj = np.roll(xi, -1, axis=1), np.roll(yi, -1, axis=1)
    cond = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
    return np.sum(cond, axis=1) % 2 == 1


def sample_inside(path: Path, n: int, seed: int = 0) -> np.ndarray:
    """n random points inside a closed path (for particles that assemble into a shape)."""
    poly = path.main
    x0, y0 = poly.min(axis=0)
    x1, y1 = poly.max(axis=0)
    r = np.random.default_rng(seed)
    out = []
    while sum(len(o) for o in out) < n:
        p = np.stack([r.uniform(x0, x1, n * 2), r.uniform(y0, y1, n * 2)], 1)
        out.append(p[_inside(poly, p)])
    return np.concatenate(out)[:n]
