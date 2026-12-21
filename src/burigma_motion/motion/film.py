"""Film: a fully custom, time-pure composition (no voiceover required).

A film script is a Python file that builds `film = Film(...)` and registers layers:

    from burigma_motion.motion import *
    film = Film(1920, 1080, fps=60, duration=22, background="#0B0C12")

    @film.layer(0, 4)
    def intro(cv, t):
        k = seg(t, 0.2, 0.9)
        cv.fill(circle(960, 540, 200 * k), "#FF5A36")

Render it with `burigma-motion film path/to/film.py` (or --preview / --frames 1,2.5).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from ..util import concat_quote, MotionError, ff, ffmpeg, ffprobe, safe_workers, single_thread_workers, video_codec_args
from .canvas import Canvas, rgb


class Film:
    def __init__(self, width: int = 1920, height: int = 1080, fps: int = 60, duration: float = 20.0,
                 background="#0B0C12", title: str = "film", motion_blur=0, shutter: float = 0.5,
                 grain: float = 0.0, vignette: float = 0.0):
        self.width, self.height, self.fps, self.duration = width, height, fps, duration
        self.background, self.title = background, title
        self.motion_blur, self.shutter = motion_blur, shutter
        self.grain, self.vignette = grain, vignette
        self._layers: list[tuple[int, float, float, callable]] = []
        self.score = None          # audio.score.Score, or None
        self.music_file = None     # or a licensed audio file
        self.post = None           # optional callable(canvas, t) after all layers

    # ---------------------------------------------------------- authoring
    def layer(self, start: float = 0.0, end: float | None = None, z: int = 0):
        """Decorator: fn(cv, t) is called while start <= t < end (t is absolute film time)."""
        def deco(fn):
            self._layers.append((z, start, self.duration + 1 if end is None else end, fn))
            self._layers.sort(key=lambda x: x[0])
            return fn
        return deco

    # ---------------------------------------------------------- drawing
    def draw(self, t: float, scale: float = 1.0) -> Canvas:
        cv = Canvas(self.width, self.height, scale)
        bg = self.background(t) if callable(self.background) and not hasattr(self.background, "eval") else self.background
        cv.background(bg)          # opaque base; every layer composites over it
        cv.dirty = None
        for z, a, b, fn in self._layers:
            if a <= t < b:
                fn(cv, t)
        if self.post:
            self.post(cv, t)
        return cv

    def samples_at(self, t: float) -> int:
        mb = self.motion_blur
        return max(1, int(mb(t) if callable(mb) else mb or 1))

    def frame(self, t: float, scale: float = 1.0, index: int = 0) -> np.ndarray:
        n = self.samples_at(t)
        if n <= 1:
            img = self.draw(t, scale).buf[..., :3].copy()
        else:
            dt = self.shutter / self.fps
            acc = None
            for k in range(n):
                tk = t + (k / (n - 1) - 0.5) * dt
                b = self.draw(tk, scale).buf[..., :3]
                acc = b if acc is None else acc + b
            img = acc / n
        return self._finish(img, index)

    def _finish(self, img: np.ndarray, index: int) -> np.ndarray:
        H, W, _ = img.shape
        if self.vignette:
            img *= _vignette(W, H, self.vignette)[..., None]
        img += _noise(W, H, index, self.grain)
        np.clip(img, 0, 1, out=img)
        img *= 255
        img += 0.5
        return img.astype(np.uint8)

    # ---------------------------------------------------------- audio
    def render_audio(self, build: Path) -> Path | None:
        from ..audio import write_wav
        from ..audio.mix import loudnorm
        build.mkdir(parents=True, exist_ok=True)
        pre = build / "film_mix_pre.wav"
        if self.score is not None:
            write_wav(pre, self.score.render())
        elif self.music_file:
            ff("-i", str(self.music_file), "-ac", "2", "-ar", "48000", "-t", f"{self.duration:.3f}", str(pre))
        else:
            return None
        out = build / "film_mix.wav"
        stats = loudnorm(pre, out, -14.0)
        print(f"  audio: {stats['output_lufs']:.1f} LUFS, true peak {stats['output_true_peak']:.1f} dBTP")
        return out


_VIG: dict = {}
_NOISE: dict = {}


def _noise(W, H, index, grain):
    """Film grain + dither: a few cached noise fields, offset per frame (deterministic)."""
    key = (W, H, grain)
    if key not in _NOISE:
        r = np.random.default_rng(4242)
        g = r.standard_normal((4, H // 2 + 8, W // 2 + 8)).astype(np.float32) * (grain * 0.6)
        g = np.repeat(np.repeat(g, 2, 1), 2, 2)
        g += (r.random(g.shape, np.float32) - 0.5) / 255
        _NOISE[key] = g[..., None]
    tiles = _NOISE[key]
    oy, ox = (index * 7) % 16, (index * 13) % 16
    return tiles[index % 4, oy:oy + H, ox:ox + W]


def _vignette(W, H, k):
    key = (W, H, k)
    if key not in _VIG:
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xs - W / 2) / (W / 2)) ** 2 + ((ys - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        _VIG[key] = (1 - k * np.clip(d, 0, 1) ** 2.2).astype(np.float32)
    return _VIG[key]


# ------------------------------------------------------------------ loading & rendering
def load_film(path: str | Path) -> Film:
    path = Path(path).resolve()
    if not path.is_file():
        raise MotionError(f"film script not found: {path}")
    name = "_film_" + hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:12]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(path.parent))
    film = getattr(mod, "film", None)
    if not isinstance(film, Film):
        raise MotionError(f"{path.name} must define `film = Film(...)`")
    return film


_F: Film | None = None


def _init(path):
    global _F
    _F = load_film(path)


def _chunk(args):
    f0, f1, scale, fps, seg, quality = args
    film = _F
    W = max(2, int(round(film.width * scale)) // 2 * 2)
    H = max(2, int(round(film.height * scale)) // 2 * 2)
    cmd = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", *video_codec_args(W, H, quality), "-r", str(fps), "-g", str(fps), seg]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(f0, f1):
            p.stdin.write(film.frame(f / fps, scale, f).tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    err = p.stderr.read().decode("utf-8", "replace")
    if p.wait() != 0:
        raise RuntimeError("ffmpeg segment failed: " + err[-600:])
    return seg


SEGMENT_FRAMES = 120   # ~2 s at 60 fps: small units, so an interrupted render loses little


def _frames_in(seg: str) -> int:
    """Number of video frames in a finished segment (0 if missing or unreadable)."""
    if not os.path.isfile(seg):
        return 0
    try:
        r = subprocess.run([ffprobe(), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                            "stream=nb_read_packets", "-of", "csv=p=0", seg], capture_output=True, text=True, timeout=120)
        return int(r.stdout.strip() or 0)
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0


def _run_jobs(path: Path, jobs: list, workers: int, low_gb: float = 1.5) -> list[str]:
    """Render segments with a memory-aware pool.

    Free RAM is checked while rendering: when it drops below `low_gb` fewer segments run at once, and if a
    worker dies (out of memory) the pool is rebuilt with half the workers and only unfinished segments are
    redone. Resolution, frame rate and quality never change.
    """
    from concurrent.futures import FIRST_COMPLETED, wait
    from concurrent.futures.process import BrokenProcessPool
    from ..util import available_memory_gb

    single_thread_workers()
    pending = list(range(len(jobs)))
    done: set[int] = set()
    limit = workers
    while pending:
        running: dict = {}
        broken = False
        ex = ProcessPoolExecutor(max_workers=limit, initializer=_init, initargs=(str(path),))
        try:
            while pending or running:
                free = available_memory_gb()
                if free is not None and free < low_gb and limit > 1 and len(running) >= limit:
                    limit -= 1
                    print(f"  low memory ({free:.1f} GB free): {limit} segments at a time")
                while pending and len(running) < limit:
                    k = pending.pop(0)
                    running[ex.submit(_chunk, jobs[k])] = k
                fin, _ = wait(list(running), timeout=5, return_when=FIRST_COMPLETED)
                for f in fin:
                    k = running.pop(f)
                    try:
                        f.result()
                        done.add(k)
                        print(f"  segment {len(done)}/{len(jobs)}", flush=True)
                    except BrokenProcessPool:
                        pending.insert(0, k)
                        broken = True
                if broken:
                    break
        finally:
            ex.shutdown(wait=not broken, cancel_futures=True)
        if broken:
            pending = sorted(set(pending) | set(running.values()))
            if limit == 1:
                raise MotionError("a render worker crashed even with 1 worker (out of memory?)")
            limit = max(1, limit // 2)
            print(f"  a worker was killed (memory?); retrying {len(pending)} segments with {limit} workers", flush=True)
    return [jobs[k][4] for k in range(len(jobs))]


def render_film(path: str | Path, out: str | Path | None = None, *, preview: bool = False, workers: int | None = None,
                t0: float | None = None, t1: float | None = None) -> Path:
    path = Path(path).resolve()
    film = load_film(path)
    fps = film.fps if not preview else min(30, film.fps)
    scale = 1.0 if not preview else 0.5
    quality = "final" if not preview else "preview"
    out = (Path(out) if out else path.parent / "out" / f"{film.title}{'_preview' if preview else ''}.mp4").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    build = path.parent / "build"
    a = int((t0 or 0) * fps)
    b = int(math.ceil((film.duration if t1 is None else min(t1, film.duration)) * fps))
    total = max(1, b - a)
    workers = safe_workers(int(film.width * scale), int(film.height * scale), workers)
    tmp = out.parent / f"_tmp_{out.stem}"
    # Resumable: finished segments of an interrupted render of the same script/range are kept.
    key = {"script": hashlib.sha256(path.read_bytes()).hexdigest(), "range": [a, b], "scale": scale, "fps": fps,
           "quality": quality}
    manifest = tmp / "render.json"
    old = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else None
    if old and old.get("key") == key:
        edges = old["edges"]
    else:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        n = max(1, math.ceil(total / SEGMENT_FRAMES))
        edges = [a + total * k // n for k in range(n + 1)]
        manifest.write_text(json.dumps({"key": key, "edges": edges}), encoding="utf-8")
    jobs = [(edges[k], edges[k + 1], scale, fps, str(tmp / f"seg_{k:03d}.mp4"), quality)
            for k in range(len(edges) - 1) if edges[k + 1] > edges[k]]
    todo = [j for j in jobs if _frames_in(j[4]) != j[1] - j[0]]
    print(f"* film {path.name}: {total} frames {int(film.width * scale)}x{int(film.height * scale)} @ {fps} fps, {workers} workers"
          + (f" (resuming: {len(jobs) - len(todo)}/{len(jobs)} segments already done)" if len(todo) < len(jobs) else ""))
    st = time.time()
    _run_jobs(path, todo, workers)
    segs = [j[4] for j in jobs]
    print(f"  frames done in {time.time() - st:.1f}s")
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{Path(s).as_posix()}'\n" for s in segs), encoding="utf-8")
    video = tmp / "video.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(video))
    audio = film.render_audio(build)
    if audio:
        ff("-i", str(video), "-ss", f"{a / fps:.3f}", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{total / fps:.3f}", "-movflags", "+faststart", str(out))
    else:
        ff("-i", str(video), "-c:v", "copy", "-movflags", "+faststart", str(out))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"OK {out}")
    return out


def film_frames(path: str | Path, times: list[float], out: str | Path, scale: float = 0.35, cols: int = 4) -> Path:
    """Contact sheet of chosen moments (fast visual QA, no video render)."""
    film = load_film(path)
    ims = [Image.fromarray(film.frame(t, scale, int(t * film.fps))) for t in times]
    W, H = ims[0].size
    cols = min(cols, len(ims))
    rows = math.ceil(len(ims) / cols)
    sheet = Image.new("RGB", (cols * (W + 8) + 8, rows * (H + 30) + 8), (20, 20, 22))
    d = ImageDraw.Draw(sheet)
    for k, (im, t) in enumerate(zip(ims, times)):
        x, y = 8 + (k % cols) * (W + 8), 8 + (k // cols) * (H + 30)
        sheet.paste(im, (x, y + 22))
        d.text((x + 2, y + 4), f"{t:.2f}s", fill=(220, 220, 220))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


__all__ = ["Film", "load_film", "render_film", "film_frames", "rgb"]
