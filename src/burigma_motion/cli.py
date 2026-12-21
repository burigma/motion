"""Command line: `burigma-motion <command>` (or `python -m burigma_motion <command>`)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import __version__
from .util import MotionError

REPO = Path(__file__).resolve().parents[2]


def _proj(a):
    from .project import Project
    return Project(a.project)


def cmd_doctor(a):
    from .doctor import check
    return 0 if check() else 1


def cmd_new(a):
    from .project import create
    f = create(a.project, voice=a.voice, script=a.script, brand=a.brand, prompt=a.prompt or "",
               formats=a.formats.split(",") if a.formats else None, language=a.lang)
    print(f"created {f}\nnext: put your voiceover at the 'voice' path, optional script.txt, then: burigma-motion make {a.project}")


def cmd_brand(a):
    from .brand import brand_from_image
    b = brand_from_image(a.image, a.name, a.out)
    print(json.dumps(b["colors"], indent=2))
    print(f"wrote {a.out} — check the colors by eye and adjust.")


def cmd_voice(a):
    from . import pipeline as P
    p = _proj(a)
    m = P.step_voice(p, force=True)
    P.step_transcript(p, m, force=True)


def cmd_plan(a):
    from . import pipeline as P
    p = _proj(a)
    m = P.step_voice(p)
    tr = P.step_transcript(p, m)
    P.step_plan(p, tr, force=True if a.force or a.seed is not None else False, seed=a.seed)
    print(f"plan: {p.build / 'plan.json'}")


def cmd_audio(a):
    from . import pipeline as P
    from .util import read_json
    p = _proj(a)
    P.step_audio(p, read_json(p.build / "plan.json"), force=True)


def cmd_render(a):
    from . import pipeline as P
    from .util import read_json
    p = _proj(a)
    plan = read_json(p.build / "plan.json")
    P.step_audio(p, plan)
    for f in (a.format.split(",") if a.format else p.formats()):
        out = P.step_render(p, plan, f, preview=a.preview, workers=a.workers, t0=a.t0, t1=a.t1)
        print(f"OK {out}")


def cmd_frames(a):
    from . import pipeline as P
    from .brand import load_brand
    from .engine.render import contact_sheet
    from .formats import file_tag, normalize
    from .util import read_json
    p = _proj(a)
    plan = read_json(p.build / "plan.json")
    if a.at:
        times = [float(x) for x in a.at.split(",")]
    else:  # each scene near its end (everything spoken is on screen), plus the very last frame
        times = [round(s["start"] + (s["end"] - s["start"]) * 0.82, 2) for s in plan["scenes"]] +                 [round(plan["duration"] - 0.05, 2)]
    fmt = normalize(a.format or p.formats()[0])
    out = Path(a.out) if a.out else p.out / f"{p.name}_{file_tag(fmt)}_frames.png"
    contact_sheet(plan, load_brand(p.brand_file()), fmt, times, out, envelope=P.envelope(p, plan), scale=a.scale)
    print(f"OK {out}")


def cmd_cover(a):
    from . import pipeline as P
    from .util import read_json
    p = _proj(a)
    P.step_cover(p, read_json(p.build / "plan.json"), a.format.split(",") if a.format else p.formats(), a.title)


def cmd_make(a):
    from .pipeline import make
    s = make(a.project, preview=a.preview, formats=a.format.split(",") if a.format else None, force=a.force,
             workers=a.workers)
    print("\nDone.")
    for v in s["videos"]:
        print("  video:", v)
    for c in s["covers"]:
        print("  cover:", c["cover"])


def cmd_catalog(a):
    from .audio.synth import SFX_KINDS as SFX
    from .components.background import MOTIFS
    from .components.kinetic import EMPHASIS, ENTRANCES
    from .components.mascot import POSES
    from .components.transitions import TRANSITIONS
    from .formats import FORMATS
    from .plan.styles import PACKS
    from .scenes import catalog
    print(json.dumps({
        "scenes": catalog(), "style_packs": list(PACKS), "motifs": list(MOTIFS), "entrances": list(ENTRANCES),
        "emphasis": list(EMPHASIS), "transitions": list(TRANSITIONS), "sfx": list(SFX), "mascot_poses": list(POSES),
        "formats": list(FORMATS), "tones": ["dark", "light", "accent"],
    }, indent=2))


def cmd_demo(a):
    out = Path(a.out).resolve()
    src = REPO / "examples" / "demo"
    if not src.is_dir():
        raise MotionError(f"demo sources not found at {src}")
    out.mkdir(parents=True, exist_ok=True)
    for f in ("project.json", "script.txt", "brand.json"):
        if not (out / f).exists():
            shutil.copy2(src / f, out / f)
    voice = out / "voice.wav"
    if not voice.exists():
        sys.path.insert(0, str(src))
        from make_voice import synthesize  # type: ignore
        synthesize((out / "script.txt").read_text(encoding="utf-8"), voice)
    a.project = str(out)
    a.force = False
    cmd_make(a)


def cmd_film(a):
    from .motion.film import film_frames, render_film
    if a.frames:
        times = [float(x) for x in a.frames.split(",")]
        out = Path(a.out) if a.out else Path(a.script).resolve().parent / "out" / "frames.png"
        print("OK", film_frames(a.script, times, out, scale=a.scale))
        return
    render_film(a.script, a.out, preview=a.preview, workers=a.workers, t0=a.t0, t1=a.t1)


def cmd_fonts(a):
    from .motion import fontpack
    if a.install:
        for f in fontpack.install(a.install):
            print("installed", f)
    print(json.dumps(fontpack.status(), indent=2))


def cmd_brandmark(a):
    from .brandmark import save_png
    save_png(a.out, a.size, a.background)
    print("OK", a.out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="burigma-motion", description="Voiceover -> animated social video, rendered locally.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, project=True):
        s = sub.add_parser(name, help=help_)
        if project:
            s.add_argument("project", help="project folder (contains project.json)")
        s.set_defaults(fn=fn)
        return s

    add("doctor", cmd_doctor, "check dependencies", project=False)
    s = add("new", cmd_new, "create a project folder")
    s.add_argument("--voice"); s.add_argument("--script"); s.add_argument("--brand"); s.add_argument("--prompt")
    s.add_argument("--formats", help="comma list: 9:16,16:9,4:5,1:1"); s.add_argument("--lang", default="en")
    s = add("brand", cmd_brand, "derive a brand.json palette from a logo/screenshot", project=False)
    s.add_argument("image"); s.add_argument("--name", required=True); s.add_argument("--out", default="brand.json")
    add("voice", cmd_voice, "clean + speed up the voiceover and build the timed transcript")
    s = add("plan", cmd_plan, "write build/plan.json (time-coded storyboard)")
    s.add_argument("--force", action="store_true", help="overwrite an existing plan")
    s.add_argument("--seed", type=int, help="new seed -> a different visual plan")
    add("audio", cmd_audio, "synthesize music/SFX and mix (−14 LUFS)")
    s = add("render", cmd_render, "render MP4(s) from the plan")
    s.add_argument("--format"); s.add_argument("--preview", action="store_true", help="half size, 15 fps")
    s.add_argument("--from", dest="t0", type=float); s.add_argument("--to", dest="t1", type=float)
    s.add_argument("--workers", type=int)
    s = add("frames", cmd_frames, "contact sheet PNG of chosen moments (fast visual check)")
    s.add_argument("--at", help="comma list of seconds"); s.add_argument("--format"); s.add_argument("--out")
    s.add_argument("--scale", type=float, default=0.4)
    s = add("cover", cmd_cover, "render cover PNG(s)")
    s.add_argument("--format"); s.add_argument("--title")
    s = add("make", cmd_make, "run every step: voice -> plan -> audio -> render -> cover")
    s.add_argument("--format"); s.add_argument("--preview", action="store_true"); s.add_argument("--force", action="store_true")
    s.add_argument("--workers", type=int)
    add("catalog", cmd_catalog, "list scene types, variants, styles, transitions, sfx, poses (JSON)", project=False)
    s = add("demo", cmd_demo, "build the original example video end to end", project=False)
    s.add_argument("--out", default="demo-output"); s.add_argument("--format"); s.add_argument("--preview", action="store_true")
    s.add_argument("--workers", type=int)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    s = add("film", cmd_film, "render a custom film script (V2 engine, voice optional)", project=False)
    s.add_argument("script", help="path to a film.py that defines `film = Film(...)`")
    s.add_argument("--out"); s.add_argument("--preview", action="store_true", help="half size, 30 fps")
    s.add_argument("--frames", help="comma list of seconds -> contact sheet PNG instead of a video")
    s.add_argument("--scale", type=float, default=0.35); s.add_argument("--workers", type=int)
    s.add_argument("--from", dest="t0", type=float); s.add_argument("--to", dest="t1", type=float)
    s = add("fonts", cmd_fonts, "list or install optional open-license fonts (e.g. --install inter)", project=False)
    s.add_argument("--install", choices=["inter"])
    s = add("brandmark", cmd_brandmark, "export the four-tile motif of the example films as PNG", project=False)
    s.add_argument("--out", default="burigma-motion-mark.png"); s.add_argument("--size", type=int, default=512)
    s.add_argument("--background")
    a = ap.parse_args(argv)
    try:
        return a.fn(a) or 0
    except MotionError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
