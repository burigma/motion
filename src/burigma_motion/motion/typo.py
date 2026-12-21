"""Typography for films: font families with variable weight, glyph layout with kerning.

Family resolution (first found wins):
  1. an explicit .ttf/.otf path
  2. fonts installed with `burigma-motion fonts --install inter` (~/.burigma_motion/fonts)
  3. variable system fonts (Segoe UI Variable, Bahnschrift), then the V1 system fallbacks
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

from ..engine import fonts as v1fonts


def fonts_home() -> Path:
    base = os.environ.get("BURIGMA_MOTION_HOME") or str(Path.home() / ".burigma_motion")
    return Path(base) / "fonts"


FAMILIES = {
    "sans": ["InterVariable.ttf", "Inter-Variable.ttf", "SegUIVar.ttf", "bahnschrift.ttf"],
    "display": ["InterVariable.ttf", "SegUIVar.ttf", "bahnschrift.ttf"],
    "mono": ["JetBrainsMono[wght].ttf", "JetBrainsMono-Regular.ttf", "CascadiaMono.ttf", "consola.ttf",
             "DejaVuSansMono.ttf", "Menlo.ttc"],
}


@lru_cache(maxsize=None)
def resolve(family: str) -> str:
    p = Path(family)
    if p.suffix.lower() in (".ttf", ".otf", ".ttc") and p.is_file():
        return str(p)
    home = fonts_home()
    for name in FAMILIES.get(family, [family]):
        if home.is_dir():
            hit = next(iter(home.rglob(name)), None)
            if hit:
                return str(hit)
        f = v1fonts.find(name)
        if f:
            return f
    return v1fonts.resolve("mono" if family == "mono" else "regular")


@lru_cache(maxsize=1024)
def font(family: str, size: float, weight: float = 400) -> ImageFont.FreeTypeFont:
    """Font at integer pixel size with the weight axis set when the font is variable."""
    path = resolve(family)
    f = ImageFont.truetype(path, max(2, int(round(size))))
    try:
        axes = f.get_variation_axes()
    except Exception:  # not a variable font
        return f
    vals = []
    for ax in axes:
        name = ax.get("name", b"")
        name = name.decode() if isinstance(name, bytes) else str(name)
        if name.lower().startswith("weight") or name.lower() == "wght":
            vals.append(max(ax["minimum"], min(ax["maximum"], weight)))
        elif name.lower().startswith("optical") or name.lower() == "opsz":
            vals.append(max(ax["minimum"], min(ax["maximum"], size * 0.75)))
        else:
            vals.append(ax["default"])
    try:
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f


def advances(text: str, family: str, size: float, weight: float = 400, tracking: float = 0.0) -> list[float]:
    """Left x of each glyph (kerning included) plus the total width as the last entry.
    Measured at 4× for sub-pixel precision. tracking is in 1/1000 em."""
    ref = 4
    f = font(family, size * ref, weight)
    xs = [0.0]
    for i in range(1, len(text) + 1):
        xs.append(f.getlength(text[:i]) / ref + tracking / 1000 * size * i)
    return xs


def metrics(family: str, size: float, weight: float = 400) -> tuple[float, float, float]:
    """(cap height, ascent, descent) in pixels."""
    f = font(family, size * 4, weight)
    asc, desc = f.getmetrics()
    cap = -f.getbbox("H", anchor="ls")[1]
    return cap / 4, asc / 4, desc / 4
