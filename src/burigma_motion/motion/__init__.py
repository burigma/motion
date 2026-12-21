"""BURIGMA Motion V2 film engine: write custom, topic-specific motion design in Python.

    from burigma_motion.motion import *

Exports: Film, Canvas paints (Linear, Radial), geometry (Path, Mat, circle, rrect, half_disc,
polygon, star, ring, line, bezier, morph, morph_path, trim, point_at, resample), timing
(seg, keys, damped, stagger, window, Beat, bezier curves SNAP/GLIDE/PUSH/SETTLE), and
color helpers (rgb, mixc). See docs/FILM_API.md.
"""

from ..audio.score import Score  # noqa: F401
from .anim import (GLIDE, PUSH, SETTLE, SNAP, Beat, bezier as curve, clamp, damped, in_back, in_cubic,  # noqa: F401
                   in_expo, in_out_cubic, keys, lerp, out_back, out_cubic, out_expo, seg, smooth, spring, stagger,
                   window)
from .canvas import Canvas, Linear, Radial, TextRun, mixc, rgb  # noqa: F401
from .film import Film, film_frames, load_film, render_film  # noqa: F401
from .geom import (Mat, Path, bezier, circle, ellipse, half_disc, length, line, morph, morph_path,  # noqa: F401
                   point_at, polygon, rect, resample, ring, rrect, star, trim)
