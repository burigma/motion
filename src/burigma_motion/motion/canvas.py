"""Film canvas: premultiplied float RGBA, supersampled vector masks, paints, layers and mattes.

Coordinates are design pixels (e.g. 1920×1080); a render scale maps them to device
pixels, so previews and finals share one composition. Every shape is rasterized from
its vector outline with 2–4× supersampling inside its own bounding box.
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from ..util import hex_rgb
from . import typo
from .geom import Mat, Path, trim as trim_pts

BOX = Image.Resampling.BOX
BICUBIC = Image.Resampling.BICUBIC
BILINEAR = Image.Resampling.BILINEAR


def rgb(c) -> np.ndarray:
    if isinstance(c, np.ndarray):
        return c.astype(np.float32)
    if isinstance(c, (tuple, list)) and all(isinstance(v, float) and v <= 1.0 for v in c[:3]):
        return np.array(c[:3], np.float32)
    return np.array(hex_rgb(c), np.float32) / 255.0


def mixc(a, b, k: float) -> np.ndarray:
    a, b = rgb(a), rgb(b)
    return a + (b - a) * float(k)


# ------------------------------------------------------------------ paints
@dataclass
class Linear:
    """Linear gradient between two design-space points. stops: [(pos, color), …]."""
    p0: tuple
    p1: tuple
    stops: list

    def eval(self, xs, ys, m: Mat):
        p0, p1 = m.apply(np.array([self.p0, self.p1]))
        d = p1 - p0
        L2 = float(d @ d) or 1.0
        k = ((xs - p0[0]) * d[0] + (ys - p0[1]) * d[1]) / L2
        return _stops(np.clip(k, 0, 1), self.stops)


@dataclass
class Radial:
    center: tuple
    radius: float
    stops: list

    def eval(self, xs, ys, m: Mat):
        c = m.apply(np.array([self.center]))[0]
        r = self.radius * m.uniform_scale
        k = np.sqrt((xs - c[0]) ** 2 + (ys - c[1]) ** 2) / max(1e-6, r)
        return _stops(np.clip(k, 0, 1), self.stops)


def _stops(k, stops):
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.stack([rgb(s[1]) for s in stops])
    out = np.empty(k.shape + (3,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(k, pos, cols[:, ch])
    return out


# ------------------------------------------------------------------ text layout result
@dataclass
class Glyph:
    ch: str
    x: float          # left, design units (before per-glyph effects)
    w: float
    baseline: float


@dataclass
class TextRun:
    glyphs: list
    x0: float
    x1: float
    baseline: float
    cap: float
    size: float

    @property
    def width(self):
        return self.x1 - self.x0

    def span(self, a: int, b: int):
        """Design-space x range of glyphs a..b-1."""
        gs = self.glyphs[a:b]
        return (gs[0].x, gs[-1].x + gs[-1].w) if gs else (self.x0, self.x0)


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, width: int, height: int, scale: float = 1.0):
        self.dw, self.dh, self.scale = width, height, scale
        self.W, self.H = max(2, int(round(width * scale)) // 2 * 2), max(2, int(round(height * scale)) // 2 * 2)
        self.buf = np.zeros((self.H, self.W, 4), np.float32)
        self._m = [Mat.scale(self.W / width, self.H / height)]
        self.dirty = None  # (x0, y0, x1, y1) of everything drawn into the current buffer

    def _touch(self, x0, y0, x1, y1):
        d = self.dirty
        self.dirty = (x0, y0, x1, y1) if d is None else (min(d[0], x0), min(d[1], y0), max(d[2], x1), max(d[3], y1))

    # -- transforms
    @property
    def m(self) -> Mat:
        return self._m[-1]

    @contextmanager
    def push(self, m: Mat):
        self._m.append(self._m[-1] @ m)
        try:
            yield self
        finally:
            self._m.pop()

    def at(self, x=0.0, y=0.0, scale=1.0, rot=0.0, pivot=None):
        """Context: translate to (x, y), then rotate/scale around pivot (default: the new origin)."""
        px, py = pivot if pivot is not None else (0.0, 0.0)
        m = Mat.translate(x, y) @ Mat.around(px, py, Mat.rotate(rot) @ Mat.scale(scale))
        return self.push(m)

    # -- compositing
    def _composite(self, cov: np.ndarray, x0: int, y0: int, paint, opacity: float, blend: str = "normal"):
        if opacity <= 1e-4:
            return
        h, w = cov.shape
        self._touch(x0, y0, x0 + w, y0 + h)
        region = self.buf[y0:y0 + h, x0:x0 + w]
        a = cov * opacity
        if callable(getattr(paint, "eval", None)):
            ys, xs = np.mgrid[y0:y0 + h, x0:x0 + w].astype(np.float32) + 0.5
            col = paint.eval(xs, ys, Mat())
        else:
            col = rgb(paint)
        src = col * a[..., None]
        if blend == "add":
            region[..., :3] += src
            region[..., 3] = np.maximum(region[..., 3], a)
        elif blend == "screen":
            region[..., :3] = src + region[..., :3] * (1 - src)
            region[..., 3] = a + region[..., 3] * (1 - a)
        elif blend == "erase":
            region *= (1 - a)[..., None]
        else:
            inv = (1 - a)[..., None]
            region[..., :3] = src + region[..., :3] * inv
            region[..., 3] = a + region[..., 3] * inv[..., 0]

    def _raster(self, painter, bbox, ss=None):
        """Rasterize with `painter(draw, T)` in device space; returns (coverage, x0, y0) or None."""
        x0, y0, x1, y1 = bbox
        x0, y0 = max(0, int(math.floor(x0)) - 1), max(0, int(math.floor(y0)) - 1)
        x1, y1 = min(self.W, int(math.ceil(x1)) + 1), min(self.H, int(math.ceil(y1)) + 1)
        if x1 <= x0 or y1 <= y0:
            return None
        w, h = x1 - x0, y1 - y0
        if ss is None:
            area = w * h
            ss = 4 if area < 350_000 else 3 if area < 1_200_000 else 2
        im = Image.new("L", (w * ss, h * ss), 0)
        painter(ImageDraw.Draw(im), lambda P: [((x - x0) * ss, (y - y0) * ss) for x, y in P], ss, (x0, y0))
        if ss > 1:
            im = im.resize((w, h), BOX)
        return np.asarray(im, np.float32) / 255.0, x0, y0

    # -- shapes
    def fill(self, path: Path, paint="#FFFFFF", opacity: float = 1.0, blend: str = "normal", ss=None):
        dp = path.transformed(self.m)
        if not dp.contours:
            return
        b = dp.bounds()

        def paint_(d, T, s, o):
            for c, closed, hole in zip(dp.contours, dp.closed, dp.holes):
                if len(c) >= 3:
                    d.polygon(T(c), fill=0 if hole else 255)

        r = self._raster(paint_, b, ss)
        if r:
            self._fill_cov(r, paint, opacity, blend)

    def _fill_cov(self, r, paint, opacity, blend):
        cov, x0, y0 = r
        if hasattr(paint, "eval"):
            h, w = cov.shape
            ys, xs = np.mgrid[y0:y0 + h, x0:x0 + w].astype(np.float32) + 0.5
            col = paint.eval(xs, ys, self.m)
            self._composite_arr(cov, x0, y0, col, opacity, blend)
        else:
            self._composite(cov, x0, y0, paint, opacity, blend)

    def _composite_arr(self, cov, x0, y0, col, opacity, blend):
        class _P:
            def __init__(s, c): s.c = c
            def eval(s, *a): return s.c
        self._composite(cov, x0, y0, _P(col), opacity, blend)

    def stroke(self, path: Path, width: float, paint="#FFFFFF", opacity: float = 1.0, trim=(0.0, 1.0),
               caps: bool = True, blend: str = "normal"):
        wd = width * self.m.uniform_scale
        polys = []
        for c, closed in zip(path.contours, path.closed):
            pts = trim_pts(c, trim[0], trim[1], closed) if trim != (0.0, 1.0) else (np.vstack([c, c[:1]]) if closed else c)
            if len(pts) >= 2:
                polys.append(self.m.apply(pts))
        if not polys:
            return
        a = np.concatenate(polys)
        hw = wd / 2 + 2
        b = (a[:, 0].min() - hw, a[:, 1].min() - hw, a[:, 0].max() + hw, a[:, 1].max() + hw)

        def paint_(d, T, s, o):
            for p in polys:
                q = T(p)
                d.line(q, fill=255, width=max(1, int(round(wd * s))), joint="curve")
                if caps:
                    rr = wd * s / 2
                    for x, y in (q[0], q[-1]):
                        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=255)

        r = self._raster(paint_, b)
        if r:
            self._fill_cov(r, paint, opacity, blend)

    # -- text
    def text(self, s: str, x: float, y: float, size: float, paint="#FFFFFF", *, family="sans", weight=400,
             align="left", tracking=0.0, opacity: float = 1.0, fx=None, blend="normal", measure_only=False) -> TextRun:
        """Draw one line with its baseline at y. fx(i, glyph) may return a dict with
        dx, dy, scale, rot (deg), opacity, weight, paint — per-glyph kinetic typography."""
        xs = typo.advances(s, family, size, weight, tracking)
        total = xs[-1]
        left = x - {"left": 0, "center": total / 2, "right": total}[align]
        cap = typo.metrics(family, size, weight)[0]
        glyphs = [Glyph(ch, left + xs[i], xs[i + 1] - xs[i], y) for i, ch in enumerate(s)]
        run = TextRun(glyphs, left, left + total, y, cap, size)
        if measure_only or opacity <= 1e-4:
            return run
        groups: dict = {}
        for i, g in enumerate(glyphs):
            if g.ch == " ":
                continue
            e = fx(i, g) if fx else None
            e = e or {}
            op = opacity * e.get("opacity", 1.0)
            if op <= 1e-3:
                continue
            p = e.get("paint", paint)
            key = id(p) if hasattr(p, "eval") else str(p)
            groups.setdefault(key, (p, []))[1].append((g, e, op))
        for p, items in groups.values():
            self._glyphs(items, family, size, weight, cap, p, blend)
        return run

    def _glyphs(self, items, family, size, weight, cap, paint, blend):
        M = self.m
        ds = M.uniform_scale
        rot0 = M.rotation
        placed = []
        for g, e, op in items:
            k = e.get("scale", 1.0)
            if k <= 0.01:
                continue
            cx, cy = g.x + g.w / 2 + e.get("dx", 0.0), g.baseline - cap / 2 + e.get("dy", 0.0)
            dc = M.apply(np.array([[cx, cy]]))[0]
            placed.append((g, dc, k, e.get("rot", 0.0) + rot0, op, e.get("weight", weight)))
        if not placed:
            return
        pad = size * ds * 1.6
        xs_ = [p[1][0] for p in placed]
        ys_ = [p[1][1] for p in placed]
        kmax = max(p[2] for p in placed)
        b = (min(xs_) - pad * kmax, min(ys_) - pad * kmax, max(xs_) + pad * kmax, max(ys_) + pad * kmax)

        def paint_(d, T, ss, o):
            ox, oy = o
            for g, dc, k, rot, op, wt in placed:
                fs = size * ds * k * ss
                f = typo.font(family, fs, wt)
                fill = int(round(255 * min(1.0, op)))
                gx, gy = (dc[0] - ox) * ss, (dc[1] - oy) * ss
                capd = cap * ds * k * ss
                if abs(rot) < 0.05:
                    w = f.getlength(g.ch)
                    d.text((gx - w / 2, gy + capd / 2), g.ch, font=f, fill=fill, anchor="ls")
                else:
                    w = f.getlength(g.ch)
                    side = int(fs * 2) + 4
                    tile = Image.new("L", (side, side), 0)
                    ImageDraw.Draw(tile).text((side / 2 - w / 2, side / 2 + capd / 2), g.ch, font=f, fill=fill, anchor="ls")
                    tile = tile.rotate(-rot, resample=BICUBIC)
                    d._image.paste(255, (int(gx - side / 2), int(gy - side / 2)), tile) if False else \
                        _max_paste(d._image, tile, int(round(gx - side / 2)), int(round(gy - side / 2)))

        r = self._raster(paint_, b, ss=3)
        if r:
            self._fill_cov(r, paint, 1.0, blend)

    # -- layers & mattes
    @contextmanager
    def layer(self, opacity: float = 1.0, blend: str = "normal", matte=None, invert: bool = False,
              blur: float = 0.0, glow: tuple | None = None):
        """Draw into an offscreen layer, then composite it.
        matte: callable(canvas) that draws the matte shapes; its alpha masks the layer (track matte).
        glow: (radius, strength) adds a blurred, additive copy (bloom)."""
        saved, saved_dirty = self.buf, self.dirty
        self.buf, self.dirty = np.zeros_like(saved), None
        try:
            yield self
        finally:
            lay_full, box = self.buf, self.dirty
            self.buf, self.dirty = saved, saved_dirty
            if box is not None:
                self._merge_layer(lay_full, box, opacity, blend, matte, invert, blur, glow)

    def _merge_layer(self, lay_full, box, opacity, blend, matte, invert, blur, glow):
        sc = self.m.uniform_scale
        grow = int(math.ceil(3 * max(blur, glow[0] if glow else 0) * sc)) + 2
        x0, y0 = max(0, box[0] - grow), max(0, box[1] - grow)
        x1, y1 = min(self.W, box[2] + grow), min(self.H, box[3] + grow)
        if x1 <= x0 or y1 <= y0:
            return
        lay = lay_full[y0:y1, x0:x1]
        if matte is not None:
            saved, saved_dirty = self.buf, self.dirty
            self.buf, self.dirty = np.zeros_like(saved), None
            matte(self)
            a = self.buf[y0:y1, x0:x1, 3:4]
            self.buf, self.dirty = saved, saved_dirty
            lay = lay * ((1 - a) if invert else a)
        if blur > 0.3:
            lay = blur_arr(lay, blur * sc)
        gl = blur_arr(lay, glow[0] * sc) * glow[1] if glow else None
        if opacity < 1:
            lay = lay * opacity
        dst = self.buf[y0:y1, x0:x1]
        if blend == "add":
            dst[..., :3] += lay[..., :3]
            dst[..., 3] = np.maximum(dst[..., 3], lay[..., 3])
        elif blend == "screen":
            dst[..., :3] = lay[..., :3] + dst[..., :3] * (1 - lay[..., :3])
            dst[..., 3] = lay[..., 3] + dst[..., 3] * (1 - lay[..., 3])
        else:
            dst *= 1 - lay[..., 3:4]
            dst += lay
        if gl is not None:
            dst[..., :3] += gl[..., :3] * min(1.0, opacity)
        self._touch(x0, y0, x1, y1)

    def background(self, paint):
        """Fill the whole frame (under everything already drawn). Static paints are cached."""
        key = (id(paint), self.W, self.H) if hasattr(paint, "eval") else None
        if key and key in _BG:
            col = _BG[key]
        elif key:
            ys, xs = np.mgrid[0:self.H, 0:self.W].astype(np.float32) + 0.5
            col = _BG[key] = paint.eval(xs, ys, self._m[0]).astype(np.float32)
        else:
            col = rgb(paint)
        if self.dirty is None:          # empty canvas: plain copy
            self.buf[..., :3] = col
        else:
            inv = 1 - self.buf[..., 3:4]
            self.buf[..., :3] = self.buf[..., :3] + col * inv
        self.buf[..., 3] = 1.0

    def to_rgb8(self) -> np.ndarray:
        return (np.clip(self.buf[..., :3], 0, 1) * 255 + 0.5).astype(np.uint8)


_BG: dict = {}


def _max_paste(dst: Image.Image, tile: Image.Image, x: int, y: int):
    """Lighten-paste an L tile into an L image (handles clipping)."""
    from PIL import ImageChops
    W, H = dst.size
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + tile.width), min(H, y + tile.height)
    if x1 <= x0 or y1 <= y0:
        return
    t = tile.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    dst.paste(ImageChops.lighter(dst.crop((x0, y0, x1, y1)), t), (x0, y0))


def _box(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    if r < 1:
        return a
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    p = np.pad(a, pad, mode="edge")
    c = np.cumsum(p, axis=axis, dtype=np.float32)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return (hi - lo) / (2 * r + 1)


def blur_arr(a: np.ndarray, radius: float) -> np.ndarray:
    """Gaussian-like blur (3 box passes) of a premultiplied float image, at reduced resolution."""
    H, W, C = a.shape
    f = max(1, min(8, int(radius / 4)))
    if f > 1:
        h2, w2 = H // f, W // f
        small = a[: h2 * f, : w2 * f].reshape(h2, f, w2, f, C).mean(axis=(1, 3))
    else:
        small = a
    sigma = radius / f
    r = max(1, int(round(math.sqrt(12 * sigma * sigma / 3 + 1) / 2)))
    out = small
    for _ in range(3):
        out = _box(_box(out, r, 0), r, 1)
    if f > 1:
        up = np.empty((H, W, C), np.float32)
        for c in range(C):
            up[..., c] = np.asarray(Image.fromarray(np.ascontiguousarray(out[..., c]), mode="F").resize((W, H), BILINEAR),
                                    np.float32)
        return up
    return out
