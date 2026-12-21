"""Customizable mascot.

Default: "Bit", an original screen-faced hover bot drawn from primitives every frame,
so it can blink, look around, lip-sync to the voiceover and change pose.
Every color, the body shape and the antenna come from brand.json -> mascot.

A brand can also supply its own transparent PNG (`mascot.image`); it is then animated
with float, tilt, squash-and-stretch and voice-reactive bounce. Keep private mascot art
out of this repository (use the git-ignored `brands/` folder).
"""

from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw

from ..engine import ease as E
from ..engine.canvas import LANCZOS, Canvas
from ..util import hash01, hex_rgb, mix

# arm angles in degrees from straight down, positive = outward/up; (right, left)
POSES = {
    "idle": (18, 18), "wave": (150, 20), "point": (96, 24), "think": (228, 20), "cheer": (152, 152),
    "shrug": (112, 112), "present": (68, 22), "hold": (60, 60),
}


@lru_cache(maxsize=4)
def _load_image(path: str) -> Image.Image:
    return Image.open(path).convert("RGBA")


class Mascot:
    def __init__(self, ctx, cfg: dict | None = None):
        self.ctx = ctx
        self.cfg = cfg or ctx.brand.get("mascot") or {}
        self.enabled = bool(self.cfg.get("enabled", True)) and bool(getattr(ctx, "mascot", True))

    def draw(self, cv: Canvas, t: float, x: float, y: float, size: float, *, poses=None, enter: float = 0.0,
             exit_t: float | None = None, talking: bool = True, look=(0.0, 0.0), flip: bool = False,
             opacity: float = 1.0):
        """Draw with the body center at (x, y); `size` is the overall height in pixels.
        poses: list of (time, pose_name), blended over 0.3 s."""
        if not self.enabled or opacity <= 0:
            return
        k_in = E.out_back(E.prog(t, enter, 0.45), 2.0) if enter is not None else 1.0
        k_out = 1 - E.in_back(E.prog(t, exit_t, 0.3)) if exit_t is not None else 1.0
        sc = max(0.0, k_in * k_out)
        if sc <= 0.01:
            return
        level = self.ctx.voice(t) if talking else 0.0
        fy = math.sin(t * 2.1) * size * 0.018
        tilt = math.sin(t * 1.3) * 3.0 + (-4 if flip else 4) * level
        if self.cfg.get("image"):
            spr = _load_image(self.cfg["image"])
            h = size
            w = spr.width * h / spr.height
            spr = spr.resize((max(1, int(w)), max(1, int(h))), LANCZOS)
            if flip:
                spr = spr.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            squash = 1 + 0.04 * level + 0.015 * math.sin(t * 4.2)
            cv.sprite(spr, x, y + fy, opacity=opacity, scale=(sc / squash ** 0.5, sc * squash), rot=tilt)
            return
        spr = self._render_bot(t, size, poses or [(0, "idle")], level, look, flip)
        cv.sprite(spr, x, y + fy, anchor=(0.5, 0.52), opacity=opacity, scale=sc, rot=tilt)

    # ------------------------------------------------------------- procedural bot
    def _pose_angles(self, t, poses):
        """Active pose name and arm angles, blending from the previous pose over 0.3 s."""
        poses = sorted(poses)
        idx = 0
        for i, (pt, _) in enumerate(poses):
            if t >= pt:
                idx = i
        name = poses[idx][1]
        cur = POSES.get(name, POSES["idle"])
        if idx == 0:
            return name, cur
        prev = POSES.get(poses[idx - 1][1], POSES["idle"])
        k = E.in_out_cubic(E.prog(t, poses[idx][0], 0.3))
        return name, (prev[0] + (cur[0] - prev[0]) * k, prev[1] + (cur[1] - prev[1]) * k)

    def _render_bot(self, t, size, poses, level, look, flip) -> Image.Image:
        c = self.cfg
        body = hex_rgb(c.get("body", "#F3F0E8"))
        face = hex_rgb(c.get("face", "#151822"))
        eyes = hex_rgb(c.get("eyes", "#35D6A0"))
        acc = hex_rgb(c.get("accent", "#FF5A36"))
        limb = mix(body, face, 0.18)
        shape = c.get("shape", "capsule")
        ss = 2
        s = size / 142 * ss
        W, H = int(132 * s), int(152 * s)
        ox, oy = W / 2, 80 * s
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        P = lambda x, y: (ox + x * s, oy + y * s)  # noqa: E731

        name, (ar, al) = self._pose_angles(t, poses)
        if name == "wave":
            ar += 16 * math.sin(t * 10)
        if name == "cheer":
            b = 8 * math.sin(t * 8)
            ar, al = ar + b, al + b
        if name in ("idle", "present", "hold"):
            ar += 4 * math.sin(t * 1.7)
            al += 4 * math.sin(t * 1.7 + 1.1)
        if flip:
            ar, al = al, ar

        # hover glow + shadow
        hover = 0.5 + 0.5 * math.sin(t * 6)
        x0, y0 = P(-20, 56)
        x1, y1 = P(20, 62)
        d.ellipse((x0, y0, x1, y1), fill=acc + (int(90 + 60 * hover),))
        # arms (behind body when down)
        def arm(side, ang):
            sx, sy = P(30 * side, 8)
            a = math.radians(ang)
            hx, hy = sx + math.sin(a) * side * 27 * s, sy + math.cos(a) * 27 * s
            d.line((sx, sy, hx, hy), fill=limb + (255,), width=int(9 * s))
            r = 7 * s
            d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=body + (255,), outline=limb + (255,), width=max(1, int(2 * s)))
        down = [(1, ar), (-1, al)]
        for side, ang in down:
            if ang < 100:
                arm(side, ang)
        # body
        bx0, by0 = P(-29, -2)
        bx1, by1 = P(29, 50)
        if shape == "round":
            d.ellipse((bx0, by0, bx1, by1), fill=body + (255,))
        else:
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=(22 if shape == "capsule" else 8) * s, fill=body + (255,))
        # chest light pulses with the voice
        cr = (4.5 + 2.5 * level) * s
        cx, cy = P(0, 24)
        d.ellipse((cx - cr * 1.8, cy - cr * 1.8, cx + cr * 1.8, cy + cr * 1.8), fill=acc + (60,))
        d.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=acc + (255,))
        for side, ang in down:
            if ang >= 100:
                arm(side, ang)
        # antenna
        if c.get("antenna", True):
            sway = math.sin(t * 2.6) * 6 + level * 4
            ax0, ay0 = P(0, -56)
            ax1, ay1 = P(sway, -72)
            d.line((ax0, ay0, ax1, ay1), fill=limb + (255,), width=int(4 * s))
            r = 5 * s * (1 + 0.15 * hover)
            d.ellipse((ax1 - r, ay1 - r, ax1 + r, ay1 + r), fill=acc + (255,))
        # head + screen
        hx0, hy0 = P(-38, -58)
        hx1, hy1 = P(38, -2)
        d.rounded_rectangle((hx0, hy0, hx1, hy1), radius=17 * s, fill=body + (255,))
        fx0, fy0 = P(-31, -51)
        fx1, fy1 = P(31, -9)
        d.rounded_rectangle((fx0, fy0, fx1, fy1), radius=12 * s, fill=face + (255,))
        # eyes: blink on a seeded schedule, look direction, squint on emphasis
        period = 3.1 + 1.2 * hash01("blink", int(t / 3.7))
        phase = (t % period) / period
        blink = 1 - E.clamp(1 - abs(phase - 0.97) / 0.03)
        lx, ly = look
        for side in (-1, 1):
            ex, ey = P(side * 13 + lx * 3, -33 + ly * 2)
            rw, rh = 5 * s, 6.5 * s * max(0.12, blink)
            if name == "cheer":
                d.arc((ex - rw * 1.2, ey - rh, ex + rw * 1.2, ey + rh * 1.2), 200, 340, fill=eyes + (255,), width=int(3 * s))
            else:
                d.ellipse((ex - rw, ey - rh, ex + rw, ey + rh), fill=eyes + (255,))
        # mouth: opens with the voice
        mx, my = P(lx * 2, -19)
        if level > 0.06:
            mw, mh = 7 * s, (1.5 + 6 * level) * s
            d.rounded_rectangle((mx - mw, my - mh / 2, mx + mw, my + mh / 2), radius=mh / 2, fill=eyes + (255,))
        else:
            d.arc((mx - 7 * s, my - 6 * s, mx + 7 * s, my + 3 * s), 20, 160, fill=eyes + (255,), width=int(2.6 * s))
        return im.resize((W // ss, H // ss), LANCZOS)
