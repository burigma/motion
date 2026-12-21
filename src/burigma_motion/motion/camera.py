"""Perspective camera for flat layers and 3D extrusions.

    cam = Persp(rx=18, ry=-24, center=(540, 960), focal=1800, dolly=1.0)
    with cv.layer(warp=cam):            # anything drawn inside is projected in perspective
        draw_ui(cv)
    cam.apply(points)                   # project 2D design points (z = 0 plane)

`extrude(path, depth)` + `draw_mesh(cv, mesh, …)` render flat-shaded 3D solids from any 2D shape.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from .canvas import rgb
from .geom import Path


def rot3(rx: float, ry: float, rz: float) -> np.ndarray:
    ax, ay, az = (math.radians(v) for v in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class Persp:
    """A plane rotated in 3D around `center`, seen by a pinhole camera at distance `focal`.
    dolly > 1 moves the camera closer (zoom with perspective); pan shifts the result."""

    def __init__(self, rx=0.0, ry=0.0, rz=0.0, center=(960.0, 540.0), focal=2000.0, dolly=1.0, pan=(0.0, 0.0), z=0.0):
        self.rx, self.ry, self.rz = rx, ry, rz
        self.center, self.focal, self.dolly, self.pan, self.z = center, focal, dolly, pan, z

    def homography(self) -> np.ndarray:
        R = rot3(self.rx, self.ry, self.rz)
        cx, cy = self.center
        f = self.focal
        d = f / self.dolly - self.z          # camera distance to the plane centre
        # plane point (x, y) -> X = R @ (x - cx, y - cy, 0); screen = c + f * X.xy / (d + X.z)
        T = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1]], float)
        P = np.array([[f * R[0, 0], f * R[0, 1], 0], [f * R[1, 0], f * R[1, 1], 0], [R[2, 0], R[2, 1], d]], float)
        C = np.array([[1, 0, cx + self.pan[0]], [0, 1, cy + self.pan[1]], [0, 0, 1]], float)
        return C @ P @ T

    def apply(self, pts) -> np.ndarray:
        p = np.asarray(pts, float)
        H = self.homography()
        q = np.c_[p, np.ones(len(p))] @ H.T
        return q[:, :2] / q[:, 2:3]

    def path(self, path: Path) -> Path:
        return Path([self.apply(c) for c in path.contours], list(path.closed), list(path.holes))


# ------------------------------------------------------------------ 3D solids
class Mesh:
    def __init__(self, verts: np.ndarray, faces: list, kinds: list):
        self.verts, self.faces, self.kinds = np.asarray(verts, float), faces, kinds


def extrude(path: Path, depth: float, center=None) -> Mesh:
    """Extrude the main contour of a 2D path into a prism (front, back and side faces)."""
    c = path.main
    x, y = c[:, 0], c[:, 1]
    if 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) > 0:
        c = c[::-1]                       # consistent winding → correct culling
    n = len(c)
    cx, cy = center if center is not None else c.mean(axis=0)
    front = np.c_[c[:, 0] - cx, c[:, 1] - cy, np.full(n, -depth / 2)]
    back = np.c_[c[:, 0] - cx, c[:, 1] - cy, np.full(n, depth / 2)]
    verts = np.vstack([front, back])
    faces, kinds = [list(range(n)), list(range(2 * n - 1, n - 1, -1))], ["front", "back"]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, n + i, n + j, j])
        kinds.append("side")
    return Mesh(verts, faces, kinds)


def draw_mesh(cv, mesh: Mesh, pos=(960.0, 540.0, 0.0), rot=(0.0, 0.0, 0.0), focal: float = 1800.0,
              colors=None, light=(-0.35, -0.55, -0.75), ambient: float = 0.58, opacity: float = 1.0, ss: int = 2,
              scale: float = 1.0):
    """Flat-shaded solid: perspective projection, back-face culling, painter's sort, one rasterization.
    colors: {"front": c, "back": c, "side": c} or a single colour."""
    R = rot3(*rot)
    V = (mesh.verts * scale) @ R.T
    V[:, 2] += focal + pos[2]
    P = np.empty((len(V), 2))
    P[:, 0] = pos[0] + focal * V[:, 0] / V[:, 2]
    P[:, 1] = pos[1] + focal * V[:, 1] / V[:, 2]
    M = cv._m[-1]
    D = M.apply(P)
    L = np.array(light, float)
    L /= np.linalg.norm(L)
    cols = colors if isinstance(colors, dict) else {"front": colors or "#FFFFFF", "back": colors or "#FFFFFF",
                                                    "side": colors or "#FFFFFF"}
    items = []
    for f, kind in zip(mesh.faces, mesh.kinds):
        q = D[f]
        area = 0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
        if area >= 0:   # back-facing (screen y is down)
            continue
        v = V[f[:3]]
        nrm = np.cross(v[1] - v[0], v[2] - v[0])
        nn = np.linalg.norm(nrm)
        nrm = nrm / nn if nn > 1e-9 else np.array([0, 0, -1.0])
        if nrm[2] > 0:          # visible faces point toward the camera
            nrm = -nrm
        shade = ambient + (1 - ambient) * max(0.0, float(nrm @ L))   # L points from the surface to the light
        base = rgb(cols.get(kind, "#FFFFFF"))
        col = np.clip(base * shade + (1 - base) * 0.08 * max(0, shade - 0.85), 0, 1)
        items.append((V[f, 2].mean(), q, col))
    if not items:
        return
    items.sort(key=lambda x: -x[0])
    allp = np.concatenate([q for _, q, _ in items])
    x0, y0 = max(0, int(allp[:, 0].min()) - 2), max(0, int(allp[:, 1].min()) - 2)
    x1, y1 = min(cv.W, int(allp[:, 0].max()) + 3), min(cv.H, int(allp[:, 1].max()) + 3)
    if x1 <= x0 or y1 <= y0:
        return
    w, h = x1 - x0, y1 - y0
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _, q, col in items:
        pts = [((x - x0) * ss, (y - y0) * ss) for x, y in q]
        c8 = tuple(int(v * 255 + 0.5) for v in col) + (255,)
        d.polygon(pts, fill=c8, outline=c8)
    im = im.resize((w, h), Image.Resampling.BOX)
    cv.blit_rgba(np.asarray(im), x0, y0, opacity)
