"""Font resolution. Brand fonts first, then common system fonts. Nothing is bundled.

Roles: display (heavy headlines), bold, regular, mono.
A brand can give a file path or a family/file name for each role.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

# Ordered candidates per role (file names, matched case-insensitively). All have Latin Extended (Turkish) coverage.
CANDIDATES = {
    "display": ["Inter-Black.ttf", "Inter-ExtraBold.ttf", "Montserrat-Black.ttf", "Montserrat-ExtraBold.ttf",
                "seguibl.ttf", "segoeuib.ttf", "ariblk.ttf", "Arial Black.ttf", "HelveticaNeue.ttc",
                "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Black.ttf", "NotoSans-Bold.ttf", "arialbd.ttf"],
    "bold": ["Inter-Bold.ttf", "Montserrat-Bold.ttf", "segoeuib.ttf", "seguisb.ttf", "Arial Bold.ttf", "arialbd.ttf",
             "HelveticaNeue.ttc", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf"],
    "regular": ["Inter-Regular.ttf", "Inter-Medium.ttf", "Montserrat-Medium.ttf", "segoeui.ttf", "Arial.ttf", "arial.ttf",
                "HelveticaNeue.ttc", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf"],
    "mono": ["JetBrainsMono-Bold.ttf", "JetBrainsMono-Regular.ttf", "CascadiaMono.ttf", "consolab.ttf", "consola.ttf",
             "Menlo.ttc", "DejaVuSansMono-Bold.ttf", "DejaVuSansMono.ttf", "LiberationMono-Bold.ttf", "cour.ttf"],
}


def _font_dirs() -> list[Path]:
    dirs = []
    if sys.platform == "win32":
        dirs += [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"]
    elif sys.platform == "darwin":
        dirs += [Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"),
                 Path.home() / "Library" / "Fonts"]
    else:
        dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
                 Path.home() / ".local" / "share" / "fonts"]
    return [d for d in dirs if d.is_dir()]


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    idx: dict[str, str] = {}
    for d in _font_dirs():
        for p in d.rglob("*"):
            if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                idx.setdefault(p.name.lower(), str(p))
    return idx


def find(name: str | None) -> str | None:
    if not name:
        return None
    p = Path(name)
    if p.is_file():
        return str(p)
    idx = _index()
    low = name.lower()
    if low in idx:
        return idx[low]
    for ext in (".ttf", ".otf", ".ttc"):
        if low + ext in idx:
            return idx[low + ext]
    compact = low.replace(" ", "")
    for k, v in idx.items():  # family-ish match, e.g. "Inter Bold" -> inter-bold.ttf
        if k.replace("-", "").replace("_", "").startswith(compact.replace("-", "")):
            return v
    return None


@lru_cache(maxsize=None)
def resolve(role: str, preferred: str | None = None) -> str:
    for name in ([preferred] if preferred else []) + CANDIDATES.get(role, []) + CANDIDATES["bold"]:
        f = find(name)
        if f:
            return f
    raise RuntimeError(
        "No usable font found. Add a .ttf to your brand.json fonts (e.g. an OFL font such as Inter) "
        "or install DejaVu/Noto fonts.")


@lru_cache(maxsize=512)
def load(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, max(4, int(size)))


class Fonts:
    """Role -> font path for one brand."""

    def __init__(self, brand_fonts: dict | None = None):
        bf = brand_fonts or {}
        self.paths = {r: resolve(r, bf.get(r)) for r in ("display", "bold", "regular", "mono")}

    def get(self, role: str, size: float) -> ImageFont.FreeTypeFont:
        return load(self.paths.get(role, self.paths["bold"]), int(round(size)))
