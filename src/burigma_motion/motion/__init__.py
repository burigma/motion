"""BURIGMA Motion V2 film engine: write custom, topic-specific motion design in Python.

    from burigma_motion.motion import *

Exports: Film, Canvas paints (Linear, Radial), geometry (Path, Mat, circle, rrect, half_disc,
polygon, star, ring, line, bezier, morph, morph_path, trim, point_at, resample), timing
(seg, keys, damped, stagger, window, Beat, bezier curves SNAP/GLIDE/PUSH/SETTLE), and
color helpers (rgb, mixc), physics (drop, squash, impulse, ballistic), organic fx (blob, splash,
Particles, Texture, flow_points, sample_inside), camera (Persp, extrude, draw_mesh) and canvas
fields (cv.goo, cv.metamorph, cv.dots, layer(warp=…)), images (cv.image) and your own brand kit
(load_brand). See docs/FILM_API.md.
"""

from ..audio.score import Score  # noqa: F401
from ..brand import load_brand  # noqa: F401
from .anim import (GLIDE, PUSH, SETTLE, SNAP, Beat, bezier as curve, clamp, damped, in_back, in_cubic,  # noqa: F401
                   in_expo, in_out_cubic, keys, lerp, out_back, out_cubic, out_expo, seg, smooth, spring, stagger,
                   window)
from .canvas import Canvas, Linear, Radial, TextRun, mixc, rgb  # noqa: F401
from .film import Film, film_frames, load_film, render_film  # noqa: F401
from .geom import (Mat, Path, bezier, circle, ellipse, half_disc, length, line, morph, morph_path,  # noqa: F401
                   point_at, polygon, rect, resample, ring, rrect, star, trim)
from .camera import Mesh, Persp, draw_mesh, extrude, rot3  # noqa: F401
from .fx import Particles, Texture, blob, fbm, flow_points, sample_inside, splash  # noqa: F401
from .physics import ballistic, drop, impulse, squash  # noqa: F401
from . import typo  # noqa: F401
