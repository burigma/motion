"""The four-tile motif of the example films: a modular "B" built from four tiles on a 2×2 grid.

This is a design motif, not the official BURIGMA logo (docs/media/logo.png).

    ┌────┐ ╭───╮      TL  paper  – square, top-left corner fully rounded
    │ TL │ │TR  )     TR  amber  – "D" bowl
    ├────┤ ├───╯      BL  coral  – square, bottom-left corner fully rounded
    │ BL │ │BR  )     BR  lilac  – "D" bowl
    └────┘ ╰───╯

The stem is two squares, the bowls are two D shapes: square + circle, the two
primitives every BURIGMA Motion film is built from. Original design (MIT).
"""

from __future__ import annotations

from .motion.geom import Path, rrect

PALETTE = {
    "ink": "#0C0D12", "paper": "#F3EFE6", "coral": "#FF5A36", "amber": "#FFB23E", "lilac": "#9B8CFF", "mute": "#8C8F9C",
}
ORDER = ("TL", "TR", "BL", "BR")
COLORS = {"TL": PALETTE["paper"], "TR": PALETTE["amber"], "BL": PALETTE["coral"], "BR": PALETTE["lilac"]}


def tile_centers(cx: float, cy: float, size: float) -> dict[str, tuple[float, float, float]]:
    """Centre (x, y) and cell edge length c of every tile for a mark `size` wide."""
    g = size * 0.07
    c = (size - g) / 2
    x0, y0 = cx - size / 2, cy - size / 2
    return {"TL": (x0 + c / 2, y0 + c / 2, c), "TR": (x0 + c + g + c / 2, y0 + c / 2, c),
            "BL": (x0 + c / 2, y0 + c + g + c / 2, c), "BR": (x0 + c + g + c / 2, y0 + c + g + c / 2, c)}


def tile(name: str, x: float, y: float, c: float) -> Path:
    s, big = c * 0.12, c * 0.5
    corners = {"TL": (big, s, s, s), "BL": (s, s, s, big), "TR": (s, big, big, s), "BR": (s, big, big, s)}[name]
    return rrect(x, y, c, c, corners=corners)


def mark(cx: float, cy: float, size: float) -> list[tuple[str, Path, str]]:
    return [(n, tile(n, x, y, c), COLORS[n]) for n, (x, y, c) in tile_centers(cx, cy, size).items()]


def save_png(path, size: int = 512, background=None):
    """Write the mark as a PNG (transparent unless a background colour is given)."""
    from PIL import Image

    from .motion.canvas import Canvas
    cv = Canvas(size, size)
    for _, p, col in mark(size / 2, size / 2, size * 0.78):
        cv.fill(p, col)
    if background:
        cv.background(background)
        Image.fromarray(cv.to_rgb8()).save(path)
    else:
        a = cv.buf.copy()
        alpha = a[..., 3:4]
        rgb_ = (a[..., :3] / (alpha + 1e-6)).clip(0, 1)
        out = (rgb_ * 255).astype("uint8")
        Image.fromarray(__import__("numpy").concatenate([out, (alpha * 255).astype("uint8")], 2), "RGBA").save(path)
