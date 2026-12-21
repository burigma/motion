"""Scene base class. A scene draws the foreground for its time range; the composer
draws the background and the transitions around it."""

from __future__ import annotations

from ..components.kinetic import KineticText, TimedWord, words_from, _norm
from ..components.mascot import Mascot
from ..engine import ease as E
from ..engine.canvas import Canvas
from ..util import rng, upper

REGISTRY: dict[str, type["Scene"]] = {}


def register(cls):
    REGISTRY[cls.type] = cls
    return cls


class Scene:
    type = "base"
    variants: tuple[str, ...] = ("default",)

    def __init__(self, ctx, spec: dict):
        self.ctx, self.spec = ctx, spec
        self.L = ctx.L
        self.u = ctx.u
        self.start, self.end = float(spec["start"]), float(spec["end"])
        self.tone = ctx.tone(spec.get("tone", "dark"))
        v = spec.get("variant")
        self.variant = v if v in self.variants else self.variants[0]
        self.rng = rng(ctx.seed, spec.get("id", ""), self.type)
        self.data = spec.get("data") or {}
        self.emph = {_norm(e) for e in spec.get("emphasis", [])}
        self.case = spec.get("case") or ctx.style.get("case", "sentence")
        self.entrance = spec.get("entrance") or ctx.style.get("entrance", "rise")
        self.emph_style = spec.get("emphasis_style") or ctx.style.get("emphasis", "box")
        self.mascot = Mascot(ctx)
        cam = spec.get("mascot")
        self.cameo = cam if (cam and self.mascot.enabled) else None
        self.setup()

    # -- helpers
    def setup(self):
        pass

    def case_fn(self, s: str) -> str:
        return upper(s, self.ctx.lang) if self.case == "upper" else s

    def timed_words(self, words=None, text=None) -> list[TimedWord]:
        return words_from(self.spec.get("words", []) if words is None else words,
                          self.spec.get("text", "") if text is None else text,
                          self.start, self.end, self.emph, self.case_fn)

    def kinetic(self, words, box, **kw) -> KineticText:
        kw.setdefault("entrance", self.entrance)
        kw.setdefault("emphasis", self.emph_style)
        return KineticText(self.ctx, words, box, **kw)

    def content_box(self):
        """Safe area, minus room for a mascot cameo."""
        L = self.L
        x0, y0, x1, y1 = L.safe
        if self.cameo:
            if L.portrait:
                y1 -= L.sh * 0.26
            else:
                if self.cameo.get("side", "right") == "right":
                    x1 -= L.sw * 0.24
                else:
                    x0 += L.sw * 0.24
        return x0, y0, x1, y1

    def p_in(self, t, delay=0.0, dur=0.45):
        return E.prog(t, self.start + delay, dur)

    def exit_p(self, t, dur=0.2):
        return E.prog(t, self.end - dur, dur)

    def local(self, t):
        return t - self.start

    # -- drawing
    def draw(self, cv: Canvas, t: float):
        self.draw_scene(cv, t)
        if self.cameo:
            self.draw_cameo(cv, t)

    def draw_scene(self, cv: Canvas, t: float):
        raise NotImplementedError

    def draw_cameo(self, cv, t):
        L = self.L
        side = self.cameo.get("side", "right")
        if L.portrait:
            size = L.sh * 0.24
            x = L.sx1 - size * 0.42 if side == "right" else L.sx0 + size * 0.42
            y = L.sy1 - size * 0.5
        else:
            size = L.sh * 0.5
            x = L.sx1 - L.sw * 0.12 if side == "right" else L.sx0 + L.sw * 0.12
            y = L.cy + L.sh * 0.08
        poses = [(self.start + float(a), b) for a, b in self.cameo.get("poses", [])] or \
                [(self.start, self.cameo.get("pose", "point"))]
        look = (-1.0, 0.0) if side == "right" else (1.0, 0.0)
        self.mascot.draw(cv, t, x, y, size, poses=poses, enter=self.start + 0.05, exit_t=None,
                         talking=True, look=look, flip=(side == "left"))
