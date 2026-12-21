"""Automatic scene planning from a timed transcript.

Output is plan.json: a fully explicit, editable, time-coded storyboard. The agent
(Claude Code / Codex) is expected to read it, improve it (scene types, variants,
emphasis words, tones, cues) and re-render. The renderer only follows the plan.
"""

from __future__ import annotations

import re

from ..components import three_d
from ..scenes import catalog
from ..util import rng as make_rng
from ..util import stable_hash
from .styles import PACKS, load_history, usage

TAIL = 0.9          # seconds of moving close after the last word
VOICE_OFFSET = 0.15
TRANSITION = 0.4

STOP = set("""a an the and or but if then so to of in on at for with by from is are was were be been it its this that these
those you your we our they their i me my he she his her as not no do does did can will just than into about more most very
that's it's i'm you're we're they're don't can't won't let's here's what's there's all
bir ve veya ile de da mi mı mu mü bu şu o için gibi çok daha en ama fakat ki ne ise olan olarak her hem diye kadar sonra önce
""".split())

COMPARE = [r"\binstead of\b", r"\brather than\b", r"\bvs\.?\b", r"\bversus\b", r"\byerine\b", r"\bkarşı(?:sında)?\b",
           r"\bnot\b", r"\bdeğil\b", r"\bbut\b", r"\bama\b", r"\bfakat\b"]
FIRST_BETTER = {"instead", "rather", "yerine"}
GREETING = re.compile(r"\b(hi|hello|hey|merhaba|selam)\b", re.I)


def _norm(w: str) -> str:
    return re.sub(r"[^\w%]", "", w.lower(), flags=re.U)


STOP = {_norm(w) for w in STOP}


# ------------------------------------------------------------------ units
def _units(sentences: list[dict]) -> list[dict]:
    units = []
    for s in sentences:
        words = s.get("words") or []
        if not words:
            units.append({"text": s.get("text", ""), "start": s["start"], "end": s["end"], "words": []})
            continue
        chunks = [words]
        while True:
            longest = max(chunks, key=lambda c: (c[-1]["end"] - c[0]["start"]) + len(c) * 0.1)
            if (longest[-1]["end"] - longest[0]["start"] <= 4.8 and len(longest) <= 14) or len(longest) < 6:
                break
            mid = len(longest) // 2
            cands = [i for i in range(2, len(longest) - 2) if longest[i - 1]["text"][-1:] in ",;:—-"
                     or _norm(longest[i]["text"]) in ("and", "but", "so", "then", "ve", "ama", "yani", "sonra", "because", "çünkü")]
            cut = min(cands, key=lambda i: abs(i - mid)) if cands else mid
            k = chunks.index(longest)
            chunks[k:k + 1] = [longest[:cut], longest[cut:]]
        for c in chunks:
            units.append({"text": " ".join(w["text"] for w in c), "start": c[0]["start"], "end": c[-1]["end"], "words": c})
    # the hook should read as one beat of ~2 s: absorb short follow-ups
    while len(units) > 2 and units[0]["end"] - units[0]["start"] < 1.8 and units[1]["end"] - units[0]["start"] < 3.6:
        a, b = units[0], units.pop(1)
        a.update(text=a["text"] + " " + b["text"], end=b["end"], words=a["words"] + b["words"])
    # merge very short units into a neighbour (never into the hook or the outro)
    merged = []
    for i, u in enumerate(units):
        short = u["end"] - u["start"] < 1.0
        if short and len(merged) > 1 and i < len(units) - 1:
            m = merged[-1]
            m.update(text=m["text"] + " " + u["text"], end=u["end"], words=m["words"] + u["words"])
        else:
            merged.append(dict(u))
    return merged


# ------------------------------------------------------------------ classify
def _classify(u: dict, i: int, n: int) -> tuple[str, dict]:
    text = u["text"]
    toks = [w["text"] for w in u["words"]] or text.split()
    low = text.lower()
    if i == 0:
        return "hook", {}
    if i == n - 1:
        return "outro", {}
    if text.strip().endswith("?"):
        return "question", {}
    if GREETING.search(text):
        return "statement", {"greeting": True}
    if any(re.search(r"\d", t) for t in toks):
        return "stat", {}
    for pat in COMPARE:
        m = re.search(pat, low)
        if not m:
            continue
        # find the marker's word index
        before = len(low[: m.start()].split())
        marker_len = len(m.group(0).split())
        if before >= 1 and len(toks) - before - marker_len >= 1:
            better = "left" if m.group(0).split()[0] in FIRST_BETTER else None
            if m.group(0) in ("but", "ama", "fakat", "not", "değil") and (before < 2 or len(toks) - before - marker_len < 2):
                continue
            if m.group(0) in ("but", "ama", "fakat"):
                better = "right"
            return "compare", {"split": before, "drop": list(range(before, before + marker_len)), "better": better}
    # list: colon or 2+ commas / conjunction-separated short items
    seps = [k for k, t in enumerate(toks) if t.endswith(",") or t.endswith(";")]
    colon = next((k for k, t in enumerate(toks) if t.endswith(":")), None)
    if len(seps) >= 2 or (colon is not None and len(seps) >= 1):
        start = (colon + 1) if colon is not None else 0
        items, a = [], start
        for k in range(start, len(toks)):
            last = toks[k].endswith((",", ";")) or k == len(toks) - 1
            nxt = _norm(toks[k + 1]) if k + 1 < len(toks) else ""
            if last or (nxt in ("and", "or", "ve", "veya") and k + 2 < len(toks) and k > a):
                items.append([a, k + 1])
                a = k + 1
        for it in items:  # drop a leading "and"/"or" from an item
            if it[1] - it[0] > 1 and _norm(toks[it[0]]) in ("and", "or", "ve", "veya"):
                it[0] += 1
        items = [it for it in items if it[1] > it[0]]
        if 2 <= len(items) <= 6:
            return "list", {"items": items, "title_words": start}
    return "statement", {}


def _emphasis(u: dict, k: int = 2) -> list[str]:
    toks = [w["text"] for w in u["words"]] or u["text"].split()
    scored = []
    for i, t in enumerate(toks):
        n = _norm(t)
        if not n or n in STOP:
            continue
        s = len(n) * 0.25 + (3 if re.search(r"\d", n) else 0) + (1.5 if t[:1].isupper() and i > 0 else 0)
        s += 1.0 if t.endswith(("!",)) else 0
        scored.append((s, i, n))
    scored.sort(reverse=True)
    return [n for _, _, n in sorted(scored[:k], key=lambda x: x[1])]


# ------------------------------------------------------------------ main
def make_plan(transcript: dict, project: dict, brand: dict, *, seed: int | None = None, history=None) -> dict:
    vis = project.get("visual", {})
    name = project.get("name", "video")
    prompt = project.get("prompt", "")
    seed = int(seed if seed is not None else (vis.get("seed") if vis.get("seed") is not None
                                              else stable_hash(name, prompt, transcript.get("duration")) % 100000))
    R = make_rng("plan", seed)
    hist = load_history() if history is None else history
    pack_use, var_use = usage(hist)
    mascot_on = bool(vis.get("mascot", True)) and bool((brand.get("mascot") or {}).get("enabled", True))
    use_3d = bool(vis.get("enable_3d", True))

    # ---- style pack: prompt keywords + seed, minus recent use
    if vis.get("style") in PACKS:
        pack_name = vis["style"]
    else:
        pl = prompt.lower()
        scores = {k: sum(2.0 for kw in p["keywords"] if kw in pl) + R.random() * 1.5 - 1.6 * pack_use.get(k, 0)
                  for k, p in PACKS.items()}
        pack_name = max(scores, key=scores.get)
    pack = PACKS[pack_name]

    units = _units(transcript["sentences"])
    if not units:
        units = [{"text": "", "start": 0.0, "end": max(2.0, transcript.get("duration", 2.0)), "words": []}]
    n = len(units)
    voice_end = transcript.get("duration", units[-1]["end"])
    duration = round(VOICE_OFFSET + voice_end + TAIL, 3)
    cat = catalog()

    scenes, last_variant, type_runs = [], {}, []
    used_3d = 0
    mascot_scenes = 0
    for i, u in enumerate(units):
        typ, data = _classify(u, i, n)
        # diversify plain statements
        if typ == "statement":
            prev = type_runs[-1] if type_runs else None
            nwords = len(u["words"]) or len(u["text"].split())
            if mascot_on and prev != "mascot" and (data.get("greeting") or (R.random() < 0.28 and mascot_scenes < 2)):
                typ = "mascot"
                mascot_scenes += 1
                pose = "wave" if GREETING.search(u["text"]) else R.choice(["point", "present", "shrug"])
                data = {"poses": [[0, pose], [round(min(1.2, (u["end"] - u["start"]) * 0.45), 2), "present"]]}
            elif use_3d and used_3d < 1 and prev != "object3d" and 3 <= nwords <= 12 and 0.25 < i / n < 0.85 and R.random() < 0.6:
                typ = "object3d"
                used_3d += 1
        if typ == "question" and mascot_on and R.random() < 0.5 and "mascot" not in type_runs[-1:]:
            variant_pool = ["bubble"]
        else:
            variant_pool = cat[typ]
        if typ == "object3d":
            variant_pool = list(three_d.SHAPES)
        if typ == "stat":
            toks = [w["text"] for w in u["words"]] or u["text"].split()
            nnum = sum(bool(re.search(r"\d", t)) for t in toks)
            pct = any("%" in t for t in toks)
            variant_pool = ["tally"] if nnum >= 2 else (["counter", "ring"] if pct else ["counter"])
        # pick the variant used least recently (this video + history), never the same twice in a row
        def score(v):
            s = var_use.get(f"{typ}/{v}", 0) * 1.3 + R.random()
            if last_variant.get(typ) == v:
                s += 5
            return s
        variant = min(variant_pool, key=score)
        last_variant[typ] = variant
        type_runs.append(typ)

        start = 0.0 if i == 0 else round(u["start"] + VOICE_OFFSET - 0.12, 3)
        spec = {
            "id": f"s{i + 1:02d}", "type": typ, "variant": variant, "start": start, "end": None,
            "text": u["text"],
            "words": [{"text": w["text"], "t": round(w["start"] + VOICE_OFFSET, 3)} for w in u["words"]],
            "emphasis": _emphasis(u, 1 if typ in ("hook", "stat") else 2),
            "data": data,
        }
        if typ == "statement" and mascot_on and R.random() < 0.35 and spec["variant"] != "terminal" \
                and not any(s.get("mascot") for s in scenes[-1:]):
            spec["mascot"] = {"pose": R.choice(["point", "present", "think"]), "side": R.choice(["left", "right"])}
        scenes.append(spec)

    for i, s in enumerate(scenes):
        s["end"] = scenes[i + 1]["start"] if i + 1 < n else duration
    # guarantee a minimum length so very short scenes don't flicker
    for i in range(1, n):
        if scenes[i]["start"] - scenes[i - 1]["start"] < 0.8:
            scenes[i]["start"] = round(scenes[i - 1]["start"] + 0.8, 3)
            scenes[i - 1]["end"] = scenes[i]["start"]

    # ---- tones: pack rhythm, never three identical in a row
    pattern = pack["tones"]
    off = R.randrange(len(pattern))
    for i, s in enumerate(scenes):
        if i == 0:
            s["tone"] = pattern[0]
        elif i == n - 1:
            s["tone"] = "accent" if scenes[i - 1]["tone"] != "accent" else "dark"
        else:
            s["tone"] = pattern[(i + off) % len(pattern)]
            if i >= 2 and scenes[i - 1]["tone"] == scenes[i - 2]["tone"] == s["tone"]:
                s["tone"] = "light" if s["tone"] != "light" else "dark"

    # ---- transitions
    fam = pack["transitions"]
    prev_tr = None
    for i, s in enumerate(scenes):
        if i == 0:
            s["transition"] = "cut"
            continue
        choices = [t for t in fam if t != prev_tr] or fam
        s["transition"] = R.choice(choices)
        prev_tr = s["transition"]

    # ---- music + sfx cues (snapped to the beat grid when close)
    bpm = pack["bpm"] + R.choice([-4, -2, 0, 2, 4])
    beat = 60 / bpm
    music = {"bpm": bpm, "mood": pack["mood"], "energy": pack["energy"], "root_hz": R.choice([98.0, 103.8, 110.0, 116.5]),
             "intro_end": scenes[0]["end"], "outro_start": scenes[-1]["start"]}
    cues = _cues(scenes, R, beat)

    plan = {
        "version": 1, "project": name, "language": project.get("language", "en"), "fps": int(project.get("fps", 30)),
        "duration": duration, "voice_offset": VOICE_OFFSET, "seed": seed, "enable_3d": use_3d, "mascot": mascot_on,
        "style": {"pack": pack_name, "motif": pack["motif"], "entrance": pack["entrance"], "emphasis": pack["emphasis"],
                  "case": vis.get("case") or pack["case"], "transition_dur": TRANSITION,
                  "overlays": {"handle": bool(vis.get("handle", False)), "progress": bool(vis.get("progress", False)),
                               "captions": bool(vis.get("captions", False))}},
        "music": music, "scenes": scenes, "cues": cues,
    }
    return plan


def _cues(scenes, R, beat) -> list[dict]:
    cues = []

    def add(t, kind, gain, prio):
        if t < 0:
            return
        g = round(t / beat) * beat
        if abs(g - t) < 0.07:
            t = g
        cues.append({"t": round(t, 3), "sfx": kind, "gain": gain, "prio": prio})

    swap = ["whoosh", "swish"]
    for i, s in enumerate(scenes):
        w = s["words"]
        t0 = w[0]["t"] if w else s["start"]
        if i == 0:
            add(max(0.02, t0), "impact", 0.24, 3)
            continue
        if s["type"] == "outro":
            add(s["start"], "riser", 0.14, 2)
            add(t0 + 0.25, "chime", 0.18, 3)
            continue
        if R.random() < 0.75:
            add(s["start"] - 0.18, swap[i % 2], 0.2, 2)
        if s["type"] == "stat":
            num = next((x["t"] for x in w if re.search(r"\d", x["text"])), t0)
            add(num + 0.8, "pop", 0.22, 2)
        elif s["type"] == "list":
            for k, (a, _) in enumerate((s.get("data") or {}).get("items", [])[:2]):
                if a < len(w):
                    add(w[a]["t"] - 0.05, "tick", 0.16, 1)
        elif s["type"] == "compare":
            sp = (s.get("data") or {}).get("split", 0)
            if sp < len(w):
                add(w[sp]["t"], "swish", 0.16, 1)
        elif s["type"] == "statement" and s["variant"] == "terminal":
            add(t0, "type", 0.14, 1)
        elif s["type"] in ("mascot", "question"):
            add(s["start"] + 0.1, "pop", 0.18, 1)
    # density cap: ≤ 22 per minute, keep the most important
    dur = max(1.0, scenes[-1]["end"])
    cap = max(4, int(22 * dur / 60))
    if len(cues) > cap:
        cues = sorted(sorted(cues, key=lambda c: -c["prio"])[:cap], key=lambda c: c["t"])
    # never the same effect twice in a row
    for a, b in zip(cues, cues[1:]):
        if a["sfx"] == b["sfx"] and a["sfx"] in ("whoosh", "swish"):
            b["sfx"] = "swish" if a["sfx"] == "whoosh" else "whoosh"
    for c in cues:
        c.pop("prio", None)
    return cues
