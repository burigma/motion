"""Output formats, safe areas and a resolution-independent layout grid."""

from __future__ import annotations

from dataclasses import dataclass

# name -> (width, height, safe rect (x0, y0, x1, y1) in full-resolution pixels)
# 9:16 safe area keeps text clear of Reels/Shorts/TikTok UI: top bar, right action rail, bottom caption.
FORMATS: dict[str, tuple[int, int, tuple[int, int, int, int]]] = {
    "9:16": (1080, 1920, (60, 220, 940, 1500)),
    "16:9": (1920, 1080, (110, 90, 1810, 990)),
    "4:5": (1080, 1350, (70, 100, 1010, 1230)),
    "1:1": (1080, 1080, (72, 80, 1008, 1000)),
}

ALIASES = {"vertical": "9:16", "reels": "9:16", "shorts": "9:16", "landscape": "16:9", "youtube": "16:9",
           "portrait": "4:5", "feed": "4:5", "square": "1:1", "9x16": "9:16", "16x9": "16:9", "4x5": "4:5", "1x1": "1:1"}


def normalize(fmt: str) -> str:
    f = ALIASES.get(fmt.lower(), fmt)
    if f not in FORMATS:
        raise ValueError(f"Unknown format {fmt!r}. Use one of: {', '.join(FORMATS)}")
    return f


def file_tag(fmt: str) -> str:
    return normalize(fmt).replace(":", "x")


@dataclass(frozen=True)
class Layout:
    """Pixel geometry for one format at one render scale. Components size everything from this."""

    fmt: str
    scale: float = 1.0

    @property
    def W(self) -> int:
        return int(round(FORMATS[self.fmt][0] * self.scale)) // 2 * 2

    @property
    def H(self) -> int:
        return int(round(FORMATS[self.fmt][1] * self.scale)) // 2 * 2

    @property
    def safe(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = FORMATS[self.fmt][2]
        s = self.scale
        return x0 * s, y0 * s, x1 * s, y1 * s

    @property
    def sx0(self): return self.safe[0]
    @property
    def sy0(self): return self.safe[1]
    @property
    def sx1(self): return self.safe[2]
    @property
    def sy1(self): return self.safe[3]
    @property
    def sw(self): return self.sx1 - self.sx0
    @property
    def sh(self): return self.sy1 - self.sy0
    @property
    def cx(self): return (self.sx0 + self.sx1) / 2
    @property
    def cy(self): return (self.sy0 + self.sy1) / 2

    @property
    def u(self) -> float:
        """One layout unit: 1% of the usable short dimension. Type and spacing scale with it."""
        return min(self.sw, self.sh * 0.9) / 100

    @property
    def portrait(self) -> bool:
        """Stacked layouts (9:16, 4:5 and 1:1); side-by-side only for wide frames."""
        return self.H >= self.W * 0.95

    @property
    def landscape(self) -> bool:
        return self.W > self.H * 1.1

    def at(self, fx: float, fy: float) -> tuple[float, float]:
        """Point at fractions of the safe area."""
        return self.sx0 + self.sw * fx, self.sy0 + self.sh * fy

    def box(self, fx0: float, fy0: float, fx1: float, fy1: float) -> tuple[float, float, float, float]:
        return (*self.at(fx0, fy0), *self.at(fx1, fy1))
