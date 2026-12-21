"""Word wrapping and auto-fitting text blocks. Text never leaves its box."""

from __future__ import annotations

from dataclasses import dataclass, field

from .fonts import Fonts, load


@dataclass
class Placed:
    index: int
    text: str
    x: float          # left of ink
    baseline: float
    w: float
    line: int


@dataclass
class TextBlock:
    words: list[str]
    fonts: Fonts
    role: str
    box: tuple[float, float, float, float]
    size: float
    min_size: float = 0
    max_lines: int = 4
    align: str = "center"        # left | center | right
    valign: str = "center"       # top | center | bottom
    line_gap: float = 1.12
    placed: list[Placed] = field(default_factory=list)
    lines: list[list[int]] = field(default_factory=list)

    def __post_init__(self):
        x0, y0, x1, y1 = self.box
        bw, bh = x1 - x0, y1 - y0
        lo = self.min_size or self.size * 0.4
        size = self.size
        while True:
            font = self.fonts.get(self.role, size)
            lines = self._wrap(font, bw)
            cap = self._cap(font)
            h = cap + (len(lines) - 1) * size * self.line_gap + size * 0.22
            widest = max((self._line_w(font, ln) for ln in lines), default=0)
            if (len(lines) <= self.max_lines and h <= bh and widest <= bw) or size <= lo:
                break
            size = max(lo, size * 0.93)
        self.size, self.font, self.lines, self.cap = size, font, lines, cap
        self.height = h
        top = {"top": y0, "bottom": y1 - h}.get(self.valign, y0 + (bh - h) / 2)
        self.placed = []
        sp = font.getlength(" ")
        for li, ln in enumerate(lines):
            lw = self._line_w(font, ln)
            x = {"left": x0, "right": x1 - lw}.get(self.align, x0 + (bw - lw) / 2)
            base = top + cap + li * size * self.line_gap
            for i in ln:
                w = font.getlength(self.words[i])
                self.placed.append(Placed(i, self.words[i], x, base, w, li))
                x += w + sp
        self.font_path = self.fonts.paths.get(self.role, self.fonts.paths["bold"])
        self.top = top
        if self.placed:
            self.ink = (min(p.x for p in self.placed), top, max(p.x + p.w for p in self.placed), top + h)
        else:
            self.ink = (x0, top, x0, top)

    def _cap(self, font) -> float:
        b = font.getbbox("HÖİ", anchor="ls")
        return -b[1]

    def _line_w(self, font, ln) -> float:
        return sum(font.getlength(self.words[i]) for i in ln) + font.getlength(" ") * max(0, len(ln) - 1)

    def _wrap(self, font, max_w) -> list[list[int]]:
        lines: list[list[int]] = []
        cur: list[int] = []
        for i, w in enumerate(self.words):
            if w == "\n":
                if cur:
                    lines.append(cur)
                cur = []
                continue
            trial = cur + [i]
            if cur and self._line_w(font, trial) > max_w:
                lines.append(cur)
                cur = [i]
            else:
                cur = trial
        if cur:
            lines.append(cur)
        return lines or [[]]


def fit_line(text: str, fonts: Fonts, role: str, max_w: float, size: float, min_size: float = 8) -> float:
    """Largest size <= `size` at which a single line fits `max_w`."""
    while size > min_size and load(fonts.paths[role], int(size)).getlength(text) > max_w:
        size *= 0.94
    return size
