"""Brand kit: colors, fonts, logo, handle and mascot settings, plus derived tone palettes.

A brand is a small JSON file. Keep private brands (client logos, private mascots)
outside this repository or in the git-ignored `brands/` folder.
"""

from __future__ import annotations

import colorsys
import copy
from pathlib import Path

from .util import contrast, hex_rgb, mix, read_json, readable_on, rgb_hex, write_json

DEFAULT_BRAND = {
    "name": "BURIGMA Motion",
    "handle": "",
    "colors": {"dark": "#121527", "light": "#F3F0E8", "accent": "#FF5A36", "accent2": "#35D6A0", "ink": "#151822"},
    "fonts": {"display": None, "bold": None, "regular": None, "mono": None},
    "logo": None,
    "mascot": {
        "enabled": True, "name": "Bit", "shape": "capsule", "body": "#F3F0E8", "face": "#151822",
        "eyes": "#35D6A0", "accent": "#FF5A36", "antenna": True, "image": None,
    },
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif v is not None:
            out[k] = v
    return out


def load_brand(path: str | Path | None) -> dict:
    data = {}
    root = None
    if path:
        p = Path(path)
        data = read_json(p)
        root = p.parent
    b = _merge(DEFAULT_BRAND, data)
    # resolve relative asset paths against the brand file
    for key in ("logo",):
        if b.get(key) and root and not Path(b[key]).is_absolute():
            b[key] = str((root / b[key]).resolve())
    m = b.get("mascot") or {}
    if m.get("image") and root and not Path(m["image"]).is_absolute():
        m["image"] = str((root / m["image"]).resolve())
    for role, f in (b.get("fonts") or {}).items():
        if f and root and (root / f).is_file():
            b["fonts"][role] = str((root / f).resolve())
    return b


def tones(brand: dict) -> dict[str, dict]:
    """Three background tones the planner alternates between: dark, light, accent."""
    c = brand["colors"]
    dark, light, acc, acc2 = c["dark"], c["light"], c["accent"], c["accent2"]
    ink = c.get("ink") or dark

    def safe_accent(col, bg, minimum=2.6):
        k = 0.0
        out = hex_rgb(col)
        target = light if contrast(bg, light) > contrast(bg, ink) else ink
        while contrast(out, bg) < minimum and k < 0.9:
            k += 0.1
            out = mix(col, target, k)
        return out

    t_dark = {
        "name": "dark", "bg0": hex_rgb(dark), "bg1": mix(dark, acc, 0.14), "text": hex_rgb(light),
        "muted": mix(light, dark, 0.42), "accent": safe_accent(acc, dark), "accent2": safe_accent(acc2, dark),
        "surface": mix(dark, light, 0.09), "line": mix(dark, light, 0.13),
    }
    t_light = {
        "name": "light", "bg0": hex_rgb(light), "bg1": mix(light, acc2, 0.12), "text": hex_rgb(ink),
        "muted": mix(ink, light, 0.45), "accent": safe_accent(acc, light), "accent2": safe_accent(acc2, light, 2.0),
        "surface": mix(light, "#FFFFFF", 0.65), "line": mix(light, ink, 0.09),
    }
    on_acc = hex_rgb(readable_on(acc, light, ink))
    other = hex_rgb(ink) if on_acc == hex_rgb(light) else hex_rgb(light)
    t_acc = {
        "name": "accent", "bg0": hex_rgb(acc), "bg1": mix(acc, dark, 0.28), "text": on_acc,
        "muted": mix(on_acc, acc, 0.35), "accent": other, "accent2": safe_accent(acc2, acc, 1.8),
        "surface": mix(acc, on_acc, 0.12), "line": mix(acc, on_acc, 0.14),
    }
    for t in (t_dark, t_light, t_acc):
        t["on_accent"] = hex_rgb(readable_on(t["accent"], "#FFFFFF", "#111111"))
    return {"dark": t_dark, "light": t_light, "accent": t_acc}


def brand_from_image(image_path: str | Path, name: str, out: str | Path) -> dict:
    """Derive a starter brand palette from a logo or screenshot. Review the result by eye."""
    from PIL import Image

    im = Image.open(image_path).convert("RGBA")
    im.thumbnail((256, 256))
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    rgb = Image.alpha_composite(bg, im).convert("RGB")
    pal = rgb.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    counts = sorted(pal.getcolors(), reverse=True)
    raw = pal.getpalette()[: 8 * 3]
    cols = [tuple(raw[i * 3: i * 3 + 3]) for _, i in counts]

    def sat(c):
        h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
        return s * (1 - abs(l - 0.5) * 1.6)

    by_lum = sorted(cols, key=lambda c: sum(c))
    vivid = sorted(cols, key=sat, reverse=True)
    dark = by_lum[0] if sum(by_lum[0]) < 200 else mix(vivid[0], "#000000", 0.82)
    light = by_lum[-1] if sum(by_lum[-1]) > 600 else mix(vivid[0], "#FFFFFF", 0.9)
    acc = vivid[0]
    acc2 = next((c for c in vivid[1:] if abs(colorsys.rgb_to_hls(*(v / 255 for v in c))[0]
                                            - colorsys.rgb_to_hls(*(v / 255 for v in acc))[0]) > 0.12), mix(acc, light, 0.45))
    brand = _merge(DEFAULT_BRAND, {
        "name": name,
        "colors": {"dark": rgb_hex(dark), "light": rgb_hex(light), "accent": rgb_hex(acc), "accent2": rgb_hex(acc2),
                   "ink": rgb_hex(mix(dark, "#000000", 0.3))},
        "logo": str(Path(image_path).resolve()),
        "mascot": {"body": rgb_hex(light), "face": rgb_hex(mix(dark, "#000000", 0.3)), "eyes": rgb_hex(acc2),
                   "accent": rgb_hex(acc)},
    })
    write_json(out, brand)
    return brand
