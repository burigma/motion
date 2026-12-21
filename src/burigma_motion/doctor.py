"""Dependency check. Required: Python 3.10+, Pillow, NumPy, FFmpeg + ffprobe.
Optional: faster-whisper (local word timings), a system TTS (only for the demo voice)."""

from __future__ import annotations

import importlib
import platform
import shutil
import sys
from pathlib import Path

from .util import ffmpeg_info


def check(verbose: bool = True) -> bool:
    rows: list[tuple[str, str, str]] = []  # (status, item, detail)
    ok = True

    v = sys.version_info
    good = v >= (3, 10)
    ok &= good
    rows.append(("ok" if good else "FAIL", "Python", f"{platform.python_version()} (need 3.10+)"))

    for mod, pip in (("PIL", "Pillow"), ("numpy", "numpy")):
        try:
            m = importlib.import_module(mod)
            rows.append(("ok", pip, getattr(m, "__version__", "")))
        except ImportError:
            ok = False
            rows.append(("FAIL", pip, f"missing -> python -m pip install {pip}"))

    info = ffmpeg_info()
    if info["ffmpeg"]:
        enc = info["encoder"]
        rows.append(("ok", "FFmpeg", f"{info['ffmpeg']}"))
        rows.append(("ok" if enc == "libx264" else "warn", "H.264 encoder",
                     enc + ("" if enc == "libx264" else "  (works; a build with libx264 gives smaller, sharper files)")))
        rows.append(("ok" if info["ffprobe"] else "FAIL", "ffprobe", str(info["ffprobe"])))
        ok &= bool(info["ffprobe"])
    else:
        ok = False
        rows.append(("FAIL", "FFmpeg", "not found -> winget install Gyan.FFmpeg | brew install ffmpeg | apt install ffmpeg"))

    try:
        from .engine.fonts import Fonts
        f = Fonts()
        rows.append(("ok", "Fonts", ", ".join(f"{k}={Path(p).name}" for k, p in f.paths.items())))
    except Exception as e:  # noqa: BLE001
        ok = False
        rows.append(("FAIL", "Fonts", str(e)))

    try:
        importlib.import_module("faster_whisper")
        rows.append(("ok", "faster-whisper", "optional, installed (word timings without a script)"))
    except Exception:
        rows.append(("info", "faster-whisper", "optional, not installed (provide script.txt instead)"))

    tts = "Windows SAPI" if sys.platform == "win32" else "say" if shutil.which("say") else \
        "espeak-ng" if shutil.which("espeak-ng") else None
    rows.append(("info", "Demo TTS", tts or "none (record the demo voice yourself)"))

    home = Path.home()
    for label, p in (("Claude Code skill", home / ".claude" / "skills" / "burigma-motion" / "SKILL.md"),
                     ("Codex skill", home / ".agents" / "skills" / "burigma-motion" / "SKILL.md")):
        rows.append(("ok" if p.exists() else "info", label, "installed" if p.exists() else "not installed (python install.py)"))

    if verbose:
        for st, item, det in rows:
            mark = {"ok": "[ok]  ", "warn": "[warn]", "FAIL": "[FAIL]", "info": "[--]  "}[st]
            print(f" {mark} {item:<18} {det}")
        print("\nReady." if ok else "\nSome required pieces are missing ([FAIL]).")
    return ok
