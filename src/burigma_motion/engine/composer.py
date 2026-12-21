"""Composer: turns a plan into frames (background → scene → transition → overlays)."""

from __future__ import annotations

import bisect

import numpy as np

from .. import scenes as scene_lib
from ..components import transitions
from ..components.background import Background
from ..formats import Layout
from ..util import contrast, mix
from .canvas import Canvas
from .context import Ctx


class Composer:
    def __init__(self, plan: dict, brand: dict, fmt: str, scale: float = 1.0, envelope=None, env_rate: float = 100.0):
        style = plan.get("style", {})
        self.L = Layout(fmt, scale)
        self.ctx = Ctx(self.L, brand, lang=plan.get("language", "en"), fps=plan.get("fps", 30), style=style,
                       seed=int(plan.get("seed", 0)), envelope=None if envelope is None else np.asarray(envelope, np.float32),
                       env_rate=env_rate, enable_3d=plan.get("enable_3d", True), mascot=bool(plan.get("mascot", True)))
        self.bg = Background(self.ctx, style.get("motif", "grid"), seed=int(plan.get("seed", 0)))
        self.specs = plan["scenes"]
        self.starts = [float(s["start"]) for s in self.specs]
        self.tw = float(style.get("transition_dur", 0.4))
        self.duration = float(plan["duration"])
        self._scenes: dict[int, object] = {}
        self.overlays = style.get("overlays", {})

    def scene(self, i: int):
        if i not in self._scenes:
            self._scenes[i] = scene_lib.make(self.ctx, self.specs[i])
        return self._scenes[i]

    def index(self, t: float) -> int:
        return max(0, min(len(self.specs) - 1, bisect.bisect_right(self.starts, t) - 1))

    def frame(self, t: float) -> Canvas:
        L = self.L
        cv = Canvas(L.W, L.H)
        i = self.index(t)
        sc = self.scene(i)
        self.bg.draw(cv, t, sc.tone)
        sc.draw(cv, t)
        for j in (i, i + 1):
            if 1 <= j < len(self.specs):
                b = self.starts[j]
                p = (t - (b - self.tw / 2)) / self.tw
                if 0 < p < 1:
                    kind = self.specs[j].get("transition", "cut")
                    prev_t, next_t = self.scene(j - 1).tone, self.scene(j).tone
                    if kind == "flash":
                        col = mix(next_t["text"], "#FFFFFF", 0.5)
                    elif contrast(prev_t["bg0"], next_t["bg0"]) > 1.4:
                        col = next_t["bg0"]
                    else:
                        col = next_t["accent"]
                    transitions.draw(cv, kind, p, col, next_t["accent"], L.u)
        self._overlays(cv, t)
        return cv

    def _overlays(self, cv: Canvas, t: float):
        L, u = self.L, self.ctx.u
        sc = self.scene(self.index(t))
        tone = sc.tone
        if self.overlays.get("progress"):
            w = L.sw * min(1.0, t / max(0.01, self.duration))
            cv.rect(L.sx0, L.sy0 - u * 2.2, L.sx0 + L.sw, L.sy0 - u * 1.6, tone["line"], r=u * 0.3)
            cv.rect(L.sx0, L.sy0 - u * 2.2, L.sx0 + w, L.sy0 - u * 1.6, tone["accent"], r=u * 0.3)
        if self.overlays.get("captions"):
            self._captions(cv, t, sc)
        handle = self.ctx.brand.get("handle")
        if self.overlays.get("handle") and handle and sc.type not in ("outro",):
            cv.text(handle, L.sx0, L.sy0 + u * 1.5, self.ctx.fonts.paths["bold"], u * 3.4, tone["muted"], anchor=(0, 0.5))

    def _captions(self, cv: Canvas, t: float, sc):
        """Optional word-synced captions: up to 5 words around the spoken one, inside the bottom safe area."""
        words = [w for s in self.specs for w in s.get("words", [])]
        if not words:
            return
        idx = max((i for i, w in enumerate(words) if w["t"] <= t), default=-1)
        if idx < 0 or t - words[idx]["t"] > 1.5:
            return
        a = idx - idx % 5
        chunk = words[a:a + 5]
        L, u = self.L, self.ctx.u
        size = u * 4.6
        font = self.ctx.fonts.get("bold", size)
        texts = [w["text"] for w in chunk]
        widths = [font.getlength(x) for x in texts]
        gap = font.getlength(" ")
        total = sum(widths) + gap * (len(texts) - 1)
        if total > L.sw:
            size *= L.sw / total
            font = self.ctx.fonts.get("bold", size)
            widths = [font.getlength(x) for x in texts]
            gap = font.getlength(" ")
            total = sum(widths) + gap * (len(texts) - 1)
        y = L.sy1 - size * 0.9
        cv.rect(L.cx - total / 2 - u * 2, y - size * 0.95, L.cx + total / 2 + u * 2, y + size * 0.45, (10, 10, 14),
                r=u * 1.5, alpha=0.72)
        x = L.cx - total / 2
        for i, (txt, w) in enumerate(zip(texts, widths)):
            on = a + i == idx
            cv.text(txt, x, y, self.ctx.fonts.paths["bold"], size, sc.tone["accent"] if on else (245, 245, 245),
                    anchor=(0, 1))
            x += w + gap
