"""Canvas: antialiased 2D drawing on a Pillow RGB frame.

Static shapes (rounded rects, ellipses, text, glows) are rendered once into cached
RGBA sprites and pasted per frame. Free-form shapes (polygons, strokes, arcs) are
drawn supersampled into a small local mask. Everything is deterministic.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import fonts as _fonts
from ..util import hex_rgb

BICUBIC = Image.Resampling.BICUBIC
LANCZOS = Image.Resampling.LANCZOS
BOX = Image.Resampling.BOX

_LUTS = [[int(v * k / 255) for v in range(256)] for k in range(256)]


def rgba(color, alpha: float = 1.0) -> tuple[int, int, int, int]:
    r, g, b = hex_rgb(color)
    return r, g, b, int(round(255 * max(0.0, min(1.0, alpha))))


def fade(spr: Image.Image, opacity: float) -> Image.Image:
    if opacity >= 0.999:
        return spr
    k = int(round(max(0.0, min(1.0, opacity)) * 255))
    out = spr.copy()
    out.putalpha(spr.getchannel("A").point(_LUTS[k]))
    return out


# ---------------------------------------------------------------- cached sprites

@lru_cache(maxsize=768)
def rrect_sprite(w: int, h: int, r: int, color: tuple, ss: int = 3) -> Image.Image:
    w, h = max(1, w), max(1, h)
    r = max(0, min(r, w // 2, h // 2))
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=r * ss, fill=255)
    m = m.resize((w, h), BOX)
    spr = Image.new("RGBA", (w, h), color[:3] + (0,))
    a = m if color[3] == 255 else m.point(_LUTS[color[3]])
    spr.putalpha(a)
    return spr


@lru_cache(maxsize=512)
def ellipse_sprite(w: int, h: int, color: tuple, ss: int = 4) -> Image.Image:
    w, h = max(1, w), max(1, h)
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).ellipse((0, 0, w * ss - 1, h * ss - 1), fill=255)
    m = m.resize((w, h), BOX)
    spr = Image.new("RGBA", (w, h), color[:3] + (0,))
    spr.putalpha(m if color[3] == 255 else m.point(_LUTS[color[3]]))
    return spr


@lru_cache(maxsize=256)
def blurred(kind: str, w: int, h: int, r: int, color: tuple, blur: int) -> Image.Image:
    """Soft shadow / glow sprite: a shape blurred with padding around it."""
    pad = blur * 3
    base = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), color[:3] + (0,))
    shape = rrect_sprite(w, h, r, color) if kind == "rrect" else ellipse_sprite(w, h, color)
    base.paste(shape, (pad, pad), shape)
    return base.filter(ImageFilter.GaussianBlur(blur))


@lru_cache(maxsize=2048)
def text_sprite(text: str, font_path: str, size: int, color: tuple) -> tuple[Image.Image, int, int]:
    """Returns (sprite, pad, ascent). The baseline sits at y = pad + ascent."""
    font = _fonts.load(font_path, size)
    asc, desc = font.getmetrics()
    pad = max(2, size // 6)
    w = int(math.ceil(font.getlength(text))) + 2 * pad
    h = asc + desc + 2 * pad
    spr = Image.new("RGBA", (max(1, w), h), color[:3] + (0,))
    ImageDraw.Draw(spr).text((pad, pad + asc), text, font=font, fill=color, anchor="ls")
    return spr, pad, asc


@lru_cache(maxsize=64)
def gradient(w: int, h: int, c0: tuple, c1: tuple, angle: float = 90.0, radial: bool = False) -> Image.Image:
    """Linear (angle in degrees, 90 = top→bottom) or radial gradient, computed small and scaled up."""
    sw, sh = max(2, w // 8), max(2, h // 8)
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    xx /= sw - 1
    yy /= sh - 1
    if radial:
        k = np.sqrt((xx - 0.5) ** 2 * (w / max(w, h)) ** 2 * 4 + (yy - 0.42) ** 2 * (h / max(w, h)) ** 2 * 4)
        k = np.clip(k / 1.1, 0, 1)
    else:
        a = math.radians(angle)
        k = (xx - 0.5) * math.cos(a) + (yy - 0.5) * math.sin(a)
        k = (k - k.min()) / max(1e-6, k.max() - k.min())
    k = k * k * (3 - 2 * k)
    c0a, c1a = np.array(c0[:3], np.float32), np.array(c1[:3], np.float32)
    arr = c0a + (c1a - c0a) * k[..., None]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB").resize((w, h), BICUBIC)


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w: int, h: int, color=(0, 0, 0)):
        self.W, self.H = w, h
        self.img = Image.new("RGB", (w, h), hex_rgb(color))
        self.draw = ImageDraw.Draw(self.img)

    # -- raster helpers
    def fill(self, color):
        self.img.paste(hex_rgb(color), (0, 0, self.W, self.H))

    def image(self, im: Image.Image, x: float = 0, y: float = 0):
        self.img.paste(im, (int(x), int(y)))

    def overlay(self, color, opacity: float):
        if opacity <= 0.003:
            return
        k = int(round(min(1.0, opacity) * 255))
        self.img.paste(hex_rgb(color), (0, 0, self.W, self.H), Image.new("L", (self.W, self.H), k))

    def sprite(self, spr: Image.Image, x: float, y: float, anchor=(0.5, 0.5), opacity: float = 1.0,
               scale: float | tuple = 1.0, rot: float = 0.0):
        """Paste an RGBA sprite with its anchor point at (x, y). Scale may be (sx, sy). rot in degrees, CCW."""
        if opacity <= 0.003:
            return
        sx, sy = (scale, scale) if not isinstance(scale, tuple) else scale
        if sx <= 0.01 or sy <= 0.01:
            return
        if abs(sx - 1) > 0.002 or abs(sy - 1) > 0.002:
            nw, nh = max(1, int(round(spr.width * sx))), max(1, int(round(spr.height * sy)))
            spr = spr.resize((nw, nh), BICUBIC if (sx > 1 or sy > 1) else LANCZOS)
        ax, ay = anchor
        if abs(rot) > 0.05:
            # rotate around the anchor point: expand, then find where the anchor moved
            w, h = spr.size
            ox, oy = w * ax - w / 2, h * ay - h / 2
            spr = spr.rotate(rot, resample=BICUBIC, expand=True)
            a = math.radians(rot)
            rx, ry = ox * math.cos(a) + oy * math.sin(a), -ox * math.sin(a) + oy * math.cos(a)
            px, py = x - spr.width / 2 - rx, y - spr.height / 2 - ry
        else:
            px, py = x - spr.width * ax, y - spr.height * ay
        if opacity < 0.999:
            spr = fade(spr, opacity)
        self.img.paste(spr, (int(round(px)), int(round(py))), spr)

    # -- shapes
    def rect(self, x0, y0, x1, y1, color, r: float = 0, opacity: float = 1.0, alpha: float = 1.0):
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        if w < 1 or h < 1 or opacity <= 0.003:
            return
        if r <= 0.5 and opacity * alpha >= 0.999:
            self.img.paste(hex_rgb(color), (int(round(x0)), int(round(y0)), int(round(x0)) + w, int(round(y0)) + h))
            return
        if max(w, h) > 1400:  # huge panels: paste a constant mask instead of caching a giant sprite
            k = int(round(255 * opacity * alpha))
            self.img.paste(hex_rgb(color), (int(round(x0)), int(round(y0)), int(round(x0)) + w, int(round(y0)) + h),
                           Image.new("L", (w, h), k))
            return
        spr = rrect_sprite(w, h, int(round(r)), rgba(color, alpha))
        self.sprite(spr, x0, y0, anchor=(0, 0), opacity=opacity)

    def circle(self, cx, cy, r, color, opacity: float = 1.0, alpha: float = 1.0):
        d = int(round(2 * r))
        if d < 1:
            return
        self.sprite(ellipse_sprite(d, d, rgba(color, alpha)), cx, cy, opacity=opacity)

    def disc(self, cx, cy, r, color, opacity: float = 1.0, ss: int = 2):
        """Circle drawn into a local mask; use for large or constantly resizing circles."""
        if r < 0.5:
            return
        self._mask_paste((cx - r, cy - r, cx + r, cy + r), color, opacity,
                         lambda d, T, s: d.ellipse((*T(cx - r, cy - r), *T(cx + r, cy + r)), fill=255), ss)

    def ellipse(self, cx, cy, rx, ry, color, opacity: float = 1.0, rot: float = 0.0):
        w, h = int(round(2 * rx)), int(round(2 * ry))
        if w < 1 or h < 1:
            return
        self.sprite(ellipse_sprite(w, h, rgba(color)), cx, cy, opacity=opacity, rot=rot)

    def shadow(self, x0, y0, x1, y1, r: float = 0, blur: int = 24, opacity: float = 0.35, dy: float = 0,
               color=(0, 0, 0), kind: str = "rrect"):
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        if w < 2 or h < 2:
            return
        blur = max(2, int(blur))
        spr = blurred(kind, w, h, int(r), rgba(color), blur)
        self.sprite(spr, (x0 + x1) / 2, (y0 + y1) / 2 + dy, opacity=opacity)

    def glow(self, cx, cy, r, color, opacity: float = 0.5):
        d = int(round(2 * r))
        if d < 4:
            return
        blur = max(4, d // 5)
        self.sprite(blurred("ellipse", d, d, 0, rgba(color), blur), cx, cy, opacity=opacity)

    # -- supersampled vector drawing into a local mask
    def _mask_paste(self, bbox, color, opacity, painter, ss: int = 3):
        x0, y0, x1, y1 = bbox
        x0, y0 = max(0, int(math.floor(x0)) - 2), max(0, int(math.floor(y0)) - 2)
        x1, y1 = min(self.W, int(math.ceil(x1)) + 2), min(self.H, int(math.ceil(y1)) + 2)
        if x1 <= x0 or y1 <= y0 or opacity <= 0.003:
            return
        w, h = x1 - x0, y1 - y0
        m = Image.new("L", (w * ss, h * ss), 0)
        painter(ImageDraw.Draw(m), lambda x, y: ((x - x0) * ss, (y - y0) * ss), ss)
        m = m.resize((w, h), BOX)
        if opacity < 0.999:
            m = m.point(_LUTS[int(round(opacity * 255))])
        self.img.paste(hex_rgb(color), (x0, y0, x1, y1), m)

    def poly(self, pts, color, opacity: float = 1.0, ss: int = 3):
        if len(pts) < 3:
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self._mask_paste((min(xs), min(ys), max(xs), max(ys)), color, opacity,
                         lambda d, T, s: d.polygon([T(x, y) for x, y in pts], fill=255), ss)

    def polys(self, shapes, color, opacity: float = 1.0, ss: int = 1):
        """Several polygons in one mask (cheap for large soft backgrounds)."""
        pts = [p for s in shapes for p in s]
        if not pts:
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]

        def paint(d, T, s):
            for sh in shapes:
                d.polygon([T(x, y) for x, y in sh], fill=255)

        self._mask_paste((min(xs), min(ys), max(xs), max(ys)), color, opacity, paint, ss)

    def stroke(self, pts, width: float, color, opacity: float = 1.0, closed: bool = False, caps: bool = True,
               ss: int = 3):
        if len(pts) < 2 or width <= 0:
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        hw = width / 2 + 1
        P = list(pts) + ([pts[0]] if closed else [])

        def paint(d, T, ss):
            q = [T(x, y) for x, y in P]
            d.line(q, fill=255, width=max(1, int(round(width * ss))), joint="curve")
            if caps and not closed:
                rr = width * ss / 2
                for x, y in (q[0], q[-1]):
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=255)

        self._mask_paste((min(xs) - hw, min(ys) - hw, max(xs) + hw, max(ys) + hw), color, opacity, paint, ss)

    def arc(self, cx, cy, r, width, a0: float, a1: float, color, opacity: float = 1.0, caps: bool = True):
        """Arc from a0 to a1 degrees, 0 = 12 o'clock, clockwise."""
        if a1 - a0 <= 0.2:
            return
        hw = width / 2 + 1

        def paint(d, T, ss):
            X, Y = T(cx, cy)
            R = r * ss
            d.arc((X - R, Y - R, X + R, Y + R), a0 - 90, a1 - 90, fill=255, width=max(1, int(round(width * ss))))
            if caps:
                rr = width * ss / 2
                for a in (a0, a1):
                    ar = math.radians(a - 90)
                    px, py = X + (R - width * ss / 2) * math.cos(ar), Y + (R - width * ss / 2) * math.sin(ar)
                    d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=255)

        self._mask_paste((cx - r - hw, cy - r - hw, cx + r + hw, cy + r + hw), color, opacity, paint)

    # -- text
    def text(self, s: str, x: float, y: float, font_path: str, size: float, color, anchor=(0.5, 0.5),
             opacity: float = 1.0, scale: float = 1.0, rot: float = 0.0):
        """Draw one line. anchor is relative to the ink box (x: 0 left .. 1 right, y: 0 cap-top .. 1 baseline)."""
        spr, pad, asc = text_sprite(s, font_path, int(round(size)), rgba(color))
        cap = asc * 0.72  # approximate cap height above baseline
        inner_w = spr.width - 2 * pad
        ax = (pad + inner_w * anchor[0]) / spr.width
        ay = (pad + asc - cap * (1 - anchor[1])) / spr.height
        self.sprite(spr, x, y, anchor=(ax, ay), opacity=opacity, scale=scale, rot=rot)

    def to_bytes(self) -> bytes:
        return self.img.tobytes()
