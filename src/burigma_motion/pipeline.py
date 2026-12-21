"""The production steps, each cached on disk and safe to re-run.

voice -> transcript -> plan -> audio mix -> render (per format) -> cover
"""

from __future__ import annotations

from pathlib import Path

from .audio.align import build_transcript
from .audio.mix import build_mix
from .audio.voice import process_voice
from .brand import load_brand
from .formats import file_tag, normalize
from .plan import make_plan
from .plan.styles import record
from .project import Project
from .util import MotionError, read_json, write_json


def _newer(a: Path, *bs: Path | None) -> bool:
    """True if `a` exists and is newer than every existing b."""
    if not a.exists():
        return False
    return all(b is None or not b.exists() or a.stat().st_mtime >= b.stat().st_mtime for b in bs)


def step_voice(p: Project, force: bool = False) -> dict:
    meta_f = p.build / "voice.json"
    src = p.voice_file()
    if src is None:
        return _voiceless_timing(p, meta_f)
    if not force and _newer(meta_f, src, p.root / "project.json"):
        return read_json(meta_f)
    vp = p.cfg["voice_processing"]
    print("* voice: trimming pauses, speed", vp.get("speed", 1.0))
    meta = process_voice(src, p.build, trim=vp.get("trim_pauses", True), max_pause=vp.get("max_pause", 0.35),
                         keep_pause=vp.get("keep_pause", 0.2), speed=vp.get("speed", 1.0))
    print(f"  {meta['raw_duration']}s -> {meta['duration']}s  ({meta['pauses_trimmed']} pauses trimmed, "
          f"{len(meta['phrases'])} phrases)")
    return meta


def _voiceless_timing(p: Project, meta_f: Path) -> dict:
    """No voiceover: give every sentence a comfortable on-screen reading time instead."""
    from .audio.align import split_sentences, word_weight
    for stale in ("voice_clean.wav", "voice_env.json"):
        (p.build / stale).unlink(missing_ok=True)
    wps = float(p.cfg.get("reading_speed", 2.6))  # words per second shown
    phrases, t = [], 0.2
    for s in split_sentences(p.script_text() or ""):
        n = len(s.split())
        d = max(1.6, n / wps + 0.5)
        phrases.append([round(t, 3), round(t + d, 3)])
        t += d + 0.35
    meta = {"source": None, "voiceless": True, "duration": round(t, 3), "raw_duration": round(t, 3),
            "removed_seconds": 0, "pauses_trimmed": 0, "speed": 1.0, "phrases": phrases,
            "pause_lengths": [1.0] * max(0, len(phrases) - 1)}
    write_json(meta_f, meta)
    print(f"* no voiceover: timing from script.txt ({len(phrases)} sentences, {meta['duration']}s)")
    return meta


def step_transcript(p: Project, meta: dict, force: bool = False) -> dict:
    tf = p.build / "transcript.json"
    if not force and _newer(tf, p.build / "voice.json", p.path("script")):
        return read_json(tf)
    tr = build_transcript(p.build, meta, p.script_text(), p.cfg.get("transcribe", "auto"),
                          p.cfg.get("language"), p.cfg.get("whisper_model", "small"))
    print(f"* transcript: {len(tr['sentences'])} sentences (source: {tr['source']})")
    if tr["source"] == "phrases":
        print("  ! no script.txt and no faster-whisper: scenes will have no words. Add script.txt for real text.")
    return tr


def step_plan(p: Project, tr: dict, force: bool = False, seed: int | None = None) -> dict:
    pf = p.build / "plan.json"
    if pf.exists() and not force:
        plan = read_json(pf)
        if plan.get("locked") or _newer(pf, p.build / "transcript.json"):
            return plan
    brand = load_brand(p.brand_file())
    cfg = dict(p.cfg)
    cfg["name"] = p.name
    plan = make_plan(tr, cfg, brand, seed=seed)
    write_json(pf, plan)
    record(plan)
    seq = " -> ".join(f"{s['type']}/{s['variant']}" for s in plan["scenes"])
    print(f"* plan: {len(plan['scenes'])} scenes, style '{plan['style']['pack']}', {plan['duration']}s\n  {seq}")
    return plan


def step_audio(p: Project, plan: dict, force: bool = False) -> dict:
    mf = p.build / "mix.wav"
    if not force and _newer(mf, p.build / "plan.json", p.build / "voice_clean.wav"):
        return read_json(p.build / "mix.json", default={})
    a = p.cfg["audio"]
    music = a.get("music", "auto")
    if music not in ("auto", "none", None):
        mp = Path(music)
        music = str(mp if mp.is_absolute() else p.root / mp)
    stats = build_mix(plan, p.build, p.build / "voice_clean.wav", music=music, music_gain_db=a.get("music_gain_db", -6),
                      sfx_on=a.get("sfx", True), target_lufs=a.get("target_lufs", -14))
    print(f"* audio: {len(plan.get('cues', []))} sfx cues, music={a.get('music')}, "
          f"{stats['output_lufs']:.1f} LUFS, TP {stats['output_true_peak']:.1f} dBTP")
    return stats


def envelope(p: Project, plan: dict):
    f = p.build / "voice_env.json"
    if not f.exists():
        return None
    env = read_json(f)
    off = int(round(plan.get("voice_offset", 0) * env["rate"]))
    return [0.0] * off + env["values"]


def step_render(p: Project, plan: dict, fmt: str, preview: bool = False, workers: int | None = None,
                t0: float | None = None, t1: float | None = None) -> Path:
    from .engine.render import render_video

    fmt = normalize(fmt)
    brand = load_brand(p.brand_file())
    suffix = "_preview" if preview else ""
    rng_tag = f"_{t0 or 0:g}-{t1:g}s" if t1 is not None else ""
    out = p.out / f"{p.name}_{file_tag(fmt)}{suffix}{rng_tag}.mp4"
    print(f"* render {fmt} -> {out.name}")
    render_video(plan, brand, fmt, out, p.build / "mix.wav", preview=preview, workers=workers,
                 envelope=envelope(p, plan), t0=t0, t1=t1)
    return out


def step_cover(p: Project, plan: dict, formats: list[str], title: str | None = None) -> list[dict]:
    from .cover import make_cover

    brand = load_brand(p.brand_file())
    title = title or p.cfg.get("cover", {}).get("title") or plan["scenes"][0]["text"]
    res = []
    for f in formats:
        r = make_cover(plan, brand, normalize(f), title, p.out, p.name)
        msg = f"* cover {f} -> {Path(r['cover']).name}"
        if "title_inside_4x5" in r:
            msg += "  (4:5 check: " + ("ok" if r["title_inside_4x5"] else "TITLE OUTSIDE — shorten it") + ")"
        print(msg)
        res.append(r)
    write_json(p.build / "cover.json", res)
    return res


def make(root: str | Path, *, preview: bool = False, formats: list[str] | None = None, force: bool = False,
         workers: int | None = None) -> dict:
    p = Project(root)
    meta = step_voice(p, force)
    tr = step_transcript(p, meta, force)
    plan = step_plan(p, tr, force)
    step_audio(p, plan, force)
    fmts = [normalize(f) for f in (formats or p.formats())]
    outs = [str(step_render(p, plan, f, preview=preview, workers=workers)) for f in fmts]
    covers = step_cover(p, plan, p.cfg.get("cover", {}).get("formats") or fmts)
    summary = {"videos": outs, "covers": covers, "plan": str(p.build / "plan.json")}
    write_json(p.build / "summary.json", summary)
    return summary


def require(cond: bool, msg: str):
    if not cond:
        raise MotionError(msg)
