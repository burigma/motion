"""Animated backgrounds: a tone gradient plus one slowly moving motif.

Motion never stops, so the last frame of a video is never frozen.
"""

from __future__ import annotations

import math

from ..engine.canvas import Canvas, gradient
from ..util import hash01

MOTIFS = ("grid", "dots", "orbs", "rays", "waves", "rings", "diagonal")


class Background:
    def __init__(self, ctx, motif: str = "grid", seed: int = 0):
        self.ctx, self.motif, self.seed = ctx, motif if motif in MOTIFS else "grid", seed

    def draw(self, cv: Canvas, t: float, tone: dict, intensity: float = 1.0):
        L = self.ctx.L
        angle = 90 + 20 * math.sin(self.seed)
        cv.image(gradient(L.W, L.H, tuple(tone["bg0"]), tuple(tone["bg1"]), angle, radial=self.motif in ("orbs", "rings")))
        getattr(self, "_" + self.motif)(cv, t, tone, intensity)

    # -- motifs
    def _grid(self, cv, t, tone, k):
        L, u = self.ctx.L, self.ctx.u
        g = u * 10
        off = (t * g * 0.12) % g
        lw = max(1, int(u * 0.12))
        col = tone["line"]
        x = -g + off
        while x < L.W + g:
            cv.draw.line((x, 0, x, L.H), fill=col, width=lw)
            x += g
        y = -g + off * 0.6
        while y < L.H + g:
            cv.draw.line((0, y, L.W, y), fill=col, width=lw)
            y += g

    def _dots(self, cv, t, tone, k):
        L, u = self.ctx.L, self.ctx.u
        g = u * 9
        cols, rows = int(L.W / g) + 2, int(L.H / g) + 2
        dy = (t * u * 1.2) % g
        for j in range(rows):
            for i in range(cols):
                ph = math.sin(t * 1.3 + i * 0.55 + j * 0.35)
                r = u * (0.28 + 0.16 * ph)
                cv.circle(i * g + g / 2, j * g - dy + g / 2, r, tone["line"], opacity=0.9)

    def _orbs(self, cv, t, tone, k):
        L = self.ctx.L
        R = max(L.W, L.H) * 0.33
        for n, col in enumerate((tone["accent"], tone["accent2"], tone["accent"])):
            ph = hash01(self.seed, n) * 6.28
            x = L.W * (0.5 + 0.32 * math.sin(t * 0.21 + ph))
            y = L.H * (0.5 + 0.3 * math.cos(t * 0.17 + ph * 1.3))
            cv.glow(x, y, R * (0.8 + 0.25 * n % 2), col, opacity=0.22 * k)

    def _rays(self, cv, t, tone, k):
        L = self.ctx.L
        cx, cy = L.W / 2, L.H * 0.45
        R = math.hypot(L.W, L.H)
        n = 14
        rot = t * 0.08
        shapes = []
        for i in range(n):
            a0 = rot + i * 2 * math.pi / n
            a1 = a0 + math.pi / n * 0.55
            shapes.append([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)), (cx + R * math.cos(a1), cy + R * math.sin(a1))])
        cv.polys(shapes, tone["line"], opacity=0.75)

    def _waves(self, cv, t, tone, k):
        L, u = self.ctx.L, self.ctx.u
        n = 7
        for j in range(n):
            y0 = L.H * (j + 0.5) / n
            amp = u * (2.2 + j % 3)
            pts = [(x, y0 + amp * math.sin(x / (u * 18) + t * (0.6 + 0.1 * j) + j)) for x in range(-20, L.W + 40, max(8, int(u * 3)))]
            cv.stroke(pts, max(1.5, u * 0.25), tone["line"], opacity=0.95, caps=False, ss=2)

    def _rings(self, cv, t, tone, k):
        L, u = self.ctx.L, self.ctx.u
        cx, cy = L.W / 2, L.H * 0.47
        Rmax = math.hypot(L.W, L.H) * 0.55
        period = 3.2
        for n in range(5):
            p = ((t / period) + n / 5) % 1
            r = Rmax * p
            w = max(2, u * 0.35)
            box = (cx - r, cy - r, cx + r, cy + r)
            if r > w:
                op = (1 - p) * 0.9
                col = tone["line"]
                cv.draw.ellipse(box, outline=tuple(int(c * op + b * (1 - op)) for c, b in zip(col, tone["bg0"])), width=int(w))

    def _diagonal(self, cv, t, tone, k):
        L, u = self.ctx.L, self.ctx.u
        g = u * 14
        off = (t * u * 3) % g
        shapes = []
        for i in range(-2, int((L.W + L.H) / g) + 3):
            x = i * g + off - L.H
            shapes.append([(x, L.H), (x + g * 0.35, L.H), (x + g * 0.35 + L.H, 0), (x + L.H, 0)])
        cv.polys(shapes, tone["line"], opacity=0.8)
