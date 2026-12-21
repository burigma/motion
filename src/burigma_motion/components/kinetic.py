"""Kinetic typography: words enter on the exact moment they are spoken.

Entrances: pop, rise, drop, slide, fade, type, scramble, stretch.
Emphasis:  color, box (highlight sweeps behind the word), underline, outline-box.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..engine import ease as E
from ..engine.canvas import Canvas
from ..engine.text import TextBlock
from ..util import hash01

ENTRANCES = ("pop", "rise", "drop", "slide", "fade", "type", "scramble", "stretch")
EMPHASIS = ("color", "box", "underline")
GLYPHS = "ABCDEFGHJKLMNPRSTUVXYZ0123456789#%&*+<>/=?"


@dataclass
class TimedWord:
    text: str
    t: float            # absolute time the word starts being spoken
    emph: bool = False


class KineticText:
    def __init__(self, ctx, words: list[TimedWord], box, *, role: str = "display", size: float | None = None,
                 max_lines: int = 4, align: str = "center", valign: str = "center", entrance: str = "rise",
                 emphasis: str = "box", dur: float = 0.32, line_gap: float = 1.1, min_size: float | None = None,
                 lead: float = 0.04):
        self.ctx, self.words = ctx, words
        self.entrance = entrance if entrance in ENTRANCES else "rise"
        self.emphasis = emphasis if emphasis in EMPHASIS else "color"
        self.dur, self.lead = dur, lead
        size = size or ctx.u * 11
        self.block = TextBlock([w.text for w in words], ctx.fonts, role, box, size, min_size=min_size or size * 0.42,
                               max_lines=max_lines, align=align, valign=valign, line_gap=line_gap)

    @property
    def ink(self):
        return self.block.ink

    def first_time(self) -> float:
        return min((w.t for w in self.words), default=0.0)

    def draw(self, cv: Canvas, t: float, tone: dict, *, exit_p: float = 0.0, color=None, accent=None,
             dim_future: bool = False, reveal_all: bool = False, shake: float = 0.0):
        b = self.block
        fp, size = b.font_path, b.size
        col = color or tone["text"]
        acc = accent or tone["accent"]
        u = self.ctx.u
        ex = E.in_cubic(exit_p)
        for pl in b.placed:
            w = self.words[pl.index]
            start = w.t - self.lead
            p = 1.0 if reveal_all else E.prog(t, start, self.dur)
            if p <= 0:
                if dim_future:
                    cv.text(pl.text, pl.x, pl.baseline, fp, size, tone["muted"], anchor=(0, 1), opacity=0.22)
                continue
            op, sc, dx, dy, rot = 1.0, 1.0, 0.0, 0.0, 0.0
            txt = pl.text
            en = self.entrance
            if en == "pop":
                sc = 0.35 + 0.65 * E.out_back(p, 2.2)
                op = E.out_cubic(min(1, p * 2.2))
            elif en == "rise":
                dy = (1 - E.out_expo(p)) * size * 0.55
                op = E.out_cubic(min(1, p * 1.8))
            elif en == "drop":
                dy = -(1 - E.out_bounce(p)) * size * 0.9
                op = min(1, p * 3)
            elif en == "slide":
                dx = -(1 - E.out_expo(p)) * size * 1.2
                op = E.out_cubic(min(1, p * 2))
            elif en == "fade":
                sc = 1.12 - 0.12 * E.out_cubic(p)
                op = E.out_cubic(p)
            elif en == "stretch":
                sc = (1.0, 0.2 + 0.8 * E.out_back(p, 2.5))
                op = min(1, p * 3)
            elif en == "type":
                n = max(1, int(round(len(txt) * min(1, p * 1.25))))
                txt = txt[:n]
            elif en == "scramble":
                settled = int(len(txt) * min(1, p * 1.15))
                step = int(t * 30)
                txt = "".join(c if i < settled or not c.isalnum() else
                              GLYPHS[int(hash01(pl.index, i, step) * len(GLYPHS))] for i, c in enumerate(txt))
            if ex > 0:
                op *= 1 - ex
                dy -= ex * size * 0.4
            if shake and p < 1:
                dx += math.sin(t * 80 + pl.index) * shake * u * (1 - p)
            wc = col
            cx = pl.x + pl.w / 2 + dx
            if w.emph:
                wc = self._emphasis(cv, pl, t, start, tone, acc, size, op, dx, dy) or col
            if isinstance(sc, tuple):
                cv.text(txt, cx, pl.baseline + dy, fp, size, wc, anchor=(0.5, 1), opacity=op, scale=sc)
            elif en in ("type", "scramble"):
                cv.text(txt, pl.x + dx, pl.baseline + dy, fp, size, wc, anchor=(0, 1), opacity=op)
            else:
                cap = b.cap
                cv.text(txt, cx, pl.baseline + dy - cap / 2, fp, size, wc, anchor=(0.5, 0.5), opacity=op, scale=sc, rot=rot)

    def _emphasis(self, cv, pl, t, start, tone, acc, size, op, dx, dy):
        q = E.out_expo(E.prog(t, start + self.dur * 0.6, 0.35))
        cap = self.block.cap
        if self.emphasis == "color":
            return acc
        if self.emphasis == "underline":
            y = pl.baseline + dy + size * 0.12
            cv.rect(pl.x + dx, y, pl.x + dx + pl.w * q, y + max(3, size * 0.08), acc, r=size * 0.04, opacity=op)
            return None
        # box: highlight sweeps left->right behind the word; text switches to the contrasting color
        padx, pady = size * 0.14, size * 0.16
        x0, y0 = pl.x + dx - padx, pl.baseline + dy - cap - pady
        x1, y1 = pl.x + dx + pl.w + padx, pl.baseline + dy + pady * 0.9
        if q > 0:
            cv.rect(x0, y0, x0 + (x1 - x0) * q, y1, acc, r=size * 0.12, opacity=op)
        return tone["on_accent"] if q > 0.5 else None


def words_from(spec_words: list[dict], text_fallback: str, start: float, end: float, emph: set[str],
               case_fn=None) -> list[TimedWord]:
    """Build timed words from plan words, or spread the fallback text evenly over the scene."""
    out: list[TimedWord] = []
    if spec_words:
        for w in spec_words:
            txt = case_fn(w["text"]) if case_fn else w["text"]
            out.append(TimedWord(txt, float(w["t"]), _norm(w["text"]) in emph or bool(w.get("emph"))))
        return out
    toks = text_fallback.split()
    span = max(0.3, (end - start) * 0.7)
    for i, tok in enumerate(toks):
        txt = case_fn(tok) if case_fn else tok
        out.append(TimedWord(txt, start + 0.1 + span * i / max(1, len(toks)), _norm(tok) in emph))
    return out


def _norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum() or c in "%")
