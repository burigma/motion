"""Video project folder: project.json + inputs; generated files go to build/ and out/.

    my-video/
      project.json     brief, inputs and options (edit freely)
      voice.wav        your voiceover (never modified)
      script.txt       optional: exact words of the voiceover (better timing without Whisper)
      brand.json       optional: or point "brand" at a shared brand file
      build/           generated: voice_clean.wav, transcript.json, plan.json, mix.wav …
      out/             videos and covers
"""

from __future__ import annotations

import copy
from pathlib import Path

from .util import MotionError, read_json, slug, write_json

DEFAULT_PROJECT = {
    "name": "my-video",
    "language": "en",
    "prompt": "",
    "voice": "voice.wav",
    "script": "script.txt",
    "brand": "brand.json",
    "formats": ["9:16"],
    "fps": 30,
    "voice_processing": {"trim_pauses": True, "max_pause": 0.35, "keep_pause": 0.2, "speed": 1.08},
    "transcribe": "auto",
    "whisper_model": "small",
    "audio": {"music": "auto", "sfx": True, "music_gain_db": -6, "target_lufs": -14},
    "visual": {"mascot": True, "enable_3d": True, "captions": False, "style": None, "seed": None, "case": None,
               "progress": False},
    "cover": {"title": None, "formats": None},
}


def _merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Project:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        f = self.root / "project.json"
        if not f.exists():
            raise MotionError(f"No project.json in {self.root}. Create one with: burigma-motion new {root}")
        self.cfg = _merge(DEFAULT_PROJECT, read_json(f))
        self.build = self.root / "build"
        self.out = self.root / "out"

    def path(self, key: str) -> Path | None:
        v = self.cfg.get(key)
        if not v:
            return None
        p = Path(v)
        return p if p.is_absolute() else self.root / p

    @property
    def name(self) -> str:
        return slug(self.cfg.get("name") or self.root.name)

    def voice_file(self) -> Path | None:
        """The voiceover, or None for a voiceless video (timing then comes from script.txt)."""
        p = self.path("voice")
        if p and p.exists():
            return p
        if self.script_text():
            return None
        raise MotionError(f"Neither a voiceover ({p}) nor a script.txt was found. Provide at least one; "
                          "for fully custom animation without either, write a film script (burigma-motion film).")

    def script_text(self) -> str | None:
        p = self.path("script")
        if p and p.exists():
            return p.read_text(encoding="utf-8")
        return None

    def brand_file(self) -> Path | None:
        p = self.path("brand")
        return p if p and p.exists() else None

    def formats(self) -> list[str]:
        from .formats import normalize
        return [normalize(f) for f in self.cfg.get("formats") or ["9:16"]]


def create(root: str | Path, *, voice: str | None = None, script: str | None = None, brand: str | None = None,
           prompt: str = "", formats: list[str] | None = None, language: str = "en", name: str | None = None) -> Path:
    r = Path(root)
    r.mkdir(parents=True, exist_ok=True)
    f = r / "project.json"
    if f.exists():
        raise MotionError(f"{f} already exists; edit it instead.")
    cfg = copy.deepcopy(DEFAULT_PROJECT)
    cfg.update({"name": name or r.resolve().name, "prompt": prompt, "language": language})
    if voice:
        cfg["voice"] = voice
    if script:
        cfg["script"] = script
    if brand:
        cfg["brand"] = brand
    if formats:
        cfg["formats"] = formats
    write_json(f, cfg)
    return f
