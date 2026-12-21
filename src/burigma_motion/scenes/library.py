"""Scene library. Each scene type has several visual variants; the planner picks
different combinations for every video so no two videos share the same sequence."""

from __future__ import annotations

import math
import re

from ..components import shapes as S
from ..components import three_d
from ..components.kinetic import TimedWord, _norm
from ..engine import ease as E
from ..engine.canvas import Canvas
from ..engine.text import TextBlock, fit_line
from ..util import mix
from .base import Scene, register

NUM_RE = re.compile(r"(?<![\w])([-+]?\d+(?:[.,]\d+)?)(\s?%|x|×|k|K|M|B)?")


def parse_number(tok: str):
    m = NUM_RE.search(tok)
    if not m:
        return None
    raw, suf = m.group(1), (m.group(2) or "").strip()
    val = float(raw.replace(",", "."))
    decimals = len(raw.split(".")[-1].split(",")[-1]) if ("." in raw or "," in raw) else 0
    return val, suf, decimals, raw


def fmt_number(v: float, decimals: int, suf: str, sep: str = ".") -> str:
    s = f"{v:.{decimals}f}"
    if sep == "," and decimals:
        s = s.replace(".", ",")
    return s + suf


# ======================================================================= hook
@register
class Hook(Scene):
    """First 1–3 seconds: strong motion and big words from frame one."""
    type = "hook"
    variants = ("slam", "zoom", "reveal")

    def setup(self):
        L = self.L
        words = self.timed_words()
        if words:  # the hook must read from frame one
            words[0].t = min(words[0].t, self.start + 0.02)
        x0, y0, x1, y1 = self.content_box()
        size = self.u * (19 if L.portrait else 17)
        if self.variant == "zoom":
            key = max(range(len(words)), key=lambda i: (words[i].emph, len(words[i].text))) if words else 0
            self.key = words[key] if words else TimedWord("", self.start)
            rest = [w for i, w in enumerate(words) if i != key]
            kh = (y1 - y0) * 0.36
            ksize = fit_line(self.key.text, self.ctx.fonts, "display", (x1 - x0) * 0.96, size * 1.5)
            self.ksize = ksize
            self.kpos = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.36)
            self.kt = self.kinetic(rest, (x0, y0 + kh + (y1 - y0) * 0.16, x1, y1), size=size * 0.55, entrance="rise",
                                   max_lines=4, valign="top")
        else:
            self.kt = self.kinetic(words, (x0, y0, x1, y1), size=size, max_lines=5,
                                   entrance="pop" if self.variant == "slam" else "slide", line_gap=1.05)

    def draw_scene(self, cv: Canvas, t: float):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        if self.variant == "slam":
            x0, y0, x1, y1 = self.kt.ink
            S.burst(cv, (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) * 0.75, E.prog(t, self.start, 0.7),
                    tone["accent2"], n=12, width=u * 0.9)
            self.kt.draw(cv, t, tone, exit_p=ex, shake=2.0)
        elif self.variant == "zoom":
            cx, cy = self.kpos
            p = E.prog(t, self.key.t - 0.04, 0.55)
            k = 2.6 - 1.6 * E.out_expo(p)
            for i in range(3):
                q = E.prog(t, self.start + i * 0.25, 1.4)
                if 0 < q < 1:
                    cv.arc(cx, cy, self.ksize * (0.6 + 1.6 * E.out_cubic(q)), u * 0.5 * (1 - q), 0, 359.9,
                           tone["accent"], opacity=1 - q, caps=False)
            if p > 0:
                cv.text(self.key.text, cx, cy, self.kt.block.fonts.paths["display"], self.ksize, tone["accent"],
                        opacity=E.out_cubic(min(1, p * 2.5)) * (1 - ex), scale=k)
            self.kt.draw(cv, t, tone, exit_p=ex)
        else:  # reveal: an accent bar sweeps through, words slide out of it
            x0, y0, x1, y1 = self.kt.ink
            p = E.prog(t, self.start, 0.5)
            bx = x0 - u * 3 + (x1 - x0 + u * 6) * E.in_out_cubic(p)
            if p < 1:
                cv.rect(bx - u * 1.2, y0 - u * 2, bx + u * 1.2, y1 + u * 2, tone["accent"], r=u)
            cv.rect(x0 - u * 3, y1 + u * 2.5, x0 - u * 3 + (x1 - x0 + u * 6) * E.out_expo(E.prog(t, self.start + 0.35, 0.6)),
                    y1 + u * 3.4, tone["accent2"], r=u * 0.4, opacity=1 - ex)
            self.kt.draw(cv, t, tone, exit_p=ex)


# ================================================================== statement
@register
class Statement(Scene):
    type = "statement"
    variants = ("cascade", "karaoke", "card", "terminal")

    def setup(self):
        L, u = self.L, self.u
        x0, y0, x1, y1 = self.content_box()
        words = self.timed_words()
        n = len(words)
        size = u * (14 if n <= 5 else 12 if n <= 9 else 10 if n <= 14 else 8.5)
        if self.variant in ("card", "terminal"):
            pad = u * 6
            term = self.variant == "terminal"
            head = u * 10 if term else u * 4
            inner = (x0 + pad, y0 + pad + head, x1 - pad, y1 - pad)
            if term:
                self.kt = self.kinetic(words, inner, size=size * 0.7, role="mono", entrance="type", emphasis="color",
                                       align="left", max_lines=9)
            else:
                self.kt = self.kinetic(words, inner, size=size, role="bold", entrance="pop", max_lines=6)
            ix0, iy0, ix1, iy1 = self.kt.ink
            self.card_box = (x0, iy0 - pad - head, x1, iy1 + pad)
            self.icon = self.data.get("icon") or self.rng.choice(["bolt", "spark", "play", "star"])
        elif self.variant == "karaoke":
            self.kt = self.kinetic(words, (x0, y0, x1, y1), size=size, entrance="fade", emphasis="underline", max_lines=6)
        else:
            self.kt = self.kinetic(words, (x0, y0, x1, y1), size=size, max_lines=6)

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        if self.variant in ("card", "terminal"):
            x0, y0, x1, y1 = self.card_box
            p = E.spring(self.p_in(t, 0, 0.7), 6, 1.6)
            h = (y1 - y0)
            yy = y0 + (1 - p) * h * 0.25
            op = E.out_cubic(self.p_in(t, 0, 0.25)) * (1 - E.in_cubic(ex))
            fill = tone["surface"] if self.variant == "card" else mix(tone["bg0"], "#000000", 0.55)
            S.card(cv, x0, yy, x1, yy + h, fill, r=u * 4, opacity=op, u=u)
            if self.variant == "card":
                S.badge(cv, self.icon, x0 + u * 9, yy, u * 6, tone["accent"], tone["on_accent"], self.p_in(t, 0.2, 0.6), op)
            else:
                for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
                    cv.circle(x0 + u * (6 + i * 4.2), yy + u * 5.5, u * 1.3, c, opacity=op)
                shown = [pl for pl in self.kt.block.placed if t >= self.kt.words[pl.index].t - self.kt.lead]
                if shown and (int(t * 2.4) % 2 == 0) and op > 0.5:
                    pl = shown[-1]
                    n = len(pl.text) * min(1, E.prog(t, self.kt.words[pl.index].t - self.kt.lead, self.kt.dur) * 1.25)
                    font = self.kt.block.font
                    cx = pl.x + font.getlength(pl.text[:max(1, int(round(n)))]) + u * 0.6
                    sz = self.kt.block.size
                    cv.rect(cx, pl.baseline - sz * 0.78, cx + u * 1.4, pl.baseline + sz * 0.1, tone["accent2"], opacity=op)
            self.kt.draw(cv, t, {**tone, "text": tone["text"] if self.variant == "card" else (240, 240, 240)},
                         exit_p=ex, dim_future=False)
        else:
            self.kt.draw(cv, t, tone, exit_p=ex, dim_future=self.variant == "karaoke")


# ======================================================================= stat
@register
class Stat(Scene):
    """A number that matters. Only numbers actually spoken are shown; nothing is invented."""
    type = "stat"
    variants = ("counter", "ring", "tally", "bars")

    def setup(self):
        L, u = self.L, self.u
        words = self.timed_words()
        nums = [(i, parse_number(w.text)) for i, w in enumerate(words)]
        nums = [(i, n) for i, n in nums if n]
        self.nums = nums
        if self.variant == "ring" and not any(n[1] == "%" for _, n in nums):
            self.variant = "counter"
        if self.variant == "bars" and not self.data.get("chart"):
            self.variant = "tally"   # bars only when the agent marks the numbers as comparable
        if len(nums) >= 2 and self.variant in ("counter", "ring"):
            self.variant = "tally"   # several numbers: show every one, not just the largest
        if self.variant == "tally" and len(nums) < 2:
            self.variant = "counter"
        x0, y0, x1, y1 = self.content_box()
        if nums:
            i, (val, suf, dec, raw) = max(nums, key=lambda x: abs(x[1][0]))
            self.key_i, self.val, self.suf, self.dec = i, val, suf, dec
            self.key_t = words[i].t
        else:
            self.key_i, self.val, self.suf, self.dec, self.key_t = -1, 0, "", 0, self.start
        self.sep = "," if self.ctx.lang == "tr" else "."
        label = [w for j, w in enumerate(words) if j != self.key_i]
        if L.portrait:
            self.num_c = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.34)
            lbox = (x0, y0 + (y1 - y0) * 0.62, x1, y1)
        else:
            self.num_c = (x0 + (x1 - x0) * 0.27, (y0 + y1) / 2)
            lbox = (x0 + (x1 - x0) * 0.52, y0, x1, y1)
        self.num_r = min(x1 - x0, y1 - y0) * (0.27 if L.portrait else 0.36)
        self.kt = self.kinetic(label, lbox, size=u * 10, role="bold", max_lines=5)
        if self.variant == "tally":
            self._setup_tally(words, (x0, y0, x1, y1))
        final = fmt_number(self.val, self.dec, self.suf, self.sep)
        self.num_size = fit_line(final, self.ctx.fonts, "display", self.num_r * (1.45 if self.variant == "ring" else 2.1),
                                 u * 30)

    def _setup_tally(self, words, box):
        x0, y0, x1, y1 = box
        u = self.u
        idx = [i for i, _ in self.nums][:4]
        groups = []
        for k, i in enumerate(idx):
            end = idx[k + 1] if k + 1 < len(idx) else len(words)
            lab = [w for w in words[i + 1:end] if _norm(w.text) not in ("and", "or", "ve", "veya")]
            groups.append((i, lab))
        n = len(groups)
        self.rows = []
        if self.L.portrait:
            gap = u * 4
            rh = min(u * 26, ((y1 - y0) - gap * (n - 1)) / n)
            y = y0 + ((y1 - y0) - (n * rh + (n - 1) * gap)) / 2
            for i, lab in groups:
                nb = (x0, y, x0 + (x1 - x0) * 0.36, y + rh)
                lb = (x0 + (x1 - x0) * 0.4, y, x1, y + rh)
                self.rows.append((i, nb, self.kinetic(lab, lb, size=u * 9, role="bold", align="left", max_lines=2)))
                y += rh + gap
        else:
            gap = u * 4
            cw = ((x1 - x0) - gap * (n - 1)) / n
            for k, (i, lab) in enumerate(groups):
                cx0 = x0 + k * (cw + gap)
                nb = (cx0, y0 + (y1 - y0) * 0.12, cx0 + cw, y0 + (y1 - y0) * 0.55)
                lb = (cx0, y0 + (y1 - y0) * 0.6, cx0 + cw, y1)
                self.rows.append((i, nb, self.kinetic(lab, lb, size=u * 8, role="bold", max_lines=3, valign="top")))

    def _draw_tally(self, cv, t, tone, ex):
        u = self.u
        op = 1 - E.in_cubic(ex)
        fp = self.ctx.fonts.paths["display"]
        words = self.timed_words()
        for k, (i, nb, kt) in enumerate(self.rows):
            val, suf, dec, raw = self.nums[[j for j, _ in self.nums].index(i)][1]
            ts = words[i].t
            p = E.out_cubic(E.prog(t, ts - 0.08, 0.6))
            if p <= 0:
                continue
            x0, y0, x1, y1 = nb
            col = tone["accent"] if k % 2 == 0 else tone["accent2"]
            q = E.out_back(E.prog(t, ts - 0.08, 0.45), 2)
            cv.rect(x0, y0, x0 + (x1 - x0) * min(1, q), y1, tone["surface"], r=u * 3, opacity=op)
            txt = fmt_number(val * p, dec, suf, self.sep)
            size = fit_line(fmt_number(val, dec, suf, self.sep), self.ctx.fonts, "display", (x1 - x0) * 0.8, (y1 - y0) * 0.62)
            cv.text(txt, (x0 + x1) / 2, (y0 + y1) / 2, fp, size, col, opacity=op * min(1, p * 3))
            kt.draw(cv, t, tone, exit_p=ex)

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        if self.variant == "tally":
            self._draw_tally(cv, t, tone, ex)
            return
        cx, cy = self.num_c
        p = E.out_cubic(E.prog(t, self.key_t - 0.1, 0.9))
        op = 1 - E.in_cubic(ex)
        fp = self.ctx.fonts.paths["display"]
        if self.variant == "bars" and len(self.nums) >= 2:
            vals = [n[0] for _, n in self.nums][:5]
            mx = max(abs(v) for v in vals) or 1
            n = len(vals)
            bw = self.num_r * 2 / (n * 1.4)
            base = cy + self.num_r
            for k, v in enumerate(vals):
                wt = self.spec["words"][self.nums[k][0]]["t"] if self.spec.get("words") else self.start
                q = E.out_back(E.prog(t, wt - 0.1, 0.6), 1.4)
                h = self.num_r * 1.8 * abs(v) / mx * q
                bx = cx - self.num_r + k * bw * 1.4 + bw * 0.2
                col = tone["accent"] if k == n - 1 else tone["accent2"]
                cv.rect(bx, base - h, bx + bw, base, col, r=bw * 0.18, opacity=op)
                if q > 0.2:
                    lab = fmt_number(v * min(1, q), self.nums[k][1][2], self.nums[k][1][1], self.sep)
                    s = fit_line(lab, self.ctx.fonts, "bold", bw * 1.35, u * 6)
                    cv.text(lab, bx + bw / 2, base - h - u * 3, self.ctx.fonts.paths["bold"], s, tone["text"],
                            anchor=(0.5, 1), opacity=op)
            cv.rect(cx - self.num_r - u, base, cx + self.num_r + u, base + u * 0.6, tone["muted"], opacity=op)
        else:
            if self.variant == "ring":
                S.ring(cv, cx, cy, self.num_r, u * 3.2, (self.val / 100) * p, tone["accent"], tone["line"], opacity=op)
            else:
                S.burst(cv, cx, cy, self.num_r * 1.1, E.prog(t, self.key_t + 0.75, 0.6), tone["accent2"], n=14, width=u)
                w = self.num_r * 1.6 * E.out_expo(E.prog(t, self.key_t + 0.3, 0.6))
                cv.rect(cx - w / 2, cy + self.num_size * 0.55, cx + w / 2, cy + self.num_size * 0.55 + u * 1.2,
                        tone["accent"], r=u * 0.6, opacity=op)
            if t >= self.key_t - 0.1:
                cur = fmt_number(self.val * p, self.dec, self.suf, self.sep)
                pop = 1 + 0.08 * math.sin(E.prog(t, self.key_t + 0.8, 0.25) * math.pi)
                cv.text(cur, cx, cy, fp, self.num_size, tone["text"] if self.variant == "ring" else tone["accent"],
                        opacity=op * E.out_cubic(min(1, p * 4)), scale=pop)
        self.kt.draw(cv, t, tone, exit_p=ex)


# ======================================================================= list
@register
class Listing(Scene):
    type = "list"
    variants = ("cards", "checklist", "chips")

    def setup(self):
        L, u = self.L, self.u
        words = self.timed_words()
        items = self.data.get("items")  # list of [start_index, end_index) into words
        title_n = int(self.data.get("title_words", 0))
        if not items:
            items = [[title_n, len(words)]]
        self.title = self.kinetic(words[:title_n], (0, 0, 1, 1), size=u * 8) if title_n else None
        self.items = [(words[a:b], words[a].t if a < len(words) else self.start) for a, b in items if b > a]
        x0, y0, x1, y1 = self.content_box()
        top = y0
        if self.title:
            self.title = self.kinetic(words[:title_n], (x0, y0, x1, y0 + (y1 - y0) * 0.2), size=u * 9, max_lines=2)
            top = y0 + (y1 - y0) * 0.24
        n = max(1, len(self.items))
        self.rows = []
        if self.variant == "chips":
            self.kts = []
            # one chip per item, centered rows of chips
            avail = x1 - x0
            size = u * 8.5
            font = self.ctx.fonts.get("bold", size)
            lines, cur, cw = [], [], 0
            for k, (ws, _) in enumerate(self.items):
                txt = " ".join(w.text for w in ws)
                w = min(avail, font.getlength(txt) + u * 8)
                if cur and cw + w + u * 2 > avail:
                    lines.append((cur, cw)); cur, cw = [], 0
                cur.append((k, txt, w)); cw += w + (u * 2 if cur[:-1] else 0)
            if cur:
                lines.append((cur, cw))
            ch = size * 1.9
            total = len(lines) * ch + (len(lines) - 1) * u * 2.5
            y = top + ((y1 - top) - total) / 2
            for ln, lw in lines:
                x = x0 + (avail - lw) / 2
                for k, txt, w in ln:
                    s = fit_line(txt, self.ctx.fonts, "bold", w - u * 6, size)
                    self.rows.append((k, (x, y, x + w, y + ch), txt, s))
                    x += w + u * 2
                y += ch + u * 2.5
        else:
            gap = u * 3
            rh = min(u * 20, ((y1 - top) - gap * (n - 1)) / n)
            total = n * rh + (n - 1) * gap
            y = top + ((y1 - top) - total) / 2
            for k, (ws, _) in enumerate(self.items):
                box = (x0, y, x1, y + rh)
                ib = (x0 + rh * 1.05, y, x1 - u * 3, y + rh)
                kt = self.kinetic(ws, ib, size=min(rh * 0.45, u * 9.5), role="bold", align="left", max_lines=2,
                                  entrance="slide")
                self.rows.append((k, box, kt, None))
                y += rh + gap

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        op = 1 - E.in_cubic(ex)
        if self.title:
            self.title.draw(cv, t, tone, exit_p=ex)
        for k, box, obj, size in self.rows:
            ts = self.items[k][1]
            p = E.prog(t, ts - 0.12, 0.5)
            if p <= 0:
                continue
            x0, y0, x1, y1 = box
            h = y1 - y0
            if self.variant == "chips":
                q = E.out_back(p, 2.0)
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                col = tone["accent"] if k % 2 == 0 else tone["accent2"]
                ink = tone["on_accent"] if k % 2 == 0 else mix(tone["bg0"], "#000000", 0.3)
                w2, h2 = (x1 - x0) / 2 * q, h / 2 * q
                cv.rect(cx - w2, cy - h2, cx + w2, cy + h2, col, r=h2, opacity=op)
                if q > 0.6:
                    cv.text(obj, cx, cy, self.ctx.fonts.paths["bold"], size, ink, opacity=op * E.prog(q, 0.6, 0.4))
                continue
            dx = (1 - E.out_expo(p)) * -u * 12
            if self.variant == "cards":
                S.card(cv, x0 + dx, y0, x1 + dx, y1, tone["surface"], r=u * 3, opacity=op * E.out_cubic(p), u=u)
                cv.rect(x0 + dx, y0, x0 + dx + u * 1.4, y1, tone["accent"], r=u * 0.7, opacity=op * E.out_cubic(p))
                cv.text(str(k + 1), x0 + dx + h * 0.55, (y0 + y1) / 2, self.ctx.fonts.paths["display"], h * 0.42,
                        tone["accent"], opacity=op * E.out_cubic(p))
            else:
                S.badge(cv, "check", x0 + h * 0.45 + dx, (y0 + y1) / 2, h * 0.3, tone["accent2"],
                        mix(tone["bg0"], "#000000", 0.4), p, op)
            obj.draw(cv, t, tone, exit_p=ex)


# ==================================================================== compare
@register
class Compare(Scene):
    type = "compare"
    variants = ("split", "versus")

    def setup(self):
        L, u = self.L, self.u
        words = self.timed_words()
        cut = int(self.data.get("split", len(words) // 2))
        drop = set(self.data.get("drop", []))  # indices of connective words ("vs", "instead of")
        left = [w for i, w in enumerate(words[:cut]) if i not in drop]
        right = [w for i, w in enumerate(words[cut:], cut) if i not in drop]
        self.better = self.data.get("better")
        self.t_left = left[0].t if left else self.start
        self.t_right = right[0].t if right else self.start + (self.end - self.start) / 2
        x0, y0, x1, y1 = self.content_box()
        if L.portrait:
            mid = (y0 + y1) / 2
            self.panels = [(x0, y0, x1, mid - u * 2.5), (x0, mid + u * 2.5, x1, y1)]
        else:
            mid = (x0 + x1) / 2
            self.panels = [(x0, y0, mid - u * 2.5, y1), (mid + u * 2.5, y0, x1, y1)]
        self.kts = []
        for (px0, py0, px1, py1), ws in zip(self.panels, (left, right)):
            pad = u * 5
            self.kts.append(self.kinetic(ws, (px0 + pad, py0 + pad + u * 6, px1 - pad, py1 - pad), size=u * 11,
                                         role="bold", max_lines=4, entrance="rise"))

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        op = 1 - E.in_cubic(ex)
        for k, ((x0, y0, x1, y1), kt) in enumerate(zip(self.panels, self.kts)):
            ts = self.t_left if k == 0 else self.t_right
            p = E.out_expo(E.prog(t, ts - 0.2, 0.55))
            if p <= 0:
                continue
            good = self.better == ("left" if k == 0 else "right")
            bad = self.better is not None and not good
            fill = tone["surface"] if not good else mix(tone["surface"], tone["accent"], 0.18)
            if self.variant == "split":
                if self.L.portrait:
                    S.card(cv, x0, y0, x0 + (x1 - x0) * p, y1, fill, r=u * 3.5, opacity=op, u=u)
                else:
                    S.card(cv, x0, y1 - (y1 - y0) * p, x1, y1, fill, r=u * 3.5, opacity=op, u=u)
            else:
                k2 = E.spring(E.prog(t, ts - 0.2, 0.7), 6, 1.5)
                cy = (y0 + y1) / 2
                hh = (y1 - y0) / 2 * k2
                S.card(cv, x0, cy - hh, x1, cy + hh, fill, r=u * 3.5, opacity=op * min(1, k2), u=u)
            ic = "check" if good else "cross" if bad else ("arrow" if k == 1 else "play")
            col = tone["accent2"] if good else tone["muted"] if bad else tone["accent"]
            S.badge(cv, ic, x0 + u * 8, y0 + u * 8, u * 4.5, col, mix(tone["bg0"], "#000000", 0.3),
                    E.prog(t, ts, 0.6), op)
            kt.draw(cv, t, {**tone, "text": tone["muted"] if bad else tone["text"]}, exit_p=ex)
        if self.variant == "versus":
            p = E.prog(t, self.t_right - 0.3, 0.5)
            if self.L.portrait:
                cx, cy = (self.panels[0][0] + self.panels[0][2]) / 2, (self.panels[0][3] + self.panels[1][1]) / 2
            else:
                cx, cy = (self.panels[0][2] + self.panels[1][0]) / 2, (self.panels[0][1] + self.panels[0][3]) / 2
            k = E.out_back(p, 3)
            if k > 0:
                cv.circle(cx, cy, u * 7 * k, tone["accent"], opacity=op)
                cv.text("VS", cx, cy, self.ctx.fonts.paths["display"], u * 6 * k, tone["on_accent"], opacity=op,
                        rot=-8 * (1 - p))


# =================================================================== question
@register
class Question(Scene):
    type = "question"
    variants = ("mark", "bubble")

    def setup(self):
        L, u = self.L, self.u
        if self.variant == "bubble" and not self.mascot.enabled:
            self.variant = "mark"
        self.cameo = None
        x0, y0, x1, y1 = L.safe
        words = self.timed_words()
        if self.variant == "mark":
            if L.portrait:
                self.mark_c = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.26)
                box = (x0, y0 + (y1 - y0) * 0.5, x1, y1)
            else:
                self.mark_c = (x0 + (x1 - x0) * 0.22, (y0 + y1) / 2)
                box = (x0 + (x1 - x0) * 0.42, y0, x1, y1)
            self.mark_s = min(x1 - x0, y1 - y0) * 0.42
            self.kt = self.kinetic(words, box, size=u * 12, max_lines=5)
        else:
            if L.portrait:
                self.bub = (x0, y0 + (y1 - y0) * 0.04, x1, y0 + (y1 - y0) * 0.56)
                self.mpos = ((x0 + x1) / 2 + L.sw * 0.12, y0 + (y1 - y0) * 0.8, (y1 - y0) * 0.36)
            else:
                self.bub = (x0 + (x1 - x0) * 0.36, y0 + (y1 - y0) * 0.08, x1, y1 - (y1 - y0) * 0.12)
                self.mpos = (x0 + (x1 - x0) * 0.16, (y0 + y1) / 2 + u * 4, (y1 - y0) * 0.72)
            bx0, by0, bx1, by1 = self.bub
            pad = u * 5
            self.kt = self.kinetic(words, (bx0 + pad, by0 + pad, bx1 - pad, by1 - pad), size=u * 11, role="bold",
                                   max_lines=5, entrance="pop")

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        op = 1 - E.in_cubic(ex)
        if self.variant == "mark":
            cx, cy = self.mark_c
            p = self.p_in(t, 0, 0.8)
            k = E.spring(p, 5, 1.4)
            rot = 12 * math.sin(self.local(t) * 2.2) * (1 - 0.5 * p)
            cv.glow(cx, cy, self.mark_s * 0.7, tone["accent"], opacity=0.35 * op)
            cv.text("?", cx, cy, self.ctx.fonts.paths["display"], self.mark_s * 1.5, tone["accent"], opacity=op * min(1, p * 3),
                    scale=max(0.01, k), rot=rot)
            for i in range(3):  # orbiting dots
                a = self.local(t) * 1.6 + i * 2.09
                cv.circle(cx + math.cos(a) * self.mark_s * 0.8, cy + math.sin(a) * self.mark_s * 0.5, u * 1.4, tone["accent2"],
                          opacity=op * min(1, p * 2))
        else:
            x0, y0, x1, y1 = self.bub
            p = E.spring(self.p_in(t, 0.1, 0.6), 6, 1.6)
            if p > 0.01:
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                w, h = (x1 - x0) / 2 * p, (y1 - y0) / 2 * p
                mx, my, ms = self.mpos
                tail = [(cx - w * 0.15, cy + h - 2), (cx + w * 0.15, cy + h - 2), (mx - ms * 0.05, my - ms * 0.42)] \
                    if self.L.portrait else [(cx - w + 2, cy - h * 0.2), (cx - w + 2, cy + h * 0.2), (mx + ms * 0.3, my - ms * 0.1)]
                cv.shadow(cx - w, cy - h, cx + w, cy + h, r=u * 5, blur=int(u * 2), opacity=0.25 * op, dy=u)
                cv.poly(tail, tone["surface"], opacity=op * min(1, p))
                cv.rect(cx - w, cy - h, cx + w, cy + h, tone["surface"], r=u * 5 * min(1, p), opacity=op * min(1, p))
            mx, my, ms = self.mpos
            self.mascot.draw(cv, t, mx, my, ms, poses=[(self.start, "think")], enter=self.start, talking=True,
                             look=(0.6, -0.6))
        self.kt.draw(cv, t, tone, exit_p=ex)


# ===================================================================== mascot
@register
class MascotTalk(Scene):
    """The mascot explains one line; poses follow the content."""
    type = "mascot"
    variants = ("side", "bubble")

    def setup(self):
        L, u = self.L, self.u
        self.cameo = None
        x0, y0, x1, y1 = L.safe
        words = self.timed_words()
        self.poses = [(self.start + float(a), b) for a, b in self.data.get("poses", [])] or \
                     [(self.start, self.data.get("pose", "wave")), (self.start + min(1.2, (self.end - self.start) * 0.4), "present")]
        if L.portrait:
            self.mpos = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.27, (y1 - y0) * 0.44)
            box = (x0, y0 + (y1 - y0) * 0.56, x1, y1)
        else:
            self.mpos = (x0 + (x1 - x0) * 0.2, (y0 + y1) / 2, (y1 - y0) * 0.85)
            box = (x0 + (x1 - x0) * 0.42, y0, x1, y1)
        self.box = box
        self.kt = self.kinetic(words, box if self.variant == "side" else
                               (box[0] + u * 5, box[1] + u * 5, box[2] - u * 5, box[3] - u * 5),
                               size=u * 11, role="bold" if self.variant == "bubble" else "display", max_lines=5)

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        mx, my, ms = self.mpos
        cv.glow(mx, my, ms * 0.55, tone["accent2"], opacity=0.25)
        self.mascot.draw(cv, t, mx, my, ms, poses=self.poses, enter=self.start, talking=True,
                         look=(0, 0.8) if self.L.portrait else (1, 0))
        if self.variant == "bubble":
            x0, y0, x1, y1 = self.kt.ink
            x0, y0, x1, y1 = x0 - u * 4, y0 - u * 4, x1 + u * 4, y1 + u * 4
            p = E.out_back(self.p_in(t, 0.15, 0.4), 1.6)
            if p > 0:
                cv.rect(x0, y0, x1, y1, tone["surface"], r=u * 4, opacity=(1 - E.in_cubic(ex)) * min(1, p))
        self.kt.draw(cv, t, tone, exit_p=ex)


# =================================================================== object3d
@register
class Object3D(Scene):
    """Optional 3D hero object with a kinetic caption."""
    type = "object3d"
    variants = three_d.SHAPES

    def setup(self):
        L, u = self.L, self.u
        x0, y0, x1, y1 = self.content_box()
        words = self.timed_words()
        if L.portrait:
            self.oc = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.3)
            self.os = min(x1 - x0, (y1 - y0) * 0.5) * 0.78
            box = (x0, y0 + (y1 - y0) * 0.62, x1, y1)
        else:
            self.oc = (x0 + (x1 - x0) * 0.25, (y0 + y1) / 2)
            self.os = (y1 - y0) * 0.72
            box = (x0 + (x1 - x0) * 0.5, y0, x1, y1)
        self.kt = self.kinetic(words, box, size=u * 12, max_lines=5)
        self.spin = 0.6 + self.rng.random() * 0.5

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        ex = self.exit_p(t)
        lt = self.local(t)
        cx, cy = self.oc
        k = E.spring(self.p_in(t, 0, 0.9), 5, 1.3) * (1 - E.in_back(ex))
        cy += math.sin(t * 1.7) * u * 1.2
        cv.ellipse(cx, cy + self.os * 0.62, self.os * 0.34 * k, self.os * 0.06 * k, mix(tone["bg0"], "#000000", 0.4),
                   opacity=0.5)
        cv.glow(cx, cy, self.os * 0.6, tone["accent"], opacity=0.3)
        three_d.draw_mesh(cv, self.variant, cx, cy, self.os, rx=0.5 + lt * 0.35 * self.spin, ry=lt * self.spin,
                          rz=0.15, scale=k, edges=mix(tone["accent"], "#FFFFFF", 0.5) if self.variant != "torus" else None,
                          **three_d.palette_for(tone))
        for i in range(4):  # satellites pass in front of / behind the object
            a = lt * 1.3 + i * math.pi / 2
            z = math.sin(a)
            r = u * (1.2 + 0.6 * (z + 1))
            cv.circle(cx + math.cos(a) * self.os * 0.72, cy + z * self.os * 0.18 - self.os * 0.05, r * k,
                      tone["accent2"], opacity=0.9)
        self.kt.draw(cv, t, tone, exit_p=ex)


# ====================================================================== outro
@register
class Outro(Scene):
    """Brand close / call to action. Keeps moving to the last frame."""
    type = "outro"
    variants = ("stamp", "orbit")

    def setup(self):
        L, u = self.L, self.u
        self.cameo = None
        x0, y0, x1, y1 = L.safe
        words = self.timed_words()
        b = self.ctx.brand
        self.name = self.case_fn(b.get("name", ""))
        self.handle = b.get("handle", "")
        self.logo = b.get("logo")
        has_m = self.mascot.enabled
        if L.portrait:
            self.mpos = ((x0 + x1) / 2, y0 + (y1 - y0) * 0.22, (y1 - y0) * 0.32) if has_m else None
            self.name_c = ((x0 + x1) / 2, y0 + (y1 - y0) * (0.48 if has_m else 0.3))
            box = (x0, y0 + (y1 - y0) * (0.56 if has_m else 0.42), x1, y1 - (y1 - y0) * 0.1)
        else:
            self.mpos = (x0 + (x1 - x0) * 0.18, (y0 + y1) / 2, (y1 - y0) * 0.7) if has_m else None
            cx0 = x0 + (x1 - x0) * (0.38 if has_m else 0.1)
            self.name_c = ((cx0 + x1) / 2, y0 + (y1 - y0) * 0.25)
            box = (cx0, y0 + (y1 - y0) * 0.38, x1, y1 - (y1 - y0) * 0.12)
        self.box = box
        self.kt = self.kinetic(words, box, size=u * 10, role="bold", max_lines=4, entrance="rise")
        self.name_size = fit_line(self.name, self.ctx.fonts, "display", (box[2] - box[0]) * 0.92, u * 14)

    def draw_scene(self, cv, t):
        tone, u = self.tone, self.u
        lt = self.local(t)
        cx, cy = self.name_c
        p = self.p_in(t, 0.0, 0.6)
        if self.variant == "orbit":
            for i in range(6):
                a = lt * 0.9 + i * math.pi / 3
                R = self.name_size * 2.2
                cv.circle(cx + math.cos(a) * R, cy + math.sin(a) * R * 0.35, u * (0.9 + 0.4 * math.sin(a)),
                          tone["accent2"], opacity=0.8 * E.out_cubic(p))
        else:
            for i in range(3):
                q = ((lt * 0.6) + i / 3) % 1
                cv.arc(cx, cy, self.name_size * (0.9 + q * 2.4), u * 0.5, 0, 359.9, tone["accent"],
                       opacity=(1 - q) * 0.6 * E.out_cubic(p), caps=False)
        if self.mpos:
            mx, my, ms = self.mpos
            self.mascot.draw(cv, t, mx, my, ms, poses=[(self.start, "wave"), (self.start + 1.6, "cheer")],
                             enter=self.start, talking=True, look=(0, 0.5))
        k = E.out_back(p, 2.2)
        if not S.logo(cv, self.logo, cx, cy, self.name_size * 1.3, opacity=min(1, p * 2), scale=max(0.01, k)):
            cv.text(self.name, cx, cy, self.ctx.fonts.paths["display"], self.name_size, tone["text"],
                    opacity=min(1, p * 2), scale=max(0.01, k))
        self.kt.draw(cv, t, tone)
        if self.handle:
            hp = self.p_in(t, 0.5, 0.5)
            hy = self.box[3] + u * 3
            cv.text(self.handle, cx, hy, self.ctx.fonts.paths["bold"], u * 5, tone["accent"], opacity=E.out_cubic(hp))
