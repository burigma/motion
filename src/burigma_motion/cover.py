"""Separate cover image (thumbnail) per format, never baked into the video.

For 9:16 the title is kept inside the centered 4:5 crop (profile grid preview),
at least 60 px from its edges, and a 4:5 preview PNG is written for checking.
"""

from __future__ import annotations

from pathlib import Path

from .components import three_d
from .components.background import Background
from .components.mascot import Mascot
from .engine.canvas import Canvas
from .engine.context import Ctx
from .engine.text import TextBlock
from .formats import Layout, file_tag
from .util import mix, upper


def make_cover(plan: dict, brand: dict, fmt: str, title: str, out_dir: Path, name: str) -> dict:
    L = Layout(fmt)
    style = plan.get("style", {})
    ctx = Ctx(L, brand, lang=plan.get("language", "en"), style=style, seed=int(plan.get("seed", 0)),
              mascot=bool(plan.get("mascot", True)))
    tone = ctx.tone("accent" if plan["scenes"][0].get("tone") != "accent" else "dark")
    cv = Canvas(L.W, L.H)
    Background(ctx, style.get("motif", "grid"), int(plan.get("seed", 0))).draw(cv, 1.7, tone)
    u = ctx.u
    W, H = L.W, L.H
    # title region: for 9:16 use the 4:5 center crop minus 60 px margins (and the side safe margins)
    if fmt == "9:16":
        crop_h = W * 5 / 4
        cy0 = (H - crop_h) / 2
        region = (max(L.sx0, 60), cy0 + 60, min(L.sx1, W - 60), cy0 + crop_h - 60)
    else:
        region = L.safe
    rx0, ry0, rx1, ry1 = region
    rh = ry1 - ry0
    words = (upper(title, ctx.lang) if style.get("case") == "upper" else title).split()
    tb = TextBlock(words, ctx.fonts, "display", (rx0, ry0 + rh * 0.42, rx1, ry1 - rh * 0.04), u * 17, max_lines=4,
                   line_gap=1.02, valign="center")
    # hero visual above the title
    hero_c = ((rx0 + rx1) / 2, ry0 + rh * 0.2)
    hs = rh * 0.36
    m = Mascot(ctx)
    cv.glow(hero_c[0], hero_c[1], hs * 0.8, tone["accent2"], opacity=0.35)
    if m.enabled:
        m.draw(cv, 0.6, hero_c[0], hero_c[1], hs, poses=[(0, "cheer")], enter=None, talking=False, look=(0, 0.4))
    else:
        three_d.draw_mesh(cv, "icosahedron", hero_c[0], hero_c[1], hs, 0.6, 0.7, 0.1, **three_d.palette_for(tone))
    key = max(range(len(words)), key=lambda i: len(words[i])) if words else -1
    for pl in tb.placed:
        col = tone["text"]
        if pl.index == key:
            pad = tb.size * 0.14
            cv.rect(pl.x - pad, pl.baseline - tb.cap - pad, pl.x + pl.w + pad, pl.baseline + pad * 0.9, tone["accent"],
                    r=tb.size * 0.12)
            col = tone["on_accent"]
        cv.text(pl.text, pl.x, pl.baseline, tb.font_path, tb.size, col, anchor=(0, 1))
    if brand.get("name"):
        cv.text(brand["name"], (rx0 + rx1) / 2, tb.ink[3] + u * 6, ctx.fonts.paths["bold"], u * 4.5,
                mix(tone["text"], tone["bg0"], 0.25))
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}_cover_{file_tag(fmt)}.png"
    cv.img.save(path)
    res = {"cover": str(path), "title_box": [round(v) for v in tb.ink]}
    if fmt == "9:16":
        crop_h = int(W * 5 / 4)
        y0 = (H - crop_h) // 2
        prev = out_dir / f"{name}_cover_{file_tag(fmt)}_4x5_preview.png"
        cv.img.crop((0, y0, W, y0 + crop_h)).save(prev)
        x0, ty0, x1, ty1 = tb.ink
        ok = x0 >= 60 and x1 <= W - 60 and ty0 >= y0 + 60 and ty1 <= y0 + crop_h - 60
        res.update({"preview_4x5": str(prev), "title_inside_4x5": bool(ok)})
    return res
