"""Style packs and the cross-video history that keeps videos from looking alike."""

from __future__ import annotations

import os
import time
from pathlib import Path

from ..util import read_json, write_json

PACKS: dict[str, dict] = {
    "pulse":  {"motif": "dots", "entrance": "pop", "emphasis": "box", "case": "sentence",
               "transitions": ["iris", "wipe_up", "flash"], "bpm": 116, "mood": "bright", "energy": 0.75,
               "tones": ["dark", "light", "dark", "accent"], "keywords": ["fun", "playful", "eğlenceli", "kids", "friendly", "samimi"]},
    "grid":   {"motif": "grid", "entrance": "rise", "emphasis": "underline", "case": "sentence",
               "transitions": ["wipe_left", "blinds", "wipe_up"], "bpm": 104, "mood": "tech", "energy": 0.65,
               "tones": ["dark", "dark", "light", "dark"], "keywords": ["tech", "code", "ai", "software", "teknoloji", "yazılım", "yapay"]},
    "orbit":  {"motif": "orbs", "entrance": "fade", "emphasis": "color", "case": "sentence",
               "transitions": ["iris", "diagonal", "wipe_up"], "bpm": 92, "mood": "calm", "energy": 0.45,
               "tones": ["dark", "light", "light", "dark"], "keywords": ["calm", "sakin", "health", "sağlık", "mindful", "soft", "yumuşak"]},
    "bold":   {"motif": "diagonal", "entrance": "slide", "emphasis": "box", "case": "upper",
               "transitions": ["diagonal", "wipe_up", "flash"], "bpm": 124, "mood": "punchy", "energy": 0.9,
               "tones": ["accent", "dark", "dark", "light"], "keywords": ["energetic", "hype", "enerjik", "fast", "hızlı", "sport", "spor", "viral"]},
    "signal": {"motif": "waves", "entrance": "scramble", "emphasis": "box", "case": "sentence",
               "transitions": ["blinds", "wipe_down", "iris"], "bpm": 110, "mood": "tech", "energy": 0.7,
               "tones": ["dark", "accent", "dark", "light"], "keywords": ["data", "veri", "security", "güvenlik", "crypto", "network", "ağ"]},
    "radar":  {"motif": "rings", "entrance": "drop", "emphasis": "underline", "case": "sentence",
               "transitions": ["iris", "wipe_right", "blinds"], "bpm": 100, "mood": "bright", "energy": 0.6,
               "tones": ["light", "dark", "light", "accent"], "keywords": ["science", "bilim", "space", "uzay", "explain", "açıkla", "learn", "öğren"]},
    "beam":   {"motif": "rays", "entrance": "stretch", "emphasis": "box", "case": "upper",
               "transitions": ["flash", "diagonal", "wipe_left"], "bpm": 120, "mood": "punchy", "energy": 0.85,
               "tones": ["accent", "dark", "light", "dark"], "keywords": ["launch", "lansman", "news", "haber", "announce", "duyuru", "new", "yeni"]},
}


def history_path() -> Path:
    base = os.environ.get("BURIGMA_MOTION_HOME") or str(Path.home() / ".burigma_motion")
    return Path(base) / "history.json"


def load_history() -> list[dict]:
    try:
        return read_json(history_path(), default={"videos": []}).get("videos", [])[-20:]
    except Exception:
        return []


def record(plan: dict):
    """Remember this video's style and scene variants so the next plan avoids them."""
    videos = load_history()
    sig = [f"{s['type']}/{s.get('variant', '')}" for s in plan["scenes"]]
    entry = {"time": int(time.time()), "project": plan.get("project", ""), "pack": plan["style"].get("pack"), "signature": sig}
    videos = [v for v in videos if v.get("project") != entry["project"]] + [entry]
    try:
        write_json(history_path(), {"videos": videos[-20:]})
    except OSError:
        pass


def usage(history: list[dict]) -> tuple[dict, dict]:
    """Recency-weighted usage counts of packs and of type/variant pairs."""
    packs, variants = {}, {}
    for age, v in enumerate(reversed(history)):
        w = 1.0 / (1 + age * 0.5)
        packs[v.get("pack")] = packs.get(v.get("pack"), 0) + w
        for s in v.get("signature", []):
            variants[s] = variants.get(s, 0) + w / max(1, len(v.get("signature", [])) / 4)
    return packs, variants
