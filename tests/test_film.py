"""V2 film engine tests. Run: python -m unittest discover -s tests -v  (needs FFmpeg)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from burigma_motion.motion import Canvas, circle, curve, morph, rrect, seg  # noqa: E402
from burigma_motion.util import media_duration  # noqa: E402

FILM = '''
from burigma_motion.motion import *
film = Film(320, 180, fps=12, duration=1.0, background="#101014", title="t", grain=0.02, vignette=0.2,
            motion_blur=lambda t: 2 if t > 0.5 else 1)
@film.layer(0, 1)
def a(cv, t):
    k = seg(t, 0, 0.8)
    cv.fill(morph_path(rrect(0, 0, 60, 60, 8), circle(0, 0, 34), k).transformed(Mat.translate(160, 90)), "#FF5A36")
    with cv.layer(matte=lambda c: c.fill(rect(0, 0, 320 * k, 180), "#fff")):
        cv.text("Hi", 160, 160, 28, "#FFFFFF", align="center", weight=600)
s = Score(bpm=120, duration=1.0); s.section(0, 1, "groove"); s.sfx(0.2, "pop")
film.score = s
'''


class TestEngine(unittest.TestCase):
    def test_curves_hit_their_endpoints_exactly(self):
        c = curve(0.2, 0, 0, 1)
        self.assertEqual(c(0), 0.0)
        self.assertEqual(c(1), 1.0)
        self.assertEqual(seg(-1, 0, 1, c), 0.0)

    def test_morph_endpoints(self):
        a, b = rrect(0, 0, 100, 100, 10), circle(0, 0, 50)
        self.assertLess(np.abs(np.abs(morph(a, b, 1.0)).max() - 50), 1.0)
        self.assertLess(np.abs(np.abs(morph(a, b, 0.0)).max() - 50), 1.0)

    def test_layer_matte_limits_drawing(self):
        cv = Canvas(100, 100)
        with cv.layer(matte=lambda c: c.fill(rrect(25, 50, 50, 100, 0), "#fff")):
            cv.fill(circle(50, 50, 60), "#FFFFFF")
        self.assertGreater(cv.buf[50, 10, 3], 0.95)
        self.assertLess(cv.buf[50, 90, 3], 0.05)


class TestFilmRender(unittest.TestCase):
    def test_render_film_with_score(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "film.py"
            f.write_text(FILM, encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
            subprocess.run([sys.executable, "-m", "burigma_motion", "film", str(f), "--workers", "2"], env=env,
                           check=True, capture_output=True, text=True)
            out = Path(td) / "out" / "t.mp4"
            self.assertTrue(out.exists())
            self.assertAlmostEqual(media_duration(out), 1.0, delta=0.1)


class TestVoiceless(unittest.TestCase):
    def test_script_only_project(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            os.environ["BURIGMA_MOTION_HOME"] = str(d / "home")
            (d / "script.txt").write_text("No voice needed.\nThe script sets the pace.\nFollow for more.", encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
            run = lambda *a: subprocess.run([sys.executable, "-m", "burigma_motion", *a], env=env, check=True,  # noqa: E731
                                            capture_output=True, text=True)
            run("new", str(d / "p"), "--script", str(d / "script.txt"))
            run("make", str(d / "p"), "--preview")
            plan = json.loads((d / "p" / "build" / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(len(plan["scenes"]), 3)
            self.assertTrue(list((d / "p" / "out").glob("*.mp4")))



class TestV21Techniques(unittest.TestCase):
    def test_drop_lands_and_bounces(self):
        from burigma_motion.motion import drop, squash
        lift, v, hit = drop(10.0, 0.0, 500)
        self.assertEqual(lift, 0.0)
        lift, v, hit = drop(0.3, 0.0, 500, g=5200)
        self.assertIsNone(hit)               # still falling (500 px takes ~0.44 s)
        lift, v, hit = drop(0.6, 0.0, 500, g=5200)
        self.assertIsNotNone(hit)            # has touched the floor once by then
        self.assertLess(v, 0)                # moving up again after the bounce
        sx, sy = squash(0.0, 0.0)
        self.assertLess(sy, 1.0)             # squashed right at impact

    def test_metamorph_never_vanishes(self):
        for k in (0.2, 0.5, 0.8):
            cv = Canvas(200, 200)          # overlapping shapes
            cv.metamorph(lambda c: c.fill(rrect(90, 100, 60, 120, 8), "#fff"),
                         lambda c: c.fill(circle(110, 100, 50), "#fff"), k, 20, "#FF0000")
            self.assertGreater(cv.buf[..., 3].sum(), 4000, k)
            cv = Canvas(260, 200)          # far apart: travel=True carries the shape across
            cv.metamorph(lambda c: c.fill(rrect(50, 100, 60, 120, 8), "#fff"),
                         lambda c: c.fill(circle(200, 100, 50), "#fff"), k, 20, "#FF0000", travel=True)
            self.assertGreater(cv.buf[..., 3].sum(), 4000, k)

    def test_perspective_layer_and_mesh(self):
        from burigma_motion.motion import Persp, draw_mesh, extrude
        cv = Canvas(300, 300)
        with cv.layer(warp=Persp(ry=40, center=(150, 150), focal=600)):
            cv.fill(rrect(150, 150, 160, 100, 10), "#FFFFFF")
        self.assertGreater(cv.buf[150, 150, 3], 0.9)
        cv2 = Canvas(300, 300)
        draw_mesh(cv2, extrude(rrect(0, 0, 100, 100, 10), 40), pos=(150, 150, 0), rot=(20, 30, 0), focal=600,
                  colors="#FFB23E")
        self.assertGreater(cv2.buf[150, 150, 3], 0.9)


if __name__ == "__main__":
    unittest.main()
