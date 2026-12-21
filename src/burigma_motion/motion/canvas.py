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
        src = col * a[..., None] if blend != "normal" else None
        if blend == "add":
            region[..., :3] += src
            region[..., 3] = np.maximum(region[..., 3], a)
        elif blend == "screen":
            region[..., :3] = src + region[..., :3] * (1 - src)
            region[..., 3] = a + region[..., 3] * (1 - a)
        elif blend == "erase":
            region *= (1 - a)[..., None]
        else:
            # In place, one channel at a time: the same arithmetic as src + region * (1 - a), without
            # full-size temporaries (bit-identical, ~3x faster on large regions).
            inv = 1 - a
            for c in range(3):
                ch = region[..., c]
                ch *= inv
                ch += a * (col[c] if col.ndim == 1 else col[..., c])
            al = region[..., 3]
            al *= inv
            al += a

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
        if hasattr(paint, "sample"):            # textures: sampled in device pixels
            h, w = cov.shape
            self._composite_arr(cov, x0, y0, paint.sample(self, x0, y0, w, h), opacity, blend)
        elif hasattr(paint, "eval"):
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

    # -- batched primitives
    def dots(self, xs, ys, rs, paint="#FFFFFF", opacity: float = 1.0, alphas=None, blend: str = "normal"):
        """Many circles in one rasterization (particles, droplets, halftones). Design-space arrays."""
        xs, ys, rs = (np.atleast_1d(np.asarray(v, float)) for v in (xs, ys, rs))
        if xs.size == 0:
            return
        rs = np.broadcast_to(rs, xs.shape)
        P = self.m.apply(np.stack([xs, ys], 1))
        R = rs * self.m.uniform_scale
        al = np.ones(xs.shape) if alphas is None else np.broadcast_to(np.asarray(alphas, float), xs.shape)
        keep = (R > 0.05) & (al > 0.003)
        P, R, al = P[keep], R[keep], al[keep]
        if len(P) == 0:
            return
        b = ((P[:, 0] - R).min() - 2, (P[:, 1] - R).min() - 2, (P[:, 0] + R).max() + 2, (P[:, 1] + R).max() + 2)

        def paint_(d, T, ss, o):
            ox, oy = o
            for (x, y), r, a in zip(P, R, al):
                X, Y, rr = (x - ox) * ss, (y - oy) * ss, max(0.5, r * ss)
                d.ellipse((X - rr, Y - rr, X + rr, Y + rr), fill=int(255 * min(1, a)))

        rr = self._raster(paint_, b, ss=3)
        if rr:
            self._fill_cov(rr, paint, opacity, blend)

    def blit_rgba(self, img: np.ndarray, x0: int, y0: int, opacity: float = 1.0):
        """Composite a straight-alpha uint8/float RGBA image at device pixel (x0, y0)."""
        a = img.astype(np.float32)
        if a.max() > 1.0:
            a /= 255.0
        H, W = a.shape[:2]
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(self.W, x0 + W), min(self.H, y0 + H)
        if X1 <= X0 or Y1 <= Y0:
            return
        sub = a[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        al = sub[..., 3:4] * opacity
        dst = self.buf[Y0:Y1, X0:X1]
        dst[..., :3] = sub[..., :3] * al + dst[..., :3] * (1 - al)
        dst[..., 3:4] = al + dst[..., 3:4] * (1 - al)
        self._touch(X0, Y0, X1, Y1)

    def image(self, src, x: float, y: float, w: float | None = None, h: float | None = None,
              anchor: str = "center", opacity: float = 1.0):
        """Place a raster image (your logo, product shot, screenshot) in design space.

        src: a file path (PNG/JPG/WebP; transparency kept) or a PIL image. (x, y) is the anchor point —
        "center" or "topleft" — and w / h the size in design pixels (give one to keep the aspect ratio).
        Follows the current transform (position, scale, rotation) and works inside layers, mattes and
        `layer(warp=Persp(...))`. Images are cached per file, so calling this every frame is cheap."""
        im = _load_image(src)
        iw, ih = im.size
        if w is None and h is None:
            w, h = float(iw), float(ih)
        elif w is None:
            w = h * iw / ih
        elif h is None:
            h = w * ih / iw
        if opacity <= 1e-4 or w <= 0 or h <= 0:
            return
        M = self.m
        s = M.uniform_scale
        cx, cy = (x, y) if anchor == "center" else (x + w / 2, y + h / 2)
        dc = M.apply(np.array([[cx, cy]]))[0]
        dw, dh = max(1, int(round(w * s))), max(1, int(round(h * s)))
        out = im.resize((dw, dh), Image.Resampling.LANCZOS) if (dw, dh) != im.size else im
        rot = M.rotation
        if abs(rot) > 0.05:
            out = out.rotate(-rot, resample=BICUBIC, expand=True)
        self.blit_rgba(np.asarray(out, np.float32) / 255.0, int(round(dc[0] - out.width / 2)), int(round(dc[1] - out.height / 2)), opacity)

    # -- fields: goo / metaballs and shape metamorphosis
    def _alpha_of(self, draw):
        saved, sd = self.buf, self.dirty
        self.buf, self.dirty = np.zeros_like(saved), None
        try:
            draw(self)
            return self.buf[..., 3].copy(), self.dirty
        finally:
            self.buf, self.dirty = saved, sd

    def _field_fill(self, field, box, paint, opacity, threshold, blend):
        x0, y0, x1, y1 = box
        f = field[y0:y1, x0:x1]
        gy, gx = np.gradient(f)
        g = np.sqrt(gx * gx + gy * gy) + 1e-4          # field change per pixel → 1 px anti-aliased edge
        cov = np.clip(0.5 + (f - threshold) / g, 0, 1)
        self._fill_cov((cov.astype(np.float32), x0, y0), paint, opacity, blend)

    def _grow(self, box, r):
        g = int(math.ceil(r * 3)) + 2
        return max(0, box[0] - g), max(0, box[1] - g), min(self.W, box[2] + g), min(self.H, box[3] + g)

    def goo(self, draw, radius: float = 16.0, paint="#FFFFFF", opacity: float = 1.0, threshold: float = 0.5,
            blend: str = "normal"):
        """Gooey / metaball look: shapes drawn by draw(cv) melt together where they come close."""
        a, box = self._alpha_of(draw)
        if box is None:
            return
        r = radius * self.m.uniform_scale
        box = self._grow(box, r)
        x0, y0, x1, y1 = box
        f = np.zeros_like(a)
        f[y0:y1, x0:x1] = blur_arr(a[y0:y1, x0:x1, None], r)[..., 0]
        self._field_fill(f, box, paint, opacity, threshold, blend)

    def metamorph(self, draw_a, draw_b, k: float, radius: float = 22.0, paint="#FFFFFF", opacity: float = 1.0,
                  blend: str = "normal", travel: bool = False):
        """Organic morph between any two drawings (letters, logos, shapes) through approximate signed
        distance fields: the outline flows from A to B without either shape vanishing midway.
        k=0 shows A, k=1 shows B. `radius` adds a little extra melt in the middle of the morph.
        Shapes should overlap; for shapes far apart pass travel=True (both fields slide toward each other's
        centroid, so the blob moves from A's place to B's) or move them yourself."""
        if k <= 0.001 or k >= 0.999:
            return self.goo(draw_a if k <= 0.001 else draw_b, 0.5, paint, opacity, blend=blend)
        fa, ba = self._alpha_of(draw_a)
        fb, bb = self._alpha_of(draw_b)
        boxes = [b for b in (ba, bb) if b]
        if not boxes:
            return
        sc = self.m.uniform_scale
        box = self._grow((min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes),
                          max(b[3] for b in boxes)), 12 * sc)
        x0, y0, x1, y1 = box
        sa, sb = _sdf(fa[y0:y1, x0:x1], sc), _sdf(fb[y0:y1, x0:x1], sc)
        if travel:
            ca, cb = _centroid(fa[y0:y1, x0:x1]), _centroid(fb[y0:y1, x0:x1])
            if ca and cb:
                dx, dy = cb[0] - ca[0], cb[1] - ca[1]
                sa = _shift(sa, dx * k, dy * k)
                sb = _shift(sb, -dx * (1 - k), -dy * (1 - k))
        m = sa * (1 - k) + sb * k
        melt = radius * sc * math.sin(math.pi * k) * 0.35
        if melt > 0.6:
            m = blur_arr(m[..., None], melt)[..., 0]
        f = np.zeros_like(fa)
        f[y0:y1, x0:x1] = m
        self._field_fill(f, box, paint, opacity, 0.0, blend)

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
        """Per-glyph rasterization. Effects: dx, dy, scale, sx, sy (squash/stretch), rot,
        pivot ("center" or "baseline"), opacity, weight."""
        M = self.m
        ds = M.uniform_scale
        rot0 = M.rotation
        placed = []
        for g, e, op in items:
            k = e.get("scale", 1.0)
            sx, sy = e.get("sx", 1.0), e.get("sy", 1.0)
            if k <= 0.01 or sx <= 0.01 or sy <= 0.01:
                continue
            rot = e.get("rot", 0.0)
            ccx, ccy = g.x + g.w / 2 + e.get("dx", 0.0), g.baseline - cap / 2 + e.get("dy", 0.0)
            if e.get("pivot") == "baseline":   # scale/rotate around the foot of the glyph
                px, py = ccx, g.baseline + e.get("dy", 0.0)
                a = math.radians(rot)
                ox, oy = (ccx - px) * sx * k, (ccy - py) * sy * k
                ccx = px + ox * math.cos(a) - oy * math.sin(a)
                ccy = py + ox * math.sin(a) + oy * math.cos(a)
                k_ = 1.0
            else:
                k_ = k
            dc = M.apply(np.array([[ccx, ccy]]))[0]
            placed.append((g, dc, k if e.get("pivot") == "baseline" else k_, rot + rot0, op, e.get("weight", weight), sx, sy))
        if not placed:
            return
        kmax = max(p[2] * max(p[6], p[7]) for p in placed)
        pad = size * ds * 1.7 * kmax
        xs_ = [p[1][0] for p in placed]
        ys_ = [p[1][1] for p in placed]
        b = (min(xs_) - pad, min(ys_) - pad, max(xs_) + pad, max(ys_) + pad)

        def paint_(d, T, ss, o):
            ox, oy = o
            for g, dc, k, rot, op, wt, sx, sy in placed:
                fs = size * ds * k * ss
                f = typo.font(family, fs, wt)
                fill = int(round(255 * min(1.0, op)))
                gx, gy = (dc[0] - ox) * ss, (dc[1] - oy) * ss
                capd = cap * ds * k * ss
                w = f.getlength(g.ch)
                if abs(rot) < 0.05 and abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3:
                    d.text((gx - w / 2, gy + capd / 2), g.ch, font=f, fill=fill, anchor="ls")
                    continue
                side = int(fs * 2) + 4
                tile = Image.new("L", (side, side), 0)
                ImageDraw.Draw(tile).text((side / 2 - w / 2, side / 2 + capd / 2), g.ch, font=f, fill=fill, anchor="ls")
                a = math.radians(rot)
                ca, sa = math.cos(a), math.sin(a)
                A = np.array([[ca * sx, -sa * sy], [sa * sx, ca * sy]])
                if abs(np.linalg.det(A)) < 1e-6:
                    continue
                inv = np.linalg.inv(A)
                out = int(side * max(sx, sy) * 1.2) + 4
                oc, ic = out / 2, side / 2
                # Only resample the window the glyph's ink can reach: everything else in the square
                # output would be empty. Same mapping, far fewer pixels.
                tx, ty = side / 2 - w / 2, side / 2 + capd / 2
                l_, t_, r_, b_ = f.getbbox(g.ch, anchor="ls")
                src = np.array([[tx + l_ - 4, ty + t_ - 4], [tx + r_ + 4, ty + t_ - 4],
                                [tx + l_ - 4, ty + b_ + 4], [tx + r_ + 4, ty + b_ + 4]]) - ic
                dst = src @ A.T + oc
                X0, Y0 = max(0, int(math.floor(dst[:, 0].min())) - 2), max(0, int(math.floor(dst[:, 1].min())) - 2)
                X1, Y1 = min(out, int(math.ceil(dst[:, 0].max())) + 2), min(out, int(math.ceil(dst[:, 1].max())) + 2)
                if X1 <= X0 or Y1 <= Y0:
                    continue
                c0 = ic - inv[0, 0] * (oc - X0) - inv[0, 1] * (oc - Y0)
                c1 = ic - inv[1, 0] * (oc - X0) - inv[1, 1] * (oc - Y0)
                warped = tile.transform((X1 - X0, Y1 - Y0), Image.Transform.AFFINE,
                                        (inv[0, 0], inv[0, 1], c0, inv[1, 0], inv[1, 1], c1), resample=BICUBIC)
                _max_paste(d._image, warped, int(round(gx - out / 2)) + X0, int(round(gy - out / 2)) + Y0)

        r = self._raster(paint_, b, ss=3)
        if r:
            self._fill_cov(r, paint, 1.0, blend)

    # -- layers & mattes
    @contextmanager
    def layer(self, opacity: float = 1.0, blend: str = "normal", matte=None, invert: bool = False,
              blur: float = 0.0, glow: tuple | None = None, warp=None):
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
            if box is not None and warp is not None:
                lay_full, box = self._warp(lay_full, box, warp)
            if box is not None:
                self._merge_layer(lay_full, box, opacity, blend, matte, invert, blur, glow)

    def _warp(self, lay, box, persp):
        """Project a flat layer through a perspective camera (Persp); bilinear resampling."""
        S = self._m[0].m
        H = S @ persp.homography() @ np.linalg.inv(S)
        if abs(np.linalg.det(H)) < 1e-9 * max(1.0, abs(H[2, 2]) ** 3):
            return lay, None          # plane seen exactly edge-on: nothing visible
        x0, y0, x1, y1 = box
        corners = np.array([[x0, y0, 1], [x1, y0, 1], [x1, y1, 1], [x0, y1, 1]], float) @ H.T
        if np.any(corners[:, 2] <= 1e-6):
            return lay, None
        c = corners[:, :2] / corners[:, 2:3]
        X0, Y0 = max(0, int(c[:, 0].min()) - 1), max(0, int(c[:, 1].min()) - 1)
        X1, Y1 = min(self.W, int(c[:, 0].max()) + 2), min(self.H, int(c[:, 1].max()) + 2)
        if X1 <= X0 or Y1 <= Y0:
            return lay, None
        try:
            Hi = np.linalg.inv(H)
        except np.linalg.LinAlgError:
            return lay, None
        ys, xs = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
        den = Hi[2, 0] * xs + Hi[2, 1] * ys + Hi[2, 2]
        sx = (Hi[0, 0] * xs + Hi[0, 1] * ys + Hi[0, 2]) / den
        sy = (Hi[1, 0] * xs + Hi[1, 1] * ys + Hi[1, 2]) / den
        ix, iy = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
        fx, fy = (sx - ix)[..., None], (sy - iy)[..., None]
        valid = (ix >= 0) & (iy >= 0) & (ix < self.W - 1) & (iy < self.H - 1)
        ix, iy = np.clip(ix, 0, self.W - 2), np.clip(iy, 0, self.H - 2)
        a = lay[iy, ix] * (1 - fx) * (1 - fy) + lay[iy, ix + 1] * fx * (1 - fy) + \
            lay[iy + 1, ix] * (1 - fx) * fy + lay[iy + 1, ix + 1] * fx * fy
        a *= valid[..., None]
        out = np.zeros_like(lay)
        out[Y0:Y1, X0:X1] = a
        return out, (X0, Y0, X1, Y1)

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
        key = (id(paint), self.W, self.H) if (hasattr(paint, "eval") or hasattr(paint, "sample")) else None
        if key and key in _BG:
            col = _BG[key]
        elif key and hasattr(paint, "sample"):
            col = _BG[key] = paint.sample(self, 0, 0, self.W, self.H).astype(np.float32)
        elif key and key in _BG:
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
_IMAGES: dict = {}


def _load_image(src) -> Image.Image:
    """RGBA image from a path (cached by path and modification time) or a PIL image."""
    if isinstance(src, Image.Image):
        return src if src.mode == "RGBA" else src.convert("RGBA")
    import os
    p = os.path.abspath(str(src))
    if not os.path.isfile(p):
        raise FileNotFoundError(f"image not found: {src}")
    key = (p, os.path.getmtime(p))
    if key not in _IMAGES:
        _IMAGES[key] = Image.open(p).convert("RGBA")
    return _IMAGES[key]


def _max_paste(dst: Image.Image, tile: Image.Image, x: int, y: int):
    """Lighten-paste an L tile into an L image (handles clipping)."""
    from PIL import ImageChops
    W, H = dst.size
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + tile.width), min(H, y + tile.height)
    if x1 <= x0 or y1 <= y0:
        return
    t = tile.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    dst.paste(ImageChops.lighter(dst.crop((x0, y0, x1, y1)), t), (x0, y0))


def _chamfer(mask: np.ndarray, cap: float) -> np.ndarray:
    """Distance (px, 8-neighbour chamfer ≈ Euclidean) from every pixel to the nearest True pixel, capped."""
    # Same relaxation as the 8-neighbour form, factored: min(a, b) + c == min(a + c, b + c) exactly in
    # floating point, so the vertical pair is reduced once and reused for the diagonals (bit-identical, ~2x faster).
    H, W = mask.shape
    p = np.full((H + 2, W + 2), cap, np.float32)
    p[1:-1, 1:-1] = np.where(mask, 0.0, cap)
    d = p[1:-1, 1:-1]
    v = np.empty((H, W + 2), np.float32)
    n = np.empty((H, W), np.float32)
    t = np.empty((H, W), np.float32)
    one, diag = np.float32(1), np.float32(1.4142)
    for _ in range(int(cap) + 1):
        np.minimum(p[:-2, :], p[2:, :], out=v)              # up / down, for all columns incl. the border
        np.minimum(v[:, :-2], v[:, 2:], out=n)              # the four diagonals
        n += diag
        np.minimum(p[1:-1, :-2], p[1:-1, 2:], out=t)        # left / right
        np.minimum(t, v[:, 1:-1], out=t)                    # ... and up / down
        t += one
        np.minimum(n, t, out=n)
        np.minimum(n, d, out=n)
        if np.array_equal(n, d):
            break
        d[...] = n
    return d.copy()


def _centroid(a: np.ndarray):
    s = float(a.sum())
    if s <= 1e-6:
        return None
    ys, xs = np.indices(a.shape)
    return float((xs * a).sum() / s), float((ys * a).sum() / s)


def _shift(f: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Translate a distance field by whole pixels; uncovered area becomes 'far outside'."""
    ix, iy = int(round(dx)), int(round(dy))
    out = np.full_like(f, float(f.max()))
    H, W = f.shape
    if abs(ix) >= W or abs(iy) >= H:
        return out
    out[max(0, iy):H + min(0, iy), max(0, ix):W + min(0, ix)] = f[max(0, -iy):H - max(0, iy), max(0, -ix):W - max(0, ix)]
    return out


def _sdf(a: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """Signed distance in px (+ inside) from a coverage mask, with sub-pixel edge from coverage."""
    cap = float(max(6.0, min(56.0, 48.0 * scale)))
    inside = a >= 0.5
    return _chamfer(~inside, cap) - _chamfer(inside, cap) + (a - 0.5)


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
