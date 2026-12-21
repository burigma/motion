# Film API (V2)

Films are Python files. You compose; the engine rasterizes vector shapes and type with supersampling, composites
in premultiplied float, adds motion blur, grain and vignette, renders in parallel and scores the film — all locally.
A voiceover is optional; most films have none.

```python
from burigma_motion.motion import *

film = Film(1920, 1080, fps=60, duration=12, background="#0C0D12", title="my-film",
            motion_blur=lambda t: 3 if 2.0 < t < 2.6 else 1, grain=0.02, vignette=0.2)

@film.layer(0, 4)                 # called while 0 <= t < 4 (t = absolute seconds)
def opening(cv, t):
    k = seg(t, 0.2, 0.9, SNAP)    # eased 0..1
    with cv.at(960, 540, rot=90 * k, scale=0.6 + 0.4 * k):
        cv.fill(morph_path(rrect(0, 0, 300, 300, 30), circle(0, 0, 170), k), "#FF5A36")
    cv.text("Hello", 960, 860, 96, "#F3EFE6", weight=500, align="center",
            fx=lambda i, g: {"dy": 80 * (1 - seg(t, 0.3 + i * 0.04, 0.9 + i * 0.04))})

s = Score(bpm=120, duration=12, root="D")
s.section(0, 2, "intro").section(2, 10, "groove").section(10, 12, "outro")
s.hit(8.0)                        # impact + sub drop + chord on a key moment
s.sfx(2.0, "whoosh", pan=-0.6, pan_to=0.6)   # auto-balanced against the music
film.score = s
```

```sh
burigma-motion film my-film.py --frames 0.5,2,6      # contact sheet PNG — check before rendering
burigma-motion film my-film.py --preview             # half size, 30 fps
burigma-motion film my-film.py                       # final MP4 in ./out
burigma-motion film my-film.py --from 6 --to 9       # one passage
```

## Canvas

| Call | Purpose |
|---|---|
| `cv.fill(path, paint, opacity=1, blend="normal")` | fill a vector path (`blend`: normal, add, screen, erase) |
| `cv.stroke(path, width, paint, trim=(a, b))` | stroke with round caps; `trim` draws a path on |
| `cv.text(s, x, baseline, size, paint, weight=, align=, tracking=, fx=)` | one line of type; returns a `TextRun` (glyph x positions, `span(a, b)`, width). `fx(i, glyph)` returns per-glyph `dx, dy, scale, rot, opacity, weight, paint` |
| `cv.text(..., measure_only=True)` | layout without drawing |
| `with cv.at(x, y, scale=, rot=, pivot=)` / `cv.push(Mat)` | transforms (nest freely) |
| `with cv.layer(opacity=, blend=, matte=fn, invert=, blur=, glow=(r, k))` | offscreen layer; `matte(c)` draws a track matte whose alpha masks the layer |

Paints: a hex color, `Linear(p0, p1, stops)` or `Radial(center, radius, stops)`.
Variable fonts: `weight` animates continuously (Inter: `burigma-motion fonts --install inter`).

## Geometry

`rect, rrect(cx, cy, w, h, r, corners=), circle, ellipse, half_disc, polygon, star, ring, line, bezier` →
`Path`. `morph(a, b, k)` / `morph_path` interpolate any two closed shapes (start point and orientation matched).
`trim`, `point_at`, `resample`, `length` for paths that travel or draw on. `Mat.translate/scale/rotate/skew/around`.

## Timing

`seg(t, a, b, curve)`, `keys(t, [(t0, v0), (t1, v1, curve), …])`, `damped(t, start, freq, decay)` (ringing
offset for overshoot/bumps), `stagger(i, n, span)`, `window(t, a, b)`, `Beat(bpm)` (`B(4)` → beat 4,
`B.bar(2)`), and curves `SNAP` (decisive start, long settle), `GLIDE` (travel), `PUSH` (accelerate away),
`SETTLE` (fast arrival) or `curve(x1, y1, x2, y2)` for any cubic-bezier.

## Physics

`drop(t, t0, height, g, restitution)` → (lift, velocity, last impact) for gravity falls with bounces;
`squash(velocity, impact_age)` → (sx, sy) squash & stretch; `impulse(t, t_hit, amount)` collision recoil;
`ballistic(t, t0, x, y, vx, vy, g)` projectiles. Glyph effects accept `sx`, `sy` and `pivot="baseline"`.

## Fields and organic effects

| Call | Purpose |
|---|---|
| `cv.goo(draw, radius, paint)` | metaball / gooey merge of everything `draw(c)` paints |
| `cv.metamorph(draw_a, draw_b, k, radius, paint, travel=False)` | signed-distance morph between any two drawings (letter → letter, logo → icon); shapes should overlap, or pass `travel=True` |
| `blob(cx, cy, r, t, seed)` | living organic shape |
| `splash(cx, cy, r, k, seed)` | paint splash body + droplets |
| `Particles(...).at(t)` / `cv.dots(xs, ys, rs, paint, alphas=)` | deterministic particle systems, batched drawing |
| `flow_points`, `sample_inside` | ambient drift; targets inside a shape |
| `Texture(c0, c1, scale, contrast, fibers)` | procedural paper / stone / ink-wash paint (fills and backgrounds) |

## Camera and 3D

`Persp(rx, ry, rz, center, focal, dolly, pan, z)` — use as `cv.layer(warp=cam)` to project any flat drawing
(UI, cards, type) in perspective, or `cam.apply(points)` / `cam.path(path)`. `extrude(path, depth)` +
`draw_mesh(cv, mesh, pos, rot, focal, colors)` render flat-shaded solids. Recipes:
[skills/burigma-motion/references/techniques.md](../skills/burigma-motion/references/techniques.md).

## Your brand and images

Films are not tied to the BURIGMA look. Load your own brand kit and assets:

```python
import os
from burigma_motion.motion import *

HERE = os.path.dirname(os.path.abspath(__file__))          # the film's folder, whatever the working directory
B = load_brand(os.path.join(HERE, "brand.json"))   # colors, fonts, logo; paths inside resolve next to brand.json
ACCENT, INK = B["colors"]["accent"], B["colors"]["ink"]
DISPLAY = B["fonts"]["display"] or "sans"   # a .ttf/.otf path works as `family=`

@film.layer(0, 4)
def outro(cv, t):
    k = seg(t, 0.5, 1.1, SNAP)
    with cv.at(960, 470, scale=0.9 + 0.1 * k):
        cv.image(B["logo"], 0, 0, h=220, opacity=k)            # PNG/JPG/WebP, transparency kept
    cv.text("Ships today", 960, 800, 96, INK, family=DISPLAY, align="center", opacity=k)
```

`cv.image(src, x, y, w=None, h=None, anchor="center"|"topleft", opacity=1)` places a raster image in design
space (give `w` or `h` to keep the aspect ratio). It follows `cv.at` transforms, and works in layers, mattes
and `layer(warp=Persp(...))`, so a screenshot can tilt in perspective. Files are cached per path.
`burigma-motion brand logo.png --name "Acme"` derives a starter `brand.json` palette from a logo. Use only
images, fonts and footage you have the rights to; keep client material outside this repository.

## Four-tile motif

The example films build shapes from a four-tile motif (two squares, two D-bowls). It is a design motif, not
the official BURIGMA logo (`docs/media/logo.png`), which both example films close on (`LOGO_FILE` swaps it for
yours). `burigma_motion.brandmark`: `mark(cx, cy, size)`, `tile(name, x, y, c)`, `tile_centers(cx, cy, size)`,
`PALETTE`. Export: `burigma-motion brandmark --out mark.png`.

## Performance

Measured in 2.2 on one worker (Windows, Python 3.12): the 1920×1080 launch film averages ~0.6 s per frame and
the 1080×1920 showcase ~0.6 s (it was ~1.4 s in 2.1; the output is pixel-identical). Motion blur multiplies the
cost of the frames it covers, so enable it only around fast moves (a callable). Check with `--frames` and `--preview` before the final render.

Rendering is memory-aware and resumable: workers follow free RAM (each 1080p worker peaks around 0.4–0.5 GB;
the toolkit keeps NumPy's math libraries single-threaded inside workers, since frames already run in parallel), and re-running the same command after an
interruption reuses the finished segments in `out/_tmp_<name>/` (as long as `film.py` is unchanged).
