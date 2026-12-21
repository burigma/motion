"""Parallel frame rendering -> FFmpeg segments -> concat -> mux with the audio mix.

Frames are drawn in worker processes and piped as raw RGB into one FFmpeg encoder
per chunk. No window, no browser, no server.
"""

from __future__ import annotations

import math
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

from ..util import concat_quote, ff, ffmpeg, single_thread_workers, video_codec_args
from .composer import Composer

_COMPOSER: Composer | None = None


def _init(plan, brand, fmt, scale, env):
    global _COMPOSER
    _COMPOSER = Composer(plan, brand, fmt, scale, env)


def _chunk(args):
    import subprocess

    f0, f1, fps, seg, quality = args
    c = _COMPOSER
    W, H = c.L.W, c.L.H
    cmd = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", *video_codec_args(W, H, quality), "-r", str(fps), "-g", str(fps * 2), seg]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(f0, f1):
            p.stdin.write(c.frame(f / fps).to_bytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    err = p.stderr.read().decode("utf-8", "replace")
    if p.wait() != 0:
        raise RuntimeError("ffmpeg segment failed: " + err[-800:])
    return seg


def render_video(plan: dict, brand: dict, fmt: str, out: Path, audio: Path | None, *, preview: bool = False,
                 workers: int | None = None, envelope=None, t0: float | None = None, t1: float | None = None) -> Path:
    fps = int(plan.get("fps", 30))
    scale = 1.0
    quality = "final"
    if preview:
        fps, scale, quality = min(fps, 15), 0.5, "preview"
    dur = float(plan["duration"])
    a = 0 if t0 is None else int(t0 * fps)
    b = int(math.ceil(dur * fps)) if t1 is None else int(math.ceil(min(dur, t1) * fps))
    total = max(1, b - a)
    workers = workers or max(1, min(8, (os.cpu_count() or 2) - 1))
    nchunks = max(1, min(workers * 2, total // 15 or 1))
    edges = [a + total * k // nchunks for k in range(nchunks + 1)]
    out = Path(out)
    tmp = out.parent / f"_tmp_{out.stem}"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    jobs = [(edges[k], edges[k + 1], fps, str(tmp / f"seg_{k:03d}.mp4"), quality) for k in range(nchunks) if edges[k + 1] > edges[k]]
    started = time.time()
    print(f"  rendering {total} frames ({fmt}, {fps} fps{', preview' if preview else ''}) with {workers} workers...", flush=True)
    single_thread_workers()
    with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(plan, brand, fmt, scale, envelope)) as ex:
        segs = list(ex.map(_chunk, jobs))
    print(f"  frames done in {time.time() - started:.1f}s", flush=True)
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{Path(s).as_posix()}'\n" for s in segs), encoding="utf-8")
    video = tmp / "video.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(video))
    out.parent.mkdir(parents=True, exist_ok=True)
    seg_dur = total / fps
    if audio and Path(audio).exists():
        ff("-i", str(video), "-ss", f"{a / fps:.3f}", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{seg_dur:.3f}", "-movflags", "+faststart", str(out))
    else:
        ff("-i", str(video), "-c:v", "copy", "-movflags", "+faststart", str(out))
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def contact_sheet(plan: dict, brand: dict, fmt: str, times: list[float], out: Path, envelope=None,
                  scale: float = 0.5, cols: int | None = None) -> Path:
    """A grid of single frames for visual QA (no video render needed)."""
    c = Composer(plan, brand, fmt, scale, envelope)
    ims = [c.frame(t).img for t in times]
    W, H = ims[0].size
    cols = cols or min(len(ims), 4 if c.L.portrait else 3)
    rows = math.ceil(len(ims) / cols)
    pad, lab = 12, 34
    sheet = Image.new("RGB", (cols * (W + pad) + pad, rows * (H + pad + lab) + pad), (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    for k, (im, t) in enumerate(zip(ims, times)):
        x = pad + (k % cols) * (W + pad)
        y = pad + (k // cols) * (H + pad + lab)
        sheet.paste(im, (x, y + lab))
        sc = plan["scenes"][c.index(t)]
        d.text((x + 4, y + 6), f"{t:6.2f}s  {sc['id']} {sc['type']}/{sc.get('variant', '')}", fill=(230, 230, 230))
        # safe area guide
        x0, y0, x1, y1 = c.L.safe
        d.rectangle((x + x0, y + lab + y0, x + x1, y + lab + y1), outline=(255, 80, 80))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out
