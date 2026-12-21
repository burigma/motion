"""BURIGMA Motion — launch film (V2 demo). 22 s, 1920×1080, 60 fps, no voiceover.

Visual rule: everything is born from, and returns to, the four-tile motif
(two squares and two D-bowls on a 2×2 grid). Every scene hands one element to the
next: dot → tiles → tile field → line → type → cursor → shape → bar → underline →
iris → cards → frame → chip → tiles → logo. The film closes on the official BURIGMA logo
(docs/media/logo.png, not covered by the MIT license); point LOGO_FILE at your own logo to close on your brand.

Render:  burigma-motion film examples/promo/film.py            (final)
         burigma-motion film examples/promo/film.py --preview  (half size, 30 fps)
         burigma-motion film examples/promo/film.py --frames 0.5,3,7,16.2
"""

import math
import os

import numpy as np
from PIL import Image, ImageFilter

from burigma_motion.brandmark import ORDER, PALETTE, tile, tile_centers
from burigma_motion.motion import (GLIDE, PUSH, SETTLE, SNAP, Beat, Film, Linear, Radial, Score, circle, curve,
                                   damped, lerp, mixc, morph_path, out_back, rect, rrect, seg, star)

INK, PAPER, CORAL, AMBER, LILAC, MUTE = (PALETTE[k] for k in ("ink", "paper", "coral", "amber", "lilac", "mute"))
CX, CY = 960, 540
B = Beat(120)                       # 1 beat = 0.5 s, 1 bar = 2 s
ARRIVE = curve(0.62, 0.0, 0.18, 1.0)   # accelerate in, settle late (used for the final convergence)


def blur_windows(t):
    """Motion blur only where things travel fast (keeps the render quick)."""
    for a, b in ((0.0, 0.62), (1.82, 2.42), (5.4, 6.12), (9.5, 10.2), (11.5, 12.1), (15.3, 16.12)):
        if a <= t <= b:
            return 3
    return 1


def background(t):
    return BG_PAPER if 10.05 <= t < 13.9 and paper_cover(t) >= 1 else BG_INK


BG_INK = Radial((960, 470), 1250, [(0, "#161925"), (0.6, "#0D0E14"), (1, "#07080B")])
BG_PAPER = Radial((960, 500), 1300, [(0, "#F7F4EC"), (1, "#E7E2D6")])

film = Film(1920, 1080, fps=60, duration=22.0, background=background, title="burigma-motion-launch",
            motion_blur=blur_windows, shutter=0.55, grain=0.022, vignette=0.22)


# ------------------------------------------------------------------ shared helpers
def glow(cv, x, y, r, col, k=1.0):
    """Cheap soft light: additive radial fill."""
    if k > 0.01:
        cv.fill(circle(x, y, r), Radial((x, y), r, [(0, mixc("#000000", col, 0.35 * k)), (1, "#000000")]), blend="add")


@film.layer(0, 22, z=-10)
def ambience(cv, t):
    """Two slow coloured lights drifting behind everything (never static)."""
    k = 1 - seg(t, 10.0, 10.4) + seg(t, 13.8, 14.3)
    glow(cv, 960 + 380 * math.sin(t * 0.21), 420 + 120 * math.cos(t * 0.17), 900, CORAL, 0.35 * k)
    glow(cv, 960 - 420 * math.cos(t * 0.15), 640 + 90 * math.sin(t * 0.23), 820, LILAC, 0.30 * k)


# ================================================================== 1. genesis (0–2.4)
FIELD_COLS, FIELD_ROWS, FIELD_STEP, FIELD_SIZE = 13, 7, 140, 70
CELLS = []
for j in range(FIELD_ROWS):
    for i in range(FIELD_COLS):
        x = CX + (i - (FIELD_COLS - 1) / 2) * FIELD_STEP
        y = CY + (j - (FIELD_ROWS - 1) / 2) * FIELD_STEP
        d = math.hypot((x - CX) / 960, (y - CY) / 540)
        CELLS.append((i, j, x, y, d, ORDER[(i + j * 3) % 4], (i * 7 + j * 3) % 4))


@film.layer(0, 2.5)
def genesis(cv, t):
    # a coral dot streaks in and lands
    if t < 0.62:
        u = seg(t, 0.0, 0.42, curve(0.5, 0, 0.9, 0.6))
        p0, p1, p2, p3 = (-60, 140), (520, -60), (820, 180), (CX, CY)
        q = [((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d)
             for a, b, c, d in zip(p0, p1, p2, p3)]
        sq = damped(t, 0.42, 3.2, 9.0)
        rx, ry = 18 * (1 + 0.7 * sq), 18 * (1 - 0.45 * sq)
        cv.fill(rrect(q[0], q[1] + (18 - ry), rx * 2, ry * 2, min(rx, ry)), CORAL)
        glow(cv, q[0], q[1], 160, CORAL, 0.8)
    # the dot splits into the four tiles of the mark (tiny), then the pattern spreads
    if 0.5 <= t:
        split = seg(t, 0.5, 0.86, SNAP)
        for name, (x, y, c) in tile_centers(CX, CY, 150).items():
            px, py = lerp(CX, x, split), lerp(CY, y, split)
            cc = lerp(8, c, split) * (1 - seg(t, 1.0, 1.2))
            if cc > 1:
                cv.fill(tile(name, px, py, cc), {"TL": PAPER, "TR": AMBER, "BL": CORAL, "BR": LILAC}[name])
    for (i, j, x, y, d, name, rot0) in CELLS:
        a = 0.95 + d * 0.55
        k = seg(t, a, a + 0.42, SNAP)
        if k <= 0:
            continue
        # sweep: every tile turns a quarter as a wave passes left → right
        turn = seg(t, 1.45 + i * 0.03, 1.75 + i * 0.03, GLIDE)
        # collapse into a dotted line (the baseline of the next scene)
        c0 = 1.86 + abs(i - 6) * 0.018 + j * 0.01
        col_k = seg(t, c0, c0 + 0.38, curve(0.55, 0, 0.2, 1))
        lx = CX + (i - 6) * 66
        px, py = lerp(x, lx, col_k), lerp(y, 622, col_k)
        size = FIELD_SIZE * (0.35 + 0.65 * k) * (1 - 0.86 * col_k)
        shape = tile(name, 0, 0, size)
        if col_k > 0:
            shape = morph_path(shape, circle(0, 0, size / 2), col_k, 96)
        col = {"TL": PAPER, "TR": AMBER, "BL": CORAL, "BR": LILAC}[name]
        op = k * (1 - seg(t, 2.25, 2.42))
        with cv.at(px, py, rot=(rot0 + turn) * 90 - 90 * (1 - k)):
            cv.fill(shape, col, opacity=op)


# ================================================================== 2. "Motion design" (2.2–4.4)
TITLE = "Motion design"


def title_fx(t):
    def fx(i, g):
        a = 2.3 + i * 0.035
        rise = 1 - seg(t, a, a + 0.62, SNAP)
        w = 500
        if i >= 7:
            w = 500 + 260 * seg(t, 3.0, 3.35, SNAP)
        return {"dy": rise * 170, "weight": w, "paint": CORAL if i >= 7 else PAPER,
                "scale": 1 + 0.05 * damped(t, 3.0, 2.0, 7) if i >= 7 else 1}
    return fx


@film.layer(2.2, 4.5)
def title(cv, t):
    # the dotted line resolves into a hairline, then retracts
    grow = seg(t, 2.25, 2.55, SNAP)
    gone = seg(t, 3.35, 3.85, GLIDE)
    if grow > 0 and gone < 1:
        x0 = lerp(CX, 560, grow) + (1360 - 560) * gone
        x1 = lerp(CX, 1360, grow)
        cv.fill(rect(x0, 621, max(0, x1 - x0), 3), PAPER, opacity=0.9)
    lift = seg(t, 3.9, 4.45, GLIDE)
    with cv.at(CX, lerp(575, 400, lift), scale=lerp(1, 0.6, lift)):
        with cv.layer(matte=lambda c: c.fill(rect(-2000, -800, 4000, 846), "#fff"), opacity=lerp(1, 0.55, lift)):
            cv.text(TITLE, 0, 0, 132, PAPER, weight=500, align="center", tracking=-12, fx=title_fx(t))


# ================================================================== 3. typing + cursor (3.9–6.1)
LINE = "directed by your agent."


@film.layer(3.9, 6.15)
def typing(cv, t):
    # the faded title stays above while the new line types
    out = seg(t, 5.2, 5.6, PUSH)
    with cv.at(CX, lerp(400, 330, out), scale=0.6):
        cv.text(TITLE, 0, 0, 132, PAPER, weight=500, align="center", tracking=-12, opacity=0.55 * (1 - out),
                fx=lambda i, g: {"weight": 760 if i >= 7 else 500, "paint": CORAL if i >= 7 else PAPER})
    n = int(len(LINE) * seg(t, 4.3, 5.25, curve(0.3, 0.1, 0.7, 0.9)))
    run = cv.text(LINE, CX, 610, 84, PAPER, weight=430, align="center", tracking=-8, measure_only=True)
    shown = LINE[:n]
    if shown:
        cv.text(shown, run.x0, 610 - 160 * out, 84, PAPER, weight=430, tracking=-8, opacity=1 - out,
                fx=lambda i, g: {"paint": AMBER if i >= 17 else PAPER})
    # cursor: blinks, follows the text, then grows into the square of the next scene
    cx = (run.glyphs[n - 1].x + run.glyphs[n - 1].w if n else run.x0) + 14
    grow = seg(t, 5.45, 6.05, curve(0.7, 0, 0.2, 1))
    blink = 1.0 if (4.25 < t < 5.35 or int(t * 4) % 2 == 0) else 0.0
    x = lerp(cx, CX, grow)
    y = lerp(580, CY, grow)
    w, h = lerp(12, 240, grow), lerp(84, 240, grow)
    if t >= 4.05:
        cv.fill(rrect(x, y, w, h, lerp(3, 26, grow)), CORAL, opacity=max(blink, grow > 0))


# ================================================================== 4. shapes that transform (6.0–8.2)
def shape_at(t):
    """The hero shape: square → circle → bowl → star → bar, one change per beat."""
    s = 240
    stages = [(6.0, rrect(0, 0, s, s, 26), CORAL), (6.5, circle(0, 0, s * 0.56), AMBER),
              (7.0, tile("TR", 0, 0, s), LILAC), (7.5, star(0, 0, s * 0.66, 0.48, 5), PAPER),
              (7.92, rrect(0, 0, 760, 12, 6), PAPER)]
    path, col, rot, k = stages[0][1], stages[0][2], 0.0, 0.0
    for (ta, pa, ca), (tb, pb, cb) in zip(stages, stages[1:]):
        if t >= ta:
            k = seg(t, tb - 0.04, tb + 0.3, SNAP)
            path = morph_path(pa, pb, k, 200) if k > 0 else pa
            col = mixc(ca, cb, k)
            rot = (stages.index((tb, pb, cb)) - 1 + k) * 90 if tb < 7.9 else 270 + 90 * k
    bump = 1 + 0.07 * sum(damped(t, b_, 2.4, 7.5) for b_ in (6.5, 7.0, 7.5))
    return path, col, rot, bump


@film.layer(6.0, 8.3)
def shapes(cv, t):
    y = lerp(CY, 640, seg(t, 7.95, 8.3, GLIDE))
    for d, op in ((0.15, 0.08), (0.1, 0.14), (0.05, 0.22)):          # time echoes
        if t - d >= 6.0 and t < 7.9:
            p, col, rot, bump = shape_at(t - d)
            with cv.at(CX, CY, rot=rot, scale=bump):
                cv.stroke(p, 2, col, opacity=op)
    p, col, rot, bump = shape_at(t)
    with cv.at(CX, y, rot=rot if t < 7.9 else 0, scale=bump):
        cv.fill(p, col)
    cap = seg(t, 6.15, 6.6, SNAP) * (1 - seg(t, 7.55, 7.85, PUSH))
    cv.text("Shapes that transform.", CX, 880 + 24 * (1 - cap), 44, MUTE, weight=420, align="center", opacity=cap)


# ================================================================== 5. type that moves (7.9–10.2)
WORDS = "Type that moves"


@film.layer(7.9, 10.25)
def kinetic(cv, t):
    run = cv.text(WORDS, CX, 600, 150, PAPER, weight=500, align="center", tracking=-14, measure_only=True)
    m0, m1 = run.span(10, 15)
    # the bar from the shape scene becomes the underline of "moves"
    k = seg(t, 8.05, 8.55, GLIDE)
    gone = seg(t, 9.55, 9.8, PUSH)
    x0, x1 = lerp(CX - 380, m0, k), lerp(CX + 380, m1, k)
    if gone < 1:
        cv.fill(rrect((x0 + x1) / 2 + gone * 300, lerp(640, 636, k), (x1 - x0) * (1 - gone), lerp(12, 10, k), 5), CORAL)
    amp = seg(t, 8.55, 8.9) * (1 - seg(t, 9.4, 9.6))

    def fx(i, g):
        a = 8.0 + i * 0.03
        p = seg(t, a, a + 0.55, lambda x: out_back(x, 1.6))
        e = {"dy": -(1 - p) * 140 - 22 * sum(damped(t, b_ + i * 0.02, 2.2, 8) for b_ in (8.5, 9.0)),
             "rot": -18 * (1 - p), "opacity": seg(t, a, a + 0.2),
             "weight": 500 + amp * 380 * (0.5 + 0.5 * math.sin(t * 6.5 - i * 0.55)),
             "paint": CORAL if i >= 10 else PAPER}
        if i >= 10:  # "moves" scatters outward
            s = seg(t, 9.58 + (i - 10) * 0.02, 10.05, PUSH)
            ang = (i - 12) * 0.55 - math.pi / 2
            e.update(dx=math.cos(ang) * 900 * s, dy=e["dy"] + math.sin(ang) * 520 * s, rot=e["rot"] + 220 * s * (i - 12),
                     scale=1 - 0.5 * s)
        else:
            e["opacity"] *= 1 - seg(t, 9.5, 9.8, PUSH)
            e["dy"] += 60 * seg(t, 9.5, 9.85, PUSH)
        return e

    cv.text(WORDS, CX, 600, 150, PAPER, weight=500, align="center", tracking=-14, fx=fx)


# ================================================================== 6. masks & layers on paper (9.8–12.2)
def paper_cover(t):
    return seg(t, 9.82, 10.32, curve(0.65, 0, 0.25, 1)) * (1 - seg(t, 13.62, 14.12, curve(0.6, 0, 0.3, 1)))


@film.layer(9.8, 14.2, z=-5)
def paper(cv, t):
    k = paper_cover(t)
    if 0 < k < 1:
        r = 1150 * k
        if t < 12:
            cv.fill(circle(CX, CY, r), BG_PAPER)
            cv.stroke(circle(CX, CY, r + 10), 20 * (1 - k), CORAL, opacity=1 - k)
        else:  # iris closes: an ink hole opens in the paper
            ink_r = 1150 * (1 - k)
            with cv.layer(matte=lambda c: c.fill(circle(CX, CY, ink_r), "#fff"), invert=True):
                cv.fill(rect(0, 0, 1920, 1080), BG_PAPER)


CARDS = [(-470, AMBER, "Masks", -7), (0, LILAC, "Layers", 2), (470, CORAL, "Depth", 6)]


@film.layer(10.0, 12.25)
def cards(cv, t):
    merge = seg(t, 11.55, 12.05, curve(0.6, 0, 0.25, 1))
    for n, (dx, col, word, rot) in enumerate(CARDS):
        a = 10.12 + n * 0.14
        k = seg(t, a, a + 0.62, SNAP)
        if k <= 0:
            continue
        drift = (t - 10) * (12 + n * 10)
        x = lerp(CX + dx + drift, CX, merge)
        y = CY + 620 * (1 - k)
        r = rot * (1 - k * 0.4) * (1 - merge)
        w, h = lerp(400, 640, merge), lerp(520, 360, merge)
        op = 1 - seg(t, 11.75, 12.0)
        with cv.layer(blur=22, opacity=0.22 * op):
            with cv.at(x + 14, y + 30, rot=r):
                cv.fill(rrect(0, 0, w, h, 36), "#3A2E2A")
        with cv.at(x, y, rot=r):
            cv.fill(rrect(0, 0, w, h, 36), col, opacity=op)
            reveal = seg(t, 10.55 + n * 0.32, 11.0 + n * 0.32, SNAP)
            if reveal > 0:
                with cv.layer(matte=lambda c, rv=reveal: c.fill(circle(0, -40, 330 * rv), "#fff"), opacity=op * (1 - merge)):
                    _card_icon(cv, n, t)
                    cv.text(word, 0, 170, 66, INK, weight=650, align="center", tracking=-10)


def _card_icon(cv, n, t):
    if n == 0:   # a mask: a disc cut by a moving aperture
        cv.fill(circle(0, -60, 95), INK)
        cv.fill(circle(38 * math.sin(t * 2.2), -60, 52), AMBER)
    elif n == 1:  # layers: three offset plates
        for k in range(3):
            off = (k - 1) * (24 + 6 * math.sin(t * 2 + k))
            cv.fill(rrect(off, -60 - off, 150, 100, 14), mixc(INK, LILAC, k * 0.3))
    else:         # depth: nested squares receding
        for k in range(4):
            s = 190 - k * 44
            cv.stroke(rrect(0, -60, s, s, 10), 5, INK, opacity=1 - k * 0.2)


# ================================================================== 7. every format (11.7–14.2)
FORMATS = [(12.0, 640, 360, "16:9"), (12.5, 304, 540, "9:16"), (13.0, 432, 540, "4:5"), (13.5, 470, 470, "1:1")]


def frame_dims(t):
    w, h = FORMATS[0][1], FORMATS[0][2]
    for (ta, wa, ha, _), (tb, wb, hb, _) in zip(FORMATS, FORMATS[1:]):
        k = seg(t, tb - 0.06, tb + 0.28, SNAP)
        if t >= tb - 0.06:
            w, h = lerp(wa, wb, k), lerp(ha, hb, k)
    return w, h


@film.layer(11.7, 14.2)
def formats(cv, t):
    w, h = frame_dims(t)
    to_chip = seg(t, 13.85, 14.2, curve(0.6, 0, 0.2, 1))
    draw_on = seg(t, 11.7, 12.1, GLIDE)
    ink = mixc(INK, PAPER, seg(t, 13.7, 14.0))
    if to_chip > 0:
        return
    cv.stroke(rrect(CX, CY - 20, w, h, 22), 6, ink, trim=(0, draw_on))
    # the mark lives inside the frame and re-fits every format
    ms = min(w, h) * 0.42 * seg(t, 12.0, 12.35, SNAP)
    for name, (x, y, c) in tile_centers(CX, CY - 20, ms).items():
        cv.fill(tile(name, x, y, c), {"TL": INK, "TR": AMBER, "BL": CORAL, "BR": LILAC}[name])
    # ratio label rolls to the new value on each change
    lab_y = CY - 20 + h / 2 + 70
    with cv.layer(matte=lambda c: c.fill(rect(CX - 200, lab_y - 60, 400, 80), "#fff")):
        for idx, (ta, _, _, label) in enumerate(FORMATS):
            nxt = FORMATS[idx + 1][0] if idx + 1 < len(FORMATS) else 99
            inn = seg(t, ta - 0.05, ta + 0.3, SNAP) if idx else seg(t, 11.95, 12.3, SNAP)
            outk = seg(t, nxt - 0.05, nxt + 0.3, SNAP)
            if inn > 0 and outk < 1:
                cv.text(label, CX, lab_y + 60 * (1 - inn) - 60 * outk, 46, ink, weight=600, align="center")
    cap = seg(t, 12.1, 12.5, SNAP) * (1 - seg(t, 13.6, 13.85))
    cv.text("One composition. Every format.", CX, 170 + 20 * (1 - cap), 44, mixc(MUTE, INK, 0.3), weight=450,
            align="center", opacity=cap)


# ================================================================== 8. chips (13.85–15.5) & 9. convergence (15.3–16.0)
CHIPS = ["No browser", "No API key", "Renders on your machine"]


def chip_layout():
    ws = []
    for s in CHIPS:
        from burigma_motion.motion import typo
        ws.append(typo.advances(s, "sans", 40, 520)[-1] + 84)
    gap = 28
    total = sum(ws) + gap * 2
    x = CX - total / 2
    out = []
    for w in ws:
        out.append((x + w / 2, w))
        x += w + gap
    return out


CHIP_POS = chip_layout()
TARGET = {0: "TL", 1: "TR", 2: "BL"}


@film.layer(13.85, 16.1)
def chips(cv, t):
    conv = seg(t, 15.38, 16.0, ARRIVE)
    tiles = tile_centers(CX, CY, 300)
    for n, (s, (cx, w)) in enumerate(zip(CHIPS, CHIP_POS)):
        a = 13.85 + n * 0.5
        if n == 0:  # the format frame shrinks into the first chip
            k = seg(t, 13.85, 14.25, curve(0.6, 0, 0.2, 1))
            fw, fh = frame_dims(t)
            src = rrect(CX, CY - 20, fw, fh, 22)
            if k < 1:
                cv.stroke(morph_path(src, rrect(cx, CY, w, 92, 46), k, 160), 6, mixc(INK, PAPER, k))
                continue
        k = seg(t, a, a + 0.45, SNAP)
        if k <= 0:
            continue
        name = TARGET[n]
        tx, ty, tc = tiles[name]
        here = rrect(cx, CY + 40 * (1 - k), w * (0.7 + 0.3 * k), 92, 46)
        if conv > 0:
            shape = morph_path(here, tile(name, tx, ty, tc * 1.12), conv, 200)
        else:
            shape = here
        fill_col = mixc(INK, {"TL": PAPER, "TR": AMBER, "BL": CORAL}[name], max(conv, 1.0 if n == 2 else 0.0))
        cv.fill(shape, fill_col if (n == 2 or conv > 0) else "#141621", opacity=min(1, k * 1.5))
        if conv < 0.05 and n < 2:
            cv.stroke(shape, 2.5, PAPER, opacity=0.75 * k)
        tk = 1 - seg(t, 15.28, 15.45)
        if tk > 0:
            cv.text(s, cx, CY + 14 + 40 * (1 - k), 40, INK if n == 2 else PAPER, weight=520, align="center",
                    opacity=k * tk)
    # lilac particles spiral in and become the fourth tile
    if t >= 14.6:
        name = "BR"
        tx, ty, tc = tiles[name]
        for p in range(14):
            ang = p * 2.39996 + t * 1.6
            rad = lerp(420 + p * 22, 0, conv)
            x = tx + math.cos(ang) * rad
            y = ty + math.sin(ang) * rad * 0.55
            a = seg(t, 14.6 + p * 0.04, 14.9 + p * 0.04)
            cv.fill(circle(x, y, 6 + 2 * (p % 3)), LILAC, opacity=a * (1 - seg(t, 15.85, 16.0)))
        if conv > 0.45:
            g = seg(t, 15.7, 16.0, SETTLE)
            cv.fill(tile(name, tx, ty, tc * 1.12 * g), LILAC)


# ================================================================== 10–11. logo lock-up and close (16.0–22)
# The tiles flash into the official BURIGMA logo, which slides left as the wordmark emerges beside it.
# To close on your own brand, point LOGO_FILE at your logo and adjust LOGO_CENTER / LOGO_BOX to its artwork.
LOGO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "media", "logo.png")
LOGO_CENTER = (605.0, 635.5)     # centre of the B inside the logo image (px)
LOGO_BOX = 689.0                 # height of the B inside the logo image (px)
LOGO_ASPECT = 1.09               # width / height of the B
LOGO_FEATHER = (450.0, 600.0)    # the logo's own black ground dissolves into the background between these radii
LOGO_RED = "#E0352F"             # the play triangle / glow of the logo
SILVER = "#E8E9EC"               # the brushed metal of the logo
BG_LOGO = Radial((960, 540), 1250, [(0, "#0D0D0F"), (1, "#050506")])   # matches the logo's own black ground


def _logo_layers(path):
    """The logo unchanged with a soft edge (its black ground fades into the scene) and a matte of its metal
    and red parts for the sheen. Returns them with the image width per pixel of B height."""
    rgb = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
    cx, cy = LOGO_CENTER
    r1 = LOGO_FEATHER[1]
    box = (int(cx - r1), int(cy - r1), int(cx + r1), int(cy + r1))
    yy, xx = np.mgrid[box[1]:box[3], box[0]:box[2]]
    k = np.clip((r1 - np.hypot(xx + 0.5 - cx, yy + 0.5 - cy)) / (r1 - LOGO_FEATHER[0]), 0, 1)
    k = k * k * (3 - 2 * k)
    rgb = rgb[box[1]:box[3], box[0]:box[2]]
    # keep the mark and its dark faces (everything within ~40 px of metal or glow), let the textured ground go
    near = Image.fromarray(((rgb.max(-1) > 0.25) * 255).astype(np.uint8)).reduce(4)
    near = near.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(8))
    near = np.asarray(near.resize((rgb.shape[1], rgb.shape[0]), Image.Resampling.BILINEAR), np.float32) / 255
    k = k * np.clip(near * 1.6, 0, 1)
    logo = Image.fromarray(np.dstack([rgb * 255, k * 255]).round().astype(np.uint8), "RGBA")
    ink = np.clip((rgb.max(-1) - 0.30) / 0.20, 0, 1) * k
    matte = Image.fromarray(np.dstack([np.full(ink.shape + (3,), 255.0), ink * 255]).round().astype(np.uint8),
                            "RGBA")
    return logo, matte, 2 * r1 / LOGO_BOX


LOGO, LOGO_MATTE, LOGO_SCALE = _logo_layers(LOGO_FILE)


def draw_logo(cv, x, y, h, opacity=1.0):
    """The logo with its B centred on (x, y) and `h` px tall."""
    cv.image(LOGO, x, y, w=LOGO_SCALE * h, opacity=opacity)


def wordmark_geom():
    from burigma_motion.motion import typo
    a = typo.advances("BURIGMA", "sans", 104, 760, 10)[-1]
    sp = 34
    b = typo.advances("Motion", "sans", 104, 340, -10)[-1]
    gap = 72
    total = MARK_H * LOGO_ASPECT + gap + a + sp + b
    mx = CX - total / 2 + MARK_H * LOGO_ASPECT / 2
    tx = mx + MARK_H * LOGO_ASPECT / 2 + gap
    return mx, tx, a, sp


LOCK_H = 330                     # B height when the logo resolves in the centre
MARK_H = 236                     # B height in the lock-up: the wordmark's cap height is ~1/3 of it, centred on it
MX, TX, WA, WSP = wordmark_geom()


@film.layer(15.7, 22.0, z=-5)
def logo_ground(cv, t):
    """The scene settles onto the logo's own black ground as the tiles lock."""
    cv.fill(rect(0, 0, 1920, 1080), BG_LOGO, opacity=seg(t, 15.7, 16.15, GLIDE))


@film.layer(15.95, 22.0)
def lockup(cv, t):
    lock = 16.0
    slide = seg(t, 16.55, 17.25, GLIDE)
    bump = 1 + 0.06 * damped(t, lock, 1.8, 5.5)
    h = lerp(LOCK_H * bump, MARK_H, slide)
    mx = lerp(CX, MX, slide)
    fade_end = 1 - seg(t, 21.55, 21.99, GLIDE)
    # the four tiles flash into the logo
    swap = seg(t, lock, lock + 0.32, SNAP)
    if swap < 1:
        for name, (x, y, c) in tile_centers(CX, CY, 300).items():
            cv.fill(tile(name, x, y, c * 1.12 * (1 - 0.35 * swap)),
                    {"TL": PAPER, "TR": AMBER, "BL": CORAL, "BR": LILAC}[name], opacity=1 - swap)
    # flash ring on the lock
    rk = seg(t, lock, lock + 0.7, curve(0.1, 0.6, 0.3, 1))
    if 0 < rk < 1:
        cv.stroke(circle(CX, CY, lerp(170, 720, rk)), lerp(10, 1, rk), SILVER, opacity=(1 - rk) * 0.8)
        glow(cv, CX, CY, 700, LOGO_RED, (1 - rk) * 0.9)
    breathe = seg(t, 18.4, 19.0)
    if swap > 0:
        with cv.layer(glow=(26, 0.35 * (1 - seg(t, lock, lock + 0.6))), opacity=fade_end * swap):
            draw_logo(cv, mx, CY + 3 * math.sin(t * 1.3) * breathe, h * lerp(0.88, 1.0, swap))
    # wordmark emerges from behind the mark
    show = seg(t, 16.75, 17.45, SNAP)
    if show > 0:
        edge = mx + h * LOGO_ASPECT / 2 + 20

        def matte(c):
            c.fill(rect(edge, 300, 1920, 480), "#fff")
        with cv.layer(matte=matte, opacity=fade_end):
            off = -260 * (1 - show)
            cv.text("BURIGMA", TX + off, CY + 38, 104, SILVER, weight=760, tracking=10,
                    fx=lambda i, g: {"dx": -40 * (1 - seg(t, 16.75 + i * 0.03, 17.35 + i * 0.03, SNAP))})
            cv.text("Motion", TX + WA + WSP + off * 1.25, CY + 38, 104, SILVER, weight=340, tracking=-10,
                    fx=lambda i, g: {"weight": 340 + 120 * damped(t, 17.25 + i * 0.03, 1.4, 4)})
    # tagline
    words = "Directed in code. Rendered on your machine.".split(" ")
    x = CX - cv.text(" ".join(words), CX, 0, 38, MUTE, weight=420, align="center", measure_only=True).width / 2
    for n, wd in enumerate(words):
        a = 17.35 + n * 0.07
        k = seg(t, a, a + 0.5, SNAP)
        r = cv.text(wd + " ", x, 750, 38, MUTE, weight=420, measure_only=True)
        cv.text(wd, x, 750 + 26 * (1 - k), 38, LOGO_RED if n in (2, 5) else MUTE, weight=420, opacity=k * fade_end)
        x += r.width
    # sheen across the lock-up
    sk = seg(t, 19.1, 20.1, GLIDE)
    if 0 < sk < 1:
        sx = lerp(300, 1700, sk)

        def sheen_matte(c):
            c.image(LOGO_MATTE, mx, CY, w=LOGO_SCALE * h)
            c.text("BURIGMA", TX, CY + 38, 104, "#fff", weight=760, tracking=10)
            c.text("Motion", TX + WA + WSP, CY + 38, 104, "#fff", weight=340, tracking=-10)
        with cv.layer(matte=sheen_matte, blend="add", opacity=0.55):
            cv.fill(rect(sx - 120, 200, 240, 700), Linear((sx - 120, 0), (sx + 120, 0),
                                                         [(0, "#000000"), (0.5, "#FFFFFF"), (1, "#000000")]))


# ================================================================== sound
score = Score(bpm=120, duration=22.0, root="D", seed=11)
score.section(0, 2, "intro").section(2, 14, "groove").section(14, 16, "build").section(16, 22, "outro")
score.hit(16.0, 1.0)
# effects are auto-balanced against the music at their moment (see Score.SFX_LEVEL); `level` trims in dB
for t_, kind, lvl, p0, p1 in [
    (0.02, "whoosh", -2, -0.8, 0.0), (0.42, "pop", -1, 0.0, None), (0.95, "swish", -4, 0.0, None),
    (1.86, "whoosh", 0, 0.6, -0.2), (3.0, "tick", 0, 0.2, None), (4.3, "type", 0, 0.1, None),
    (5.45, "swish", 0, 0.3, 0.0), (6.5, "pop", -1, 0.0, None), (7.5, "pop", -1, 0.0, None),
    (9.58, "whoosh", 0, 0.0, 0.7), (9.85, "swish", -1, -0.3, 0.3), (12.5, "click", 0, -0.2, None),
    (13.5, "click", 0, 0.2, None), (14.35, "tick", 0, -0.3, None), (14.85, "tick", 0, 0.3, None),
    (16.0, "riser", 0, 0.0, None), (17.35, "chime", 0, 0.2, None), (19.1, "swish", -4, -0.6, 0.6),
]:
    score.sfx(t_, kind, pan=p0, pan_to=p1, level=lvl)
film.score = score

