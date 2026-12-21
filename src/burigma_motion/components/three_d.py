"""Optional 3D: a tiny flat-shaded software renderer (NumPy + Pillow, no GPU, no browser).

Meshes: cube, octahedron, icosahedron, torus, prism, gem. Rotation, perspective,
back-face culling, Lambert shading with a rim tint, painter's sort, optional edges.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from ..engine.canvas import LANCZOS, Canvas
from ..util import hex_rgb, mix

SHAPES = ("icosahedron", "cube", "octahedron", "torus", "prism", "gem")


def _norm(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


@lru_cache(maxsize=None)
def mesh(name: str):
    if name == "cube":
        v = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * 0.62
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    elif name == "octahedron":
        v = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
        f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    elif name == "icosahedron":
        g = (1 + 5 ** 0.5) / 2
        v = _norm(np.array([[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g], [0, 1, -g],
                            [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]], float))
        f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
             (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
             (8, 6, 7), (9, 8, 1)]
    elif name == "torus":
        R, r, n, m = 0.7, 0.28, 28, 12
        v = np.array([[(R + r * math.cos(b)) * math.cos(a), r * math.sin(b), (R + r * math.cos(b)) * math.sin(a)]
                      for a in np.linspace(0, 2 * math.pi, n, endpoint=False)
                      for b in np.linspace(0, 2 * math.pi, m, endpoint=False)])
        f = [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j)
             for i in range(n) for j in range(m)]
    elif name == "prism":
        n = 6
        top = [[0.75 * math.cos(a), -0.55, 0.75 * math.sin(a)] for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        bot = [[x, 0.55, z] for x, _, z in top]
        v = np.array(top + bot, float)
        f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    else:  # gem
        n = 8
        crown = [[0.8 * math.cos(a), -0.2, 0.8 * math.sin(a)] for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        table = [[0.45 * math.cos(a), -0.5, 0.45 * math.sin(a)] for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        v = np.array(crown + table + [[0, 0.9, 0]], float)
        f = [tuple(range(n, 2 * n))[::-1]] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)] + \
            [((i + 1) % n, 2 * n, i) for i in range(n)]
    return v, f


def _rot(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def draw_mesh(cv: Canvas, name: str, cx: float, cy: float, size: float, rx: float, ry: float, rz: float = 0.0,
              color="#FF5A36", light_color="#FFFFFF", dark_color="#000000", edges=None, opacity: float = 1.0,
              scale: float = 1.0):
    if scale <= 0.01 or opacity <= 0:
        return
    v, faces = mesh(name)
    pts = v @ _rot(rx, ry, rz).T
    ss = 2
    S = size * scale * ss
    dist = 3.2
    W = int(S * 1.5) + 4
    proj = np.empty((len(pts), 2))
    zf = dist / (dist - pts[:, 2])
    proj[:, 0] = W / 2 + pts[:, 0] * S * 0.5 * zf
    proj[:, 1] = W / 2 + pts[:, 1] * S * 0.5 * zf
    base, hi, lo = np.array(hex_rgb(color), float), np.array(hex_rgb(light_color), float), np.array(hex_rgb(dark_color), float)
    L = _norm(np.array([-0.5, -0.7, 0.9]))
    drawn = []
    for fc in faces:
        p3 = pts[list(fc)]
        n = np.cross(p3[1] - p3[0], p3[2] - p3[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        if n[2] <= 0:  # facing away (camera looks down -z)
            continue
        lam = max(0.0, float(n @ L))
        col = base * (0.42 + 0.58 * lam)
        col = col + (hi - col) * (lam ** 8) * 0.55          # specular-ish highlight
        col = col + (lo - col) * (1 - n[2]) * 0.35          # darken grazing faces
        drawn.append((p3[:, 2].mean(), [tuple(proj[i]) for i in fc], tuple(int(c) for c in col.clip(0, 255))))
    drawn.sort(key=lambda x: x[0])
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ecol = hex_rgb(edges) if edges else None
    for _, poly, col in drawn:
        d.polygon(poly, fill=col + (255,))
        if ecol:
            d.line(poly + [poly[0]], fill=ecol + (200,), width=max(1, int(ss * size / 220)), joint="curve")
    im = im.resize((W // ss, W // ss), LANCZOS)
    cv.sprite(im, cx, cy, opacity=opacity)


def palette_for(tone: dict) -> dict:
    return {"color": tone["accent"], "light_color": mix(tone["accent"], "#FFFFFF", 0.8),
            "dark_color": mix(tone["bg0"], "#000000", 0.4)}
