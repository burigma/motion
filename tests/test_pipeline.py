"""End-to-end and unit tests. Run: python -m unittest discover -s tests -v  (needs FFmpeg)."""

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

from burigma_motion.audio import SR, write_wav  # noqa: E402
from burigma_motion.audio.align import align_script, split_sentences  # noqa: E402
from burigma_motion.formats import FORMATS, Layout  # noqa: E402
from burigma_motion.util import media_duration  # noqa: E402

SCRIPT = """Ever wondered how bees find flowers?
They read colors we cannot see.
Ultraviolet, scent, and shape guide every landing.
Follow for more nature facts."""


def fake_voice(path: Path, sentences: list[str], pause: float = 0.8) -> None:
    """Speech-like bursts (one per word) with long pauses between sentences."""
    rng = np.random.default_rng(1)
    parts = [np.zeros(int(0.3 * SR), np.float32)]
    for s in sentences:
        for w in s.split():
            n = int((0.12 + 0.045 * len(w)) * SR)
            t = np.arange(n) / SR
            tone = 0.4 * np.sin(2 * np.pi * (140 + 40 * rng.random()) * t) * np.hanning(n)
            parts += [tone.astype(np.float32), np.zeros(int(0.05 * SR), np.float32)]
        parts.append(np.zeros(int(pause * SR), np.float32))
    write_wav(path, np.concatenate(parts))


class TestUnits(unittest.TestCase):
    def test_layout_safe_areas_inside_frame(self):
        for fmt, (w, h, (x0, y0, x1, y1)) in FORMATS.items():
            L = Layout(fmt)
            self.assertTrue(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, fmt)
            self.assertGreater(L.u, 5)

    def test_alignment_snaps_to_pauses(self):
        sents = split_sentences(SCRIPT)
        phrases = [[0.0, 1.9], [2.1, 3.5], [3.7, 6.4], [6.6, 8.0]]
        out = align_script(sents, phrases, 8.0, [1.0, 1.0, 1.0])
        starts = [s["words"][0]["start"] for s in out]
        for got, want in zip(starts[1:], [2.1, 3.7, 6.6]):
            self.assertAlmostEqual(got, want, delta=0.05)


class TestEndToEnd(unittest.TestCase):
    def test_make_preview_all_steps(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            os.environ["BURIGMA_MOTION_HOME"] = str(d / "home")
            fake_voice(d / "voice.wav", split_sentences(SCRIPT))
            (d / "script.txt").write_text(SCRIPT, encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
            run = lambda *a: subprocess.run([sys.executable, "-m", "burigma_motion", *a], env=env, check=True,  # noqa: E731
                                            capture_output=True, text=True)
            run("new", str(d / "p"), "--voice", str(d / "voice.wav"), "--script", str(d / "script.txt"),
                "--prompt", "calm nature explainer", "--formats", "9:16,1:1")
            run("make", str(d / "p"), "--preview")
            out = d / "p" / "out"
            vids = sorted(out.glob("*.mp4"))
            self.assertEqual(len(vids), 2)
            plan = json.loads((d / "p" / "build" / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["scenes"][0]["type"], "hook")
            self.assertEqual(plan["scenes"][-1]["type"], "outro")
            voice = json.loads((d / "p" / "build" / "voice.json").read_text(encoding="utf-8"))
            self.assertLess(voice["duration"], voice["raw_duration"])  # pauses trimmed + sped up
            self.assertAlmostEqual(media_duration(vids[0]), plan["duration"], delta=0.25)
            mix = json.loads((d / "p" / "build" / "mix.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(mix["output_lufs"], -14.0, delta=1.0)
            self.assertTrue((out / "p_cover_9x16_4x5_preview.png").exists())
            # a new seed must give a different visual plan
            run("plan", str(d / "p"), "--seed", "99")
            plan2 = json.loads((d / "p" / "build" / "plan.json").read_text(encoding="utf-8"))
            sig = lambda p: [(s["type"], s["variant"], s["tone"]) for s in p["scenes"]] + [p["style"]["pack"]]  # noqa: E731
            self.assertNotEqual(sig(plan), sig(plan2))


if __name__ == "__main__":
    unittest.main()
