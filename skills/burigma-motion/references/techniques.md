# Technique recipes (film mode)

Building blocks, not templates: combine and restyle them for each brief. Every snippet runs inside a layer
function `def scene(cv, t):` after `from burigma_motion.motion import *`. Full examples:
`examples/showcase/film.py` (vertical, 34 s) and `examples/promo/film.py` (16:9, 22 s).

## Type with weight: gravity, bounce, squash & stretch

```python
def fx(i, g):
    lift, v, hit = drop(t, 0.5 + i * 0.25 - 0.76, 1500, g=5200, restitution=0.38)   # lands at 0.5 + i/4
    sx, sy = squash(v, None if hit is None else t - hit)
    return {"dy": -lift, "sx": sx, "sy": sy, "pivot": "baseline"}                     # squash on the floor
cv.text("BURIGMA", 540, 1080, 200, "#14161F", weight=700, align="center", fx=fx)
```
Land letters on beat subdivisions (`Beat(120)`), put a `pop`/`tick` SFX on the first and last landing.

## Collisions

```python
hit = impulse(t, 2.05, 1.0, 2.2, 5.5)          # ringing response after a contact at 2.05 s
e["dx"], e["rot"] = -38 * hit, -14 * hit        # the struck letter recoils and wobbles back
```

## Letters that become other letters (metamorphosis)

```python
x = lerp(x_from, x_to, k_move)                                   # travel while morphing so the shapes overlap
cv.metamorph(lambda c: c.text("B", x, 1080, 200, "#fff", weight=640, align="center"),
             lambda c: c.text("M", x, 1080, 230, "#fff", weight=760, align="center"),
             k, 30, "#FF5A36")
```
Works for any two drawings (logo → icon, shape → word). Stagger pairs by ~0.09 s for a wave.

## Organic matter: blobs, goo, splashes, particles, texture

```python
cv.goo(lambda c: [c.fill(blob(x, y, r, t, seed=s), "#fff") for x, y, r, s in BLOBS], 26, "#9B8CFF")  # metaballs
body, (xs, ys, rs) = splash(540, 1100, 900, (t - t_hit) / 0.55, seed=12)                          # paint splash
cv.fill(body, "#0E1017"); cv.dots(xs, ys, rs, "#0E1017")
p = Particles(300, seed=1, origin=(540, 1600), speed=(300, 900), angle=(-160, -20), gravity=1400, t0=2.0)
xs, ys, rs, a = p.at(t); cv.dots(xs, ys, rs, "#FFB23E", alphas=a)
paper = Texture("#F4F0E7", "#E4DCCB", scale=4, contrast=0.15, fibers=0.18)   # use as a fill or background
```
`flow_points` gives drifting ambient particles; `sample_inside(path, n)` gives targets to assemble a shape.

## Perspective camera and product UI

```python
cam = Persp(rx=12, ry=-18 + 10 * math.sin(t * 0.6), center=(540, 1000), focal=1700, dolly=1 + 3 * k_push)
with cv.layer(warp=cam):        # any flat drawing — UI, cards, type — is projected in 3D
    draw_ui(cv, t)
x, y = cam.apply([[540, 1700]])[0]   # where a UI point lands on screen (pointer targets, particles)
```
Dolly into a UI region (`dolly` ↑ + `pan`) to turn a preview pane into the next full-screen scene.

## 3D solids

```python
mesh = extrude(tile("TR", 0, 0, 260), depth=110, center=(0, 0))      # any 2D path → prism
draw_mesh(cv, mesh, pos=(540, 960, 0), rot=(20, t * 70, 0), focal=1500,
          colors={"front": "#FFB23E", "back": "#FFB23E", "side": "#C98420"})
```
Draw several meshes far-to-near. Flatten by swapping to a 2-px extrusion before cutting back to 2D.

## Masks, mattes and seamless joins

```python
with cv.layer(matte=lambda c: c.fill(circle(540, 960, 600 * k), "#fff")):   # circle reveal
    draw_next_scene(cv, t)
with cv.layer(matte=lambda c: c.fill(rect(0, 0, 1080, 1100), "#fff")):      # rise out of a line
    cv.text(...)
```
Join scenes by passing one element through the cut: a letter inflates into a blob that becomes the next
background; a drop falls and splashes into the next colour; a camera dolly enters a preview window.

## Music sync

```python
B = Beat(120)                                  # B(4) = beat 4, B.bar(2) = bar 2
score = Score(bpm=120, duration=34)
score.section(0, 4, "intro").section(4, 26, "groove").section(26, 30, "build").section(30, 34, "outro")
score.hit(30.0)                                # impact + sub + chord on the lock-up
score.sfx(2.05, "click", pan=0.1)              # auto-balanced under the music
```
Put scene changes on bar lines, accents on beats, landings on eighths; use `damped(t, beat_time, …)` to pulse.

## Vertical (9:16) composition

Stack, do not shrink: one big word per line, centre of mass slightly above the middle (y ≈ 900–1100 of 1920),
keep text inside x 60–1020 and y 220–1500 when the video goes to Reels/Shorts, use the height for falls, drops,
splashes and dolly moves. Redesign each scene for the frame instead of cropping a 16:9 composition.
