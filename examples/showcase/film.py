"""BURIGMA Motion — V2 showcase, vertical. 34 s, 1080×1920, 60 fps, no voiceover.

Nine passages, each with its own ground, palette and technique, joined by continuous
transformations rather than cuts:

  0–4    DROP        paper texture · letters fall with gravity, bounce, squash, collide
  4–7    METAMORPH   letters melt into new letters (field morph) · the O inflates into a blob
  7–11   ORGANIC     coral · metaballs, drifting particles · a drop falls and splashes into ink
  11–16  PRODUCT     ink · the Studio UI in a moving perspective camera · render · dolly into preview
  16–20  TYPE WALL   lilac · marquee rows, beat-synced stretch, letters colliding
  20–24  DEPTH       night gradient · extruded 3D tiles orbit and assemble · flatten to 2D
  24–28  FORMATS     amber texture · a 3D carousel of format cards with masked reveals
  28–30  PARTICLES   ink · hundreds of particles burst, swirl and become the official BURIGMA logo
  30–34  LOCK-UP     the wordmark drops and bounces into place · tagline · sheen

Render:  burigma-motion film examples/showcase/film.py [--frames …] [--preview]
"""

import math
import os

import numpy as np
from PIL import Image, ImageFilter

from burigma_motion.brandmark import PALETTE, tile, tile_centers
from burigma_motion.motion import (GLIDE, PUSH, SETTLE, SNAP, Film, Linear, Mat, Path, Persp, Radial, Score, Texture,
                                   blob, circle, curve, damped, draw_mesh, drop, extrude, flow_points, impulse, lerp,
                                   line, mixc, out_back, rect, rrect, sample_inside, seg, splash, squash, typo)

INK, PAPER, CORAL, AMBER, LILAC, MUTE = (PALETTE[k] for k in ("ink", "paper", "coral", "amber", "lilac", "mute"))
W, H = 1080, 1920
CX, CY = W / 2, H / 2
TILE_COL = {"TL": PAPER, "TR": AMBER, "BL": CORAL, "BR": LILAC}

T_PAPER = Texture("#F4F0E7", "#E4DCCB", scale=4, contrast=0.15, fibers=0.18, seed=3)
T_CORAL = Texture("#FF5A36", "#F0472A", scale=3, contrast=0.25, seed=5)
T_AMBER = Texture("#FFB23E", "#F5A02A", scale=4, contrast=0.2, fibers=0.12, seed=9)
G_INK = Radial((540, 820), 1500, [(0, "#191C2A"), (0.6, "#0E1017"), (1, "#07080C")])
G_LILAC = Linear((0, 0), (0, 1920), [(0, "#A595FF"), (1, "#8270F2")])
G_NIGHT = Radial((540, 900), 1400, [(0, "#2A2550"), (0.55, "#141530"), (1, "#08080F")])
G_LOGO = Radial((540, 700), 1500, [(0, "#0D0D0F"), (1, "#050506")])   # matches the logo's own black ground


def background(t):
    if t < 6.85:
        return T_PAPER
    if t < 10.75:
        return T_CORAL
    if t < 16.0:
        return G_INK
    if t < 19.9:
        return G_LILAC
    if t < 24.0:
        return G_NIGHT
    if t < 28.0:
        return T_AMBER
    return G_LOGO


def blur_windows(t):
    for a, b in ((0.3, 2.6), (6.3, 7.0), (10.1, 10.8), (15.4, 16.1), (19.5, 20.1), (27.8, 30.1), (30.3, 31.5)):
        if a <= t <= b:
            return 3
    return 1


film = Film(W, H, fps=60, duration=34.0, background=background, title="burigma-showcase-v2-vertical",
            motion_blur=blur_windows, shutter=0.5, grain=0.02, vignette=0.18)


def glow(cv, x, y, r, col, k=1.0):
    if k > 0.01:
        cv.fill(circle(x, y, r), Radial((x, y), r, [(0, mixc("#000000", col, 0.35 * k)), (1, "#000000")]), blend="add")


# ===================================================================== 1. DROP (0–4.2)
WORD = "BURIGMA"
FLOOR = 1080
LAND = [0.55 + i * 0.25 for i in range(7)]            # every letter lands on an eighth note (120 BPM)
HIT_M = LAND[6] + 0.02                               # A lands hard and knocks M


def drop_fx(t):
    def fx(i, g):
        start = LAND[i] - math.sqrt(2 * (1500 + i * 60) / 5200)
        lift, v, hit = drop(t, start, 1500 + i * 60, g=5200, restitution=0.38)
        sx, sy = squash(v, None if hit is None else t - hit, impact_speed=1.0 if i != 6 else 1.5)
        e = {"dy": -lift, "sx": sx, "sy": sy, "pivot": "baseline", "weight": 820 if i in (0, 6) else 640}
        if i == 5:   # M is knocked sideways by A and wobbles back
            e["dx"] = -38 * impulse(t, HIT_M, 1.0, 2.2, 5.5)
            e["rot"] = -14 * impulse(t, HIT_M, 1.0, 2.2, 5.5)
        if i == 6:
            e["paint"] = CORAL
        # 3.0–3.6 every letter stretches up like rubber, then snaps back on the beat
        st = seg(t, 3.0 + i * 0.03, 3.35 + i * 0.03, GLIDE) * (1 - seg(t, 3.45 + i * 0.03, 3.6 + i * 0.03, PUSH))
        e["sy"] *= 1 + 0.9 * st
        e["sx"] *= 1 - 0.25 * st
        if t > 3.55:
            e["sy"] *= 1 - 0.25 * damped(t, 3.6 + i * 0.03, 3.0, 8.0)
        return e
    return fx


@film.layer(0, 4.35)
def scene_drop(cv, t):
    cv.fill(rect(150, FLOOR + 12, 780 * seg(t, 0.1, 0.6, SNAP), 3), INK, opacity=0.25 * (1 - seg(t, 3.9, 4.2)))
    cv.text(WORD, CX, FLOOR, 200, INK, weight=640, align="center", tracking=-20, fx=drop_fx(t))
    sub = seg(t, 2.6, 3.0, SNAP) * (1 - seg(t, 3.7, 3.95, PUSH))
    cv.text("Letters with weight.", CX, FLOOR + 140 + 20 * (1 - sub), 46, MUTE, weight=450, align="center", opacity=sub)


# ===================================================================== 2. METAMORPH (4.0–7.1)
SRC = "BURIGMA"
DST = "MOTION"
PAIRS = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5)]      # A (6) falls away


def glyph_pos(text, size, weight, tracking=-20):
    run = typo.advances(text, "sans", size, weight, tracking)
    left = CX - run[-1] / 2
    return [left + (run[i] + run[i + 1]) / 2 for i in range(len(text))]


SRC_X = glyph_pos(SRC, 200, 640)
DST_X = glyph_pos(DST, 230, 760)


@film.layer(4.2, 7.2)
def scene_morph(cv, t):
    col = mixc(INK, CORAL, seg(t, 4.3, 5.2))
    for n, (a, b) in enumerate(PAIRS):
        k = seg(t, 4.25 + n * 0.09, 4.95 + n * 0.09, GLIDE)
        hop = 0.0
        for bt in (5.5, 6.0):
            hop += 70 * max(0.0, math.sin(math.pi * min(1, max(0, (t - bt - n * 0.04) / 0.32))))
        if n == 1 and t > 6.35:
            continue     # the O becomes the blob (drawn below)
        x = lerp(SRC_X[a], DST_X[b], seg(t, 4.2 + n * 0.09, 4.75 + n * 0.09, GLIDE))   # travel while morphing

        def da(c, a=a, x=x):
            c.text(SRC[a], x, FLOOR, 200, "#fff", weight=640, align="center")

        def db(c, b=b, hop=hop, x=x):
            c.text(DST[b], x, FLOOR - hop, 230, "#fff", weight=760, align="center")
        if k <= 0:
            cv.text(SRC[a], x, FLOOR, 200, col, weight=640, align="center")
        elif k >= 1:
            sy = 1 - 0.18 * damped(t, 5.5 + 0.32 + n * 0.04, 3, 8) - 0.18 * damped(t, 6.0 + 0.32 + n * 0.04, 3, 8)
            cv.text(DST[b], DST_X[b], FLOOR - hop, 230, col, weight=760, align="center",
                    fx=lambda i, g, sy=sy: {"sy": sy, "sx": 1 / max(0.6, sy) ** 0.5, "pivot": "baseline"})
        else:
            cv.metamorph(da, db, k, 30, col)
    # the A tips over and falls off the floor
    fall = seg(t, 4.25, 5.0, curve(0.5, 0, 1, 0.6))
    if fall < 1:
        cv.text("A", SRC_X[6] + 260 * fall, FLOOR + 900 * fall ** 2, 200, CORAL, weight=820, align="center",
                fx=lambda i, g: {"rot": 140 * fall})
    # the O inflates into an organic blob that floods the frame
    if t > 6.35:
        k = seg(t, 6.35, 7.0, curve(0.55, 0, 0.3, 1))
        r = lerp(95, 1250, k)
        cv.fill(blob(lerp(DST_X[1], CX, k), FLOOR - 82 + (CY - FLOOR + 82) * k, r, t * 3, seed=4, wobble=0.12 * (1 - k * 0.7)),
                T_CORAL)


# ===================================================================== 3. ORGANIC (6.9–11.0)
BLOBS = [(330, 560, 150, LILAC, 1), (790, 420, 120, INK, 2), (420, 1520, 170, AMBER, 3), (800, 1600, 110, LILAC, 4),
         (220, 1720, 90, INK, 5)]


@film.layer(6.9, 10.9)
def scene_organic(cv, t):
    gather = seg(t, 9.55, 10.05, curve(0.6, 0, 0.3, 1))
    xs, ys = flow_points(90, t, 21, (0, 0, W, H), swirl=1.2, speed=70)
    cv.dots(xs, ys, 3.2 + 2 * np.sin(np.arange(90) + t * 2), PAPER, opacity=0.55 * (1 - gather))

    # each colour is its own goo pass, so blobs of one colour merge; ink pass melts the word too
    for col in (LILAC, AMBER):
        cv.goo(lambda c, col=col: [c.fill(blob(lerp(bx + 60 * math.sin(t * 0.9 + j * 1.7), CX, gather),
                                               lerp(by + 80 * math.cos(t * 0.7 + j), 420, gather),
                                               br * seg(t, 7.0 + j * 0.12, 7.6 + j * 0.12, lambda x: out_back(x, 1.8))
                                               * lerp(1, 0.55, gather), t * 1.4, seed=sd), "#fff")
                                   for j, (bx, by, br, cc, sd) in enumerate(BLOBS) if cc == col
                                   and t > 7.0 + j * 0.12], 26, col, opacity=1 - gather)
    word = seg(t, 7.35, 7.9, SNAP) * (1 - seg(t, 9.4, 9.7, PUSH))

    def inkpass(c):
        for j, (bx, by, br, cc, sd) in enumerate(BLOBS):
            if cc != INK or t < 7.0 + j * 0.12:
                continue
            k = seg(t, 7.0 + j * 0.12, 7.6 + j * 0.12, lambda x: out_back(x, 1.8))
            x = lerp(bx + 60 * math.sin(t * 0.9 + j * 1.7), CX, gather)
            y = lerp(by + 80 * math.cos(t * 0.7 + j), 420, gather)
            c.fill(blob(x, y, br * k * lerp(1, 0.55, gather), t * 1.4, seed=sd), "#fff")
        if gather > 0:
            c.fill(blob(CX, 420, 200 * gather, t * 2, seed=9, wobble=0.1), "#fff")
        for n, w in enumerate(("SHAPES", "THAT", "BREATHE")):
            melt = seg(t, 9.1 + n * 0.06, 9.55 + n * 0.06, GLIDE)
            if melt > 0:   # letters melt into the blob pool once they start to move
                c.text(w, CX, 900 + n * 190, 190, "#fff", weight=860, align="center", tracking=-30,
                       fx=lambda i, g, melt=melt: {"dy": -480 * melt * (0.6 + 0.4 * math.sin(i * 2.1)),
                                                   "scale": 1 - 0.6 * melt})
    cv.goo(inkpass, 22, INK)
    for n, w in enumerate(("SHAPES", "THAT", "BREATHE")):
        if t < 9.1 + n * 0.06 and word > 0:
            k = seg(t, 7.35 + n * 0.12, 7.9 + n * 0.12, SNAP)
            cv.text(w, CX, 900 + n * 190 + 80 * (1 - k), 190, PAPER if n == 1 else INK, weight=860, align="center",
                    tracking=-30, opacity=k, fx=lambda i, g, k=k: {"sy": 1 + 0.3 * (1 - k), "pivot": "baseline",
                                                                   "weight": 860 - 300 * (1 - k)})
    # the gathered ink drop falls and splashes into the next ground
    if t > 10.0:
        lift, v, hit = drop(t, 10.0, 680, g=6000, restitution=0.0, bounces=0)
        if hit is None:
            sx, sy = squash(v, None)
            cv.fill(rrect(CX, 1100 - lift - 110 * sy, 220 * sx, 220 * sy, 110 * min(sx, sy)), INK)
        else:
            k = (t - hit) / 0.55
            body, (xs, ys, rs) = splash(CX, 1100, 900, k, seed=12)
            cv.fill(body, G_INK)
            cv.dots(xs, ys, rs * 1.6, INK)


# ===================================================================== 4. PRODUCT UI (10.6–16.1)
CODE = [("film", "", "= Film(1080, 1920, fps=60)"), ("@film", ".layer", "(0, 4)"), ("def", " drop", "(cv, t):"),
        ("  lift", ", v, hit", " = drop(t, 0.5, 900)"), ("  cv", ".metamorph", "(a, b, k)"), ("score", ".hit", "(30.0)")]
UI_W, UI_H = 900, 1520
UI_X, UI_Y = CX, 1000


def ui_camera(t):
    enter = seg(t, 10.85, 11.65, SNAP)
    dolly = seg(t, 15.35, 16.05, curve(0.7, 0, 0.3, 1))
    return Persp(rx=lerp(28, 9, enter) * (1 - dolly) + 4 * math.sin(t * 0.9) * (1 - dolly),
                 ry=lerp(-34, -12, enter) * (1 - dolly) + 10 * math.sin(t * 0.6) * (1 - dolly),
                 center=(UI_X, UI_Y), focal=1700, dolly=1 + 3.3 * dolly, z=0,
                 pan=(0, lerp(900, 0, enter) + lerp(0, 1150, dolly)))


def draw_ui(cv, t):
    x0, y0 = UI_X - UI_W / 2, UI_Y - UI_H / 2
    cv.fill(rrect(UI_X, UI_Y + 26, UI_W, UI_H, 52), "#05060A", opacity=0.6)
    cv.fill(rrect(UI_X, UI_Y, UI_W, UI_H, 52), "#12141D")
    cv.stroke(rrect(UI_X, UI_Y, UI_W, UI_H, 52), 2, "#2A2E3E")
    for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        cv.fill(circle(x0 + 52 + i * 34, y0 + 52, 10), c)
    cv.text("BURIGMA Motion Studio", UI_X, y0 + 64, 32, "#C9CCD8", weight=600, align="center")
    # preview pane: a tiny film playing in sync with the playhead
    pv = (UI_X, y0 + 340, UI_W - 70, 470)
    cv.fill(rrect(*pv, 28), LILAC)
    ph = ((t - 11.0) % 2.0) / 2.0
    k = 0.5 - 0.5 * math.cos(ph * 2 * math.pi)
    with cv.at(UI_X, y0 + 330, rot=k * 90):
        cv.fill(rrect(0, 0, 150 - 20 * k, 150 - 20 * k, lerp(18, 75, k)), CORAL)
    for n, (name, (tx, ty, tc)) in enumerate(tile_centers(UI_X + 230, y0 + 450, 90).items()):
        cv.fill(tile(name, tx, ty, tc), TILE_COL[name], opacity=0.9)
    # code editor with typed lines
    cy = y0 + 630
    cv.fill(rrect(UI_X, cy + 170, UI_W - 70, 370, 22), "#0B0C12")
    typed = (t - 11.4) * 32
    for i, (a, b, c_) in enumerate(CODE):
        line = a + b + c_
        n = int(max(0, min(len(line), typed - sum(len("".join(x)) for x in CODE[:i]))))
        if n <= 0:
            continue
        yy = cy + 40 + i * 54
        run = cv.text(line, x0 + 70, yy, 31, PAPER, family="mono", weight=500, measure_only=True)
        segs = [(0, len(a), "#FF7A59"), (len(a), len(a) + len(b), "#B4A8FF"), (len(a) + len(b), len(line), "#C9CCD8")]
        for s0, s1, colr in segs:
            s1 = min(s1, n)
            if s1 > s0:
                cv.text(line[s0:s1], run.glyphs[s0].x, yy, 31, colr, family="mono", weight=500)
    # timeline: three tracks with keyframes and a playhead on the beat
    ty0 = y0 + 1110
    for r in range(3):
        cv.fill(rrect(UI_X, ty0 + r * 46, UI_W - 70, 30, 10), "#1C1F2B")
        for kx in range(7):
            x = x0 + 80 + kx * 112 + r * 30
            on = (ph * (UI_W - 120) + x0 + 60) > x
            cv.fill(rrect(x, ty0 + r * 46, 16, 16, 3).transformed(Mat.around(x, ty0 + r * 46, Mat.rotate(45))),
                    AMBER if on else "#5A5F73")
    phx = x0 + 60 + ph * (UI_W - 120)
    cv.fill(rect(phx - 1.5, ty0 - 30, 3, 150), CORAL)
    # render button, click, progress
    bx, by = UI_X, y0 + UI_H - 80
    press = 1 - 0.08 * math.sin(math.pi * seg(t, 14.45, 14.65, GLIDE))
    prog = seg(t, 14.6, 15.3, curve(0.3, 0, 0.7, 1))
    with cv.at(bx, by, scale=press):
        cv.fill(rrect(0, 0, UI_W - 70, 84, 42), CORAL if prog < 1 else "#28C840")
        if prog > 0:
            cv.fill(rrect(-(UI_W - 70) / 2 + (UI_W - 70) * prog / 2, 0, (UI_W - 70) * prog, 84, 42), "#FF8A6B", opacity=0.6 * (prog < 1))
        label = "Render MP4" if prog <= 0 else ("Rendering " + f"{int(prog * 100)}%" if prog < 1 else "1080×1920 · 60 fps")
        cv.text(label, 0, 13, 36, INK, weight=650, align="center")


@film.layer(10.8, 16.1)
def scene_ui(cv, t):
    # faint dotted floor grid in perspective for depth
    cam = ui_camera(t)
    if t < 15.4:
        g = Persp(rx=62, ry=0, center=(CX, 1500), focal=1400)
        for j in range(-6, 7):
            p = g.apply(np.array([[CX + j * 140, 900], [CX + j * 140, 2100]]))
            cv.stroke(line(*p), 1.5, "#2A2E40",
                      opacity=seg(t, 11.0, 11.6))
    with cv.layer(warp=cam):
        draw_ui(cv, t)
    # pointer clicks the render button
    if 13.6 < t < 15.2:
        bx, by = cam.apply(np.array([[UI_X + 120, UI_Y + UI_H / 2 - 80]]))[0]
        k = seg(t, 13.7, 14.4, GLIDE)
        px, py = lerp(bx + 260, bx, k), lerp(by + 300, by, k)
        arrow = np.array([(0, 0), (0, 54), (14, 41), (25, 64), (35, 59), (24, 37), (42, 37)], float) + (px, py)
        cv.fill(Path().add(arrow), PAPER, opacity=1 - seg(t, 14.9, 15.15))
        cv.stroke(Path().add(arrow), 3, INK, opacity=1 - seg(t, 14.9, 15.15))
    cap = seg(t, 11.5, 11.9, SNAP) * (1 - seg(t, 15.1, 15.35))
    cv.text("Your agent writes the film.", CX, 160 + 20 * (1 - cap), 50, PAPER, weight=500, align="center", opacity=cap)


# ===================================================================== 5. TYPE WALL (15.95–20.1)
ROWS = [("MOVE MOVE MOVE MOVE", INK, 300, -1), ("BOUNCE  BOUNCE", PAPER, 860, 1), ("COLLIDE", INK, 760, 0),
        ("STRETCH STRETCH", PAPER, 380, -1), ("MORPH MORPH MORPH", INK, 700, 1), ("RENDER  RENDER", PAPER, 520, -1)]
ROW_Y0, ROW_GAP, ROW_SIZE = 470, 230, 210


@film.layer(15.95, 20.1)
def scene_wall(cv, t):
    lt = t - 16.0
    collapse = seg(t, 19.55, 20.0, curve(0.6, 0, 0.3, 1))
    for r, (txt, col, wt, dirn) in enumerate(ROWS):
        y = lerp(ROW_Y0 + r * ROW_GAP, CY + 60, collapse)
        enter = seg(t, 16.0 + r * 0.06, 16.5 + r * 0.06, SNAP)
        if dirn == 0:   # COLLIDE: two halves slide in and crash at the centre on 18.0
            run = typo.advances(txt, "sans", ROW_SIZE, wt, -30)
            left = CX - run[-1] / 2
            def fx(i, g):
                side = -1 if i < 3 else 1
                k = seg(t, 16.9, 18.0, curve(0.7, 0, 1, 1))
                off = side * (1 - k) * 900
                hit = impulse(t, 18.0, 1.0, 3.0, 6.0)
                return {"dx": off + side * 26 * hit, "sy": 1 - 0.25 * hit * (1 if 2 <= i <= 4 else 0.5),
                        "sx": 1 + 0.2 * hit, "pivot": "baseline", "rot": side * 8 * hit,
                        "paint": CORAL if 2 <= i <= 4 and t > 18.0 else col}
            cv.text(txt, left, y, ROW_SIZE, col, weight=wt, tracking=-30, fx=fx, opacity=1 - collapse * 0.3)
            continue
        speed = 260 + r * 40
        x = CX + dirn * (lt * speed - 260) + (1 - enter) * dirn * -700
        beat = sum(damped(t, 16.0 + 0.5 * b + r * 0.03, 2.5, 7.0) for b in range(8))
        cv.text(txt, x, y, ROW_SIZE, col, weight=wt + 120 * math.sin(lt * 3 + r), align="center", tracking=-30,
                fx=lambda i, g: {"sy": (1 + 0.22 * beat) * (1 - 0.95 * collapse), "pivot": "baseline",
                                 "sx": 1 / math.sqrt(1 + 0.22 * beat)})
    if collapse > 0:
        cv.fill(rect(0, CY + 40, W, 40 * collapse), INK, opacity=collapse)


# ===================================================================== 6. DEPTH (19.9–24.1)
MESHES = {n: extrude(tile(n, x, y, c), 110, center=(0, 0)) for n, (x, y, c) in tile_centers(0, 0, 520).items()}
FLAT = {n: extrude(tile(n, x, y, c), 2, center=(0, 0)) for n, (x, y, c) in tile_centers(0, 0, 520).items()}
SIDE = {"TL": "#B9B3A6", "TR": "#C98420", "BL": "#B83A20", "BR": "#6D5ED0"}


@film.layer(19.9, 23.98)
def scene_depth(cv, t):
    open_ = seg(t, 19.95, 20.4, SNAP)
    assemble = seg(t, 22.4, 23.3, curve(0.6, 0, 0.2, 1))
    flat = seg(t, 23.35, 23.85, GLIDE)
    glow(cv, CX, CY, 900, LILAC, 0.8 * open_)
    order = sorted(MESHES, key=lambda n: math.sin(t * 0.8 + "TL TR BL BR".split().index(n) * 1.57))
    for n in order:
        j = "TL TR BL BR".split().index(n)
        ang = t * 0.9 + j * math.pi / 2
        orbit = (math.cos(ang) * 260, math.sin(ang * 1.3) * 520, math.sin(ang) * 380)
        spin = (30 * math.sin(t + j) + 40 * j, t * 70 + j * 90, 15 * math.cos(t * 0.7 + j))
        pos = tuple(lerp(o, 0, assemble) for o in orbit)
        rot = tuple(lerp(s, a, assemble) for s, a in zip(spin, (lerp(18, 0, flat), lerp(-30, 0, flat), 0)))
        scl = open_ * lerp(0.85, 1.0, assemble)
        mesh = FLAT[n] if flat >= 0.98 else MESHES[n]
        draw_mesh(cv, mesh, pos=(CX + pos[0] * (1 - assemble), CY + pos[1] * (1 - assemble), pos[2]), rot=rot,
                  focal=1500, scale=scl, colors={"front": TILE_COL[n], "back": TILE_COL[n], "side": SIDE[n]})
    if flat > 0:   # hand over to exact flat 2D tiles so the colours carry into the next scene
        for n, (x, y, c) in tile_centers(CX, CY, 520 * 1.0).items():
            cv.fill(tile(n, x, y, c), TILE_COL[n], opacity=flat)
    cap = seg(t, 20.5, 20.9, SNAP) * (1 - seg(t, 22.2, 22.5))
    cv.text("Depth when it helps.", CX, 1620 + 20 * (1 - cap), 50, PAPER, weight=500, align="center", opacity=cap)


# ===================================================================== 7. FORMATS (23.9–28.1)
CARDS = [("9:16", 300, 533, CORAL), ("1:1", 420, 420, LILAC), ("4:5", 380, 475, INK), ("16:9", 520, 292, PAPER)]


@film.layer(23.9, 28.4)
def scene_formats(cv, t):
    # the flat mark from the depth scene drops into the first card
    join = seg(t, 23.95, 24.5, SNAP)
    intro = seg(t, 24.25, 24.8, SNAP)
    spin = seg(t, 24.8, 27.6, curve(0.45, 0, 0.35, 1)) * 360 - 90 * (1 - intro)
    if join < 1:   # amber opens from behind the mark (the night ground shrinks away as a ring)
        with cv.layer(matte=lambda c: c.fill(circle(CX, CY, 1300 * join), "#fff"), invert=True):
            cv.fill(rect(0, 0, W, H), G_NIGHT)
    burst = seg(t, 27.75, 28.25, PUSH)
    items = []
    for i, (lab, w, h, col) in enumerate(CARDS):
        a = math.radians(spin + i * 90)
        z = 420 * math.cos(a)
        x = 520 * math.sin(a)
        items.append((z, i, lab, w, h, col, x, a))
    items.sort(key=lambda it: it[0])          # far cards first
    for z, i, lab, w, h, col, x, a in items:
        cam = Persp(ry=-math.degrees(a), center=(CX + x * (1 + burst), CY - 60), focal=1600, z=z + 300 * burst)
        op = intro * (1 - burst)
        with cv.layer(warp=cam, opacity=op):
            cv.fill(rrect(CX + x * (1 + burst), CY - 60, w, h, 26), col)
            rv = 1.0 if (i == 0 and t > 24.7) else seg(t, 24.9 + i * 0.35, 25.5 + i * 0.35, SNAP)
            with cv.layer(matte=lambda c, rv=rv, x=x, w=w: c.fill(circle(CX + x * (1 + burst), CY - 60, w * 0.75 * rv), "#fff")):
                ms = min(w, h) * 0.45
                for name, (tx, ty, tc) in tile_centers(CX + x * (1 + burst), CY - 60, ms).items():
                    cv.fill(tile(name, tx, ty, tc), INK if (col != INK and name == "TL") else TILE_COL[name])
        if math.cos(a) > 0.92 and burst == 0:
            cv.text(lab, CX, CY + 330, 64, INK, weight=700, align="center", opacity=intro * (math.cos(a) - 0.92) / 0.08)
    if t < 24.7:   # the flat mark from the depth scene shrinks into the front card
        k = seg(t, 23.95, 24.65, GLIDE)
        for n, (x, y, c) in tile_centers(CX, lerp(CY, CY - 60, k), lerp(520, 135, k)).items():
            colr = TILE_COL[n]
            if n == "TR":                       # amber on amber would vanish: turn it to ink as the ground opens
                colr = mixc(AMBER, INK, seg(t, 23.95, 24.15))
            elif n == "TL":
                colr = mixc(PAPER, INK, seg(t, 24.3, 24.6))
            cv.fill(tile(n, x, y, c), colr)
    cap = seg(t, 24.4, 24.8, SNAP) * (1 - seg(t, 27.4, 27.7))
    cv.text("One film. Every format.", CX, 360 + 20 * (1 - cap), 58, INK, weight=600, align="center", opacity=cap)


# ===================================================================== 8. PARTICLES → LOGO (27.7–30.3)
# The brand closing uses the official BURIGMA logo (docs/media/logo.png, not covered by the MIT license).
# To close on your own brand, point LOGO_FILE at your logo and adjust LOGO_CENTER / LOGO_BOX to its artwork.
LOGO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "media", "logo.png")
LOGO_CENTER = (605.0, 635.5)     # centre of the B inside the logo image (px)
LOGO_BOX = 689.0                 # height of the B inside the logo image (px)
LOGO_FEATHER = (450.0, 600.0)    # the logo's own black ground dissolves into the background between these radii
LOGO_H = 440                     # on-screen height of the B (design px)
MARK_Y = 700                     # on-screen centre of the B
LOGO_RED = "#E0352F"             # the play triangle / glow of the logo
SILVER = "#E8E9EC"               # the brushed metal of the logo


def _logo_layers(path):
    """The logo unchanged, with a soft edge (its black ground fades into the scene), plus a matte of
    its metal and red parts for the shine sweep, and particle targets sampled from the artwork."""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im, np.float32) / 255
    cx, cy = LOGO_CENTER
    r1 = LOGO_FEATHER[1]
    box = (int(cx - r1), int(cy - r1), int(cx + r1), int(cy + r1))
    yy, xx = np.mgrid[box[1]:box[3], box[0]:box[2]]
    k = np.clip((r1 - np.hypot(xx + 0.5 - cx, yy + 0.5 - cy)) / (r1 - LOGO_FEATHER[0]), 0, 1)
    k = k * k * (3 - 2 * k)
    rgb = a[box[1]:box[3], box[0]:box[2]]
    # keep the mark and its dark faces (everything within ~40 px of metal or glow), let the textured ground go
    near = Image.fromarray(((rgb.max(-1) > 0.25) * 255).astype(np.uint8)).reduce(4)
    near = near.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(8))
    near = np.asarray(near.resize((rgb.shape[1], rgb.shape[0]), Image.Resampling.BILINEAR), np.float32) / 255
    k = k * np.clip(near * 1.6, 0, 1)
    logo = Image.fromarray(np.dstack([rgb * 255, k * 255]).round().astype(np.uint8), "RGBA")
    mx = rgb.max(-1)
    ink = np.clip((mx - 0.30) / 0.20, 0, 1) * k
    matte = Image.fromarray(np.dstack([np.full(mx.shape + (3,), 255.0), ink * 255]).round().astype(np.uint8), "RGBA")
    red = (rgb[..., 0] > 0.35) & (rgb[..., 0] > 1.8 * rgb[..., 1])
    metal = (mx > 0.45) & ~red
    sc = LOGO_H / LOGO_BOX
    r = np.random.default_rng(11)

    def pick(mask, n):
        ys, xs = np.nonzero(mask)
        i = r.choice(len(xs), n, replace=len(xs) < n)
        return np.stack([CX + (xs[i] + box[0] - cx) * sc, MARK_Y + (ys[i] + box[1] - cy) * sc], 1)
    targets = {"TL": pick(metal & (mx > 0.70), 90), "TR": pick(metal & (mx > 0.55) & (mx <= 0.70), 90),
               "BR": pick(metal & (mx <= 0.55), 90), "BL": pick(red, 90)}
    return logo, matte, targets, 2 * r1 * sc


LOGO, LOGO_MATTE, TARGETS, LOGO_W = _logo_layers(LOGO_FILE)
TARGET_COL = {"TL": "#EDEEF0", "TR": "#C3C5CA", "BR": "#9A9CA3", "BL": LOGO_RED}
P_START = np.random.default_rng(5).normal(0, 1, (360, 2)) * np.array([260, 320]) + np.array([CX, CY - 60])
P_VEL = np.random.default_rng(6).normal(0, 1, (360, 2)) * 900


def draw_logo(cv, scale=1.0, opacity=1.0, dy=0.0):
    cv.image(LOGO, CX, MARK_Y + dy, w=LOGO_W * scale, opacity=opacity)


@film.layer(27.7, 30.4)
def scene_particles(cv, t):
    form = seg(t, 28.7, 29.75, curve(0.55, 0, 0.15, 1))
    solid = seg(t, 29.55, 30.0, SETTLE)
    u = max(0.0, t - 27.75)
    k = (1 - math.exp(-2.6 * u)) / 2.6
    if solid > 0:                    # the logo resolves under the arriving particles
        draw_logo(cv, lerp(0.92, 1.0, solid), solid)
    for j, n in enumerate(("TL", "TR", "BL", "BR")):
        sl = slice(j * 90, j * 90 + 90)
        sx = P_START[sl, 0] + P_VEL[sl, 0] * k + np.sin(t * 2 + np.arange(90)) * 40
        sy = P_START[sl, 1] + P_VEL[sl, 1] * k + np.cos(t * 1.7 + np.arange(90)) * 40
        tx, ty = TARGETS[n][:, 0], TARGETS[n][:, 1]
        xs, ys = sx + (tx - sx) * form, sy + (ty - sy) * form
        cv.dots(xs, ys, 7 - 2 * form + 2 * np.sin(np.arange(90)), mixc(TILE_COL[n], TARGET_COL[n], form),
                opacity=1 - solid * 0.9)


# ===================================================================== 9. LOCK-UP (29.9–34)
LOCK = 30.0
WM = "BURIGMA"
WM_X = glyph_pos(WM, 150, 780, -10)
WM_BASE = 1180                   # wordmark baseline: one B-height below the logo, centred on it


@film.layer(29.9, 34.0)
def scene_lockup(cv, t):
    end = 1 - seg(t, 33.55, 33.98, GLIDE)
    rk = seg(t, LOCK, LOCK + 0.75, curve(0.1, 0.6, 0.3, 1))
    if 0 < rk < 1:
        cv.stroke(circle(CX, MARK_Y, lerp(200, 900, rk)), lerp(10, 1, rk), SILVER, opacity=(1 - rk) * 0.8)
        glow(cv, CX, MARK_Y, 800, LOGO_RED, (1 - rk))
    bump = 1 + 0.07 * damped(t, LOCK, 1.8, 5.5)
    breathe = seg(t, 31.5, 32.2)
    with cv.layer(glow=(30, 0.3 * (1 - seg(t, LOCK, LOCK + 0.6))), opacity=end):
        draw_logo(cv, bump, dy=4 * math.sin(t * 1.4) * breathe)
    base = WM_BASE

    def fx(i, g):   # the wordmark drops letter by letter, like the opening
        lift, v, hit = drop(t, 30.35 + i * 0.07, 260, g=6200, restitution=0.32)
        sx, sy = squash(v, None if hit is None else t - hit)
        return {"dy": -lift, "sx": sx, "sy": sy, "pivot": "baseline", "opacity": 1.0 if t > 30.35 + i * 0.07 else 0}
    cv.text(WM, CX, base, 150, SILVER, weight=780, align="center", tracking=-10, fx=fx, opacity=end)
    mo = seg(t, 31.2, 31.7, SNAP)
    cv.text("Motion", CX, base + 150 + 40 * (1 - mo), 120, SILVER, weight=330, align="center", tracking=-10,
            opacity=mo * end, fx=lambda i, g: {"weight": 330 + 200 * damped(t, 31.5 + i * 0.04, 1.6, 4)})
    words = "Design in code. Render anywhere.".split(" ")
    run = cv.text(" ".join(words), CX, 0, 44, MUTE, weight=450, align="center", measure_only=True)
    x = run.x0
    for n, wd in enumerate(words):
        k = seg(t, 31.9 + n * 0.08, 32.4 + n * 0.08, SNAP)
        r = cv.text(wd + " ", x, 0, 44, MUTE, weight=450, measure_only=True)
        cv.text(wd, x, base + 300 + 24 * (1 - k), 44, LOGO_RED if n in (2, 4) else MUTE, weight=450, opacity=k * end)
        x += r.width
    sk = seg(t, 32.6, 33.4, GLIDE)
    if 0 < sk < 1:
        sx = lerp(-200, 1300, sk)

        def matte(c):
            c.image(LOGO_MATTE, CX, MARK_Y, w=LOGO_W)
            c.text(WM, CX, base, 150, "#fff", weight=780, align="center", tracking=-10)
        with cv.layer(matte=matte, blend="add", opacity=0.5):
            cv.fill(rect(sx - 140, MARK_Y - 300, 280, base - MARK_Y + 360),
                    Linear((sx - 140, 0), (sx + 140, 0), [(0, "#000000"), (0.5, "#FFFFFF"), (1, "#000000")]))


# ===================================================================== sound
score = Score(bpm=120, duration=34.0, root="E", seed=23)
score.section(0, 4, "intro").section(4, 26, "groove").section(26, 30, "build").section(30, 34, "outro")
score.hit(LOCK, 1.0)
cues = [(LAND[0], "pop", 0, -0.4, None), (LAND[3], "tick", -2, 0.0, None), (LAND[6], "pop", 2, 0.3, None),
        (HIT_M, "click", 0, 0.1, None), (3.0, "swish", -3, 0, None), (4.25, "whoosh", -2, -0.3, 0.3),
        (4.7, "whoosh", -4, 0.6, 1.0), (6.35, "riser", -4, 0, None), (7.0, "pop", -1, 0, None),
        (9.5, "swish", -2, 0.3, -0.3), (10.0, "whoosh", -1, 0, None), (10.11, "pop", 3, 0, None),
        (11.0, "whoosh", -2, 0.5, -0.2), (11.4, "type", 0, 0.2, None), (14.5, "click", 2, 0.3, None),
        (15.3, "chime", -2, 0, None), (15.4, "whoosh", 0, 0, None), (16.0, "swish", -2, -0.5, 0.5),
        (18.0, "pop", 3, 0, None), (19.55, "whoosh", -2, 0.4, -0.4), (20.0, "swish", -3, 0, None),
        (22.4, "whoosh", -3, -0.4, 0.2), (24.0, "tick", 0, 0, None), (27.75, "whoosh", 1, 0, None),
        (32.0, "chime", -2, 0.2, None), (32.6, "swish", -6, -0.6, 0.6)]
for t_, kind, lvl, p0, p1 in cues:
    score.sfx(t_, kind, pan=p0, pan_to=p1, level=lvl)
film.score = score
