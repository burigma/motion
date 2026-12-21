"""Shared helpers: FFmpeg discovery, subprocess, JSON, colors, deterministic randomness."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path


class MotionError(RuntimeError):
    """A user-facing error with an actionable message."""


# ---------------------------------------------------------------- ffmpeg

def _candidate_ffmpegs() -> list[str]:
    out: list[str] = []
    env = os.environ.get("BURIGMA_FFMPEG")
    if env:
        out.append(env)
    p = shutil.which("ffmpeg")
    if p:
        out.append(p)
    # Windows convenience: winget installs builds outside PATH. Prefer GPL builds (libx264).
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
        if base.is_dir():
            for d in sorted(base.iterdir(), key=lambda x: "GPL" not in x.name.upper().replace("LGPL", "")):
                if "ffmpeg" not in d.name.lower():
                    continue
                for exe in d.glob("*/bin/ffmpeg.exe"):
                    out.append(str(exe))
    seen, uniq = set(), []
    for c in out:
        k = os.path.normcase(os.path.abspath(c)) if os.path.exists(c) else c
        if k not in seen:
            seen.add(k)
            uniq.append(c)
    return uniq


@lru_cache(maxsize=None)
def _encoders(ffmpeg: str) -> str:
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30)
        return r.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


@lru_cache(maxsize=None)
def ffmpeg_info() -> dict:
    """Pick the best available ffmpeg: one with libx264, else libopenh264, else anything."""
    cands = _candidate_ffmpegs()
    best = None
    for enc in ("libx264", "libopenh264", "mpeg4"):
        for c in cands:
            if re.search(rf"\b{enc}\b", _encoders(c)):
                best = (c, enc)
                break
        if best:
            break
    if not best:
        return {"ffmpeg": None, "ffprobe": None, "encoder": None}
    ff, enc = best
    return {"ffmpeg": ff, "ffprobe": _probe_next_to(ff), "encoder": enc}


def _probe_next_to(ff: str) -> str | None:
    """ffprobe that belongs to this ffmpeg: same folder and naming (any case: Windows shims are often
    `ffmpeg.EXE`), else ffprobe on PATH. Never returns the ffmpeg binary itself."""
    probe = re.sub(r"ffmpeg(\.exe)?$", lambda m: "ffprobe" + (m.group(1) or ""), ff, flags=re.IGNORECASE)
    if probe == ff or not (os.path.exists(probe) or shutil.which(probe)):
        probe = shutil.which("ffprobe")
    return probe


def ffmpeg() -> str:
    ff = ffmpeg_info()["ffmpeg"]
    if not ff:
        raise MotionError("FFmpeg was not found. Install it (see README) or set BURIGMA_FFMPEG to its path.")
    return ff


def ffprobe() -> str:
    p = ffmpeg_info()["ffprobe"]
    if not p:
        raise MotionError("ffprobe was not found next to ffmpeg or on PATH.")
    return p


def video_codec_args(width: int, height: int, quality: str = "final") -> list[str]:
    enc = ffmpeg_info()["encoder"]
    if enc == "libx264":
        crf = "18" if quality == "final" else "26"
        preset = "medium" if quality == "final" else "veryfast"
        return ["-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p", "-profile:v", "high"]
    # bitrate-based fallbacks, scaled by pixel count (≈ 10 Mbit/s for 1080x1920)
    mbps = max(2.0, width * height / (1080 * 1920) * (10 if quality == "final" else 4))
    if enc == "libopenh264":
        return ["-c:v", "libopenh264", "-b:v", f"{mbps:.1f}M", "-pix_fmt", "yuv420p"]
    return ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p"]


def run(cmd: list[str], *, capture: bool = False, quiet: bool = True) -> subprocess.CompletedProcess:
    """Run a command; raise MotionError with stderr on failure."""
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()[-12:]
        raise MotionError(f"Command failed ({Path(cmd[0]).name}):\n" + "\n".join(tail))
    if not quiet and r.stdout:
        print(r.stdout)
    return r


def ff(*args: str) -> subprocess.CompletedProcess:
    return run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", *args])


def concat_quote(path: str | Path) -> str:
    """Quote a path for an FFmpeg concat list (handles apostrophes, e.g. in a user folder name)."""
    return "'" + Path(path).as_posix().replace("'", "'\\''") + "'"


def media_duration(path: str | Path) -> float:
    r = run([ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)])
    return float(r.stdout.strip())


def available_memory_gb() -> float | None:
    """Free physical memory in GB (Windows, Linux, macOS best effort); None if unknown."""
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullAvailPhys / 1e9
        if os.path.exists("/proc/meminfo"):
            for ln in open("/proc/meminfo"):
                if ln.startswith("MemAvailable:"):
                    return int(ln.split()[1]) / 1e6
        r = subprocess.run(["vm_stat"], capture_output=True, text=True)
        m = re.search(r"page size of (\d+) bytes", r.stdout)     # 16384 on Apple silicon, 4096 on Intel
        page = int(m.group(1)) if m else 4096
        pages = sum(int(x.split()[-1].strip(".")) for x in r.stdout.splitlines() if x.startswith(("Pages free", "Pages inactive")))
        return pages * page / 1e9
    except Exception:
        return None


def single_thread_workers() -> None:
    """Render workers parallelize by frame, so their NumPy math libraries should not start thread pools of
    their own: that only oversubscribes the CPU and roughly doubles each worker's committed memory.
    Set before a process pool starts; child processes inherit it (results are unchanged)."""
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(k, "1")


def safe_workers(width: int, height: int, requested: int | None = None, per_mpx_gb: float = 0.55) -> int:
    """Worker count limited by CPU and by free memory (frames with layers, mattes and motion blur are large)."""
    if requested:
        return max(1, requested)
    n = max(1, min(8, (os.cpu_count() or 2) - 1))
    free = available_memory_gb()
    if free:
        per = max(0.4, width * height / 1e6 * per_mpx_gb)
        n = max(1, min(n, int((free * 0.7) / per)))
    return n


# ---------------------------------------------------------------- io

def read_json(path: str | Path, default=None):
    p = Path(path)
    if not p.exists():
        if default is not None:
            return default
        raise MotionError(f"File not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path: str | Path, data) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------- determinism

def stable_hash(*parts) -> int:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return int(h[:12], 16)


def rng(*parts) -> random.Random:
    return random.Random(stable_hash(*parts))


def hash01(*parts) -> float:
    return (stable_hash(*parts) % 1_000_003) / 1_000_003


# ---------------------------------------------------------------- color

def hex_rgb(c) -> tuple[int, int, int]:
    if isinstance(c, (tuple, list)):
        return tuple(int(v) for v in c[:3])  # type: ignore[return-value]
    s = str(c).lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def rgb_hex(c) -> str:
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, v))) for v in c[:3])


def mix(a, b, k: float) -> tuple[int, int, int]:
    a, b = hex_rgb(a), hex_rgb(b)
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))  # type: ignore[return-value]


def luminance(c) -> float:
    r, g, b = (v / 255 for v in hex_rgb(c))
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable_on(bg, light="#FFFFFF", dark="#111111"):
    return light if contrast(bg, light) >= contrast(bg, dark) else dark


# ---------------------------------------------------------------- text

def upper(text: str, lang: str = "en") -> str:
    if lang == "tr":
        text = text.replace("i", "İ").replace("ı", "I")
    return text.upper()


def slug(text: str) -> str:
    s = text.lower()
    for a, b in (("ı", "i"), ("ğ", "g"), ("ü", "u"), ("ş", "s"), ("ö", "o"), ("ç", "c")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "video"
