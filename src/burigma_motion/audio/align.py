"""Transcript with timings for the processed voice.

Sources, in order of preference for `mode="auto"`:
  * whisper  – faster-whisper word timestamps (optional extra, runs locally, no API key)
  * script   – the known script aligned to detected speech: sentence boundaries snap to
               pauses, words are spread over speech time by length (pauses are skipped)
  * phrases  – no text: timed phrases only (the agent should then write the words)
"""

from __future__ import annotations

import re
from pathlib import Path

from ..util import write_json

SENT_RE = re.compile(r"[^.!?…\n]+[.!?…]*", re.U)


def split_sentences(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out += [s.strip() for s in SENT_RE.findall(line) if s.strip()]
    return out


def word_weight(w: str) -> float:
    core = re.sub(r"[^\w%]", "", w, flags=re.U)
    digits = sum(c.isdigit() for c in core)
    vowels = len(re.findall(r"[aeıioöuüAEIİOÖUÜyY]", core))
    return 1.2 + max(vowels, len(core) / 3) + digits * 1.3 + (0.6 if w[-1:] in ",;:" else 0)


class SpeechAxis:
    """Concatenated speech time (pauses removed) ↔ real time."""

    def __init__(self, phrases: list[list[float]]):
        self.ph = phrases
        self.total = sum(b - a for a, b in phrases)

    def real(self, s: float) -> float:
        acc = 0.0
        for a, b in self.ph:
            if s <= acc + (b - a):
                return a + (s - acc)
            acc += b - a
        return self.ph[-1][1] if self.ph else s

    def speech(self, t: float) -> float:
        acc = 0.0
        for a, b in self.ph:
            if t < a:
                return acc
            if t <= b:
                return acc + t - a
            acc += b - a
        return acc


def align_script(sentences: list[str], phrases: list[list[float]], duration: float,
                 pause_lengths: list[float] | None = None) -> list[dict]:
    """Place sentence boundaries on detected pauses with dynamic programming.

    Cost = how far each sentence's speech length is from its share of the text,
    minus a bonus for ending on a long pause (sentence ends pause longer than commas)."""
    if not phrases:
        phrases = [[0.0, duration]]
    ax = SpeechAxis(phrases)
    n = len(sentences)
    weights = [sum(word_weight(w) for w in s.split()) for s in sentences]
    W = sum(weights) or 1
    exp = [ax.total * w / W for w in weights]
    gaps = [ax.speech(p[0]) for p in phrases[1:]]
    plen = list(pause_lengths or [0.3] * len(gaps))[: len(gaps)]
    plen += [0.3] * (len(gaps) - len(plen))
    P = [0.0] + gaps + [ax.total]
    m = len(P) - 1
    if n == 0:
        return []
    if m < n:  # fewer pauses than sentences: proportional placement
        bounds, acc = [0.0], 0.0
        for e in exp[:-1]:
            acc += e
            bounds.append(acc)
        bounds.append(ax.total)
    else:
        INF = float("inf")
        dp = [[INF] * (m + 1) for _ in range(n + 1)]
        bk = [[0] * (m + 1) for _ in range(n + 1)]
        dp[0][0] = 0.0
        for i in range(1, n + 1):
            for k in range(i, m + 1 - (n - i)):
                bonus = 0.0 if k == m else min(1.2, plen[k - 1]) * 0.9
                best, arg = INF, 0
                for k0 in range(i - 1, k):
                    if dp[i - 1][k0] == INF:
                        continue
                    ln = P[k] - P[k0]
                    c = dp[i - 1][k0] + ((ln - exp[i - 1]) / max(exp[i - 1], 0.4)) ** 2
                    if c < best:
                        best, arg = c, k0
                dp[i][k], bk[i][k] = best - bonus, arg
        ks, k = [m], m
        for i in range(n, 0, -1):
            k = bk[i][k]
            ks.append(k)
        bounds = [P[k] for k in reversed(ks)]
    out = []
    for si, s in enumerate(sentences):
        a, b = bounds[si], bounds[si + 1]
        toks = s.split()
        ww = [word_weight(t) for t in toks]
        tw = sum(ww) or 1
        words, c = [], a
        for tok, w in zip(toks, ww):
            d = (b - a) * w / tw
            words.append({"text": tok, "start": round(ax.real(c + 0.02), 3), "end": round(ax.real(c + d - 0.02), 3)})
            c += d
        out.append({"text": s, "start": round(ax.real(a), 3), "end": round(ax.real(b - 1e-4), 3), "words": words})
    return out


def whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def transcribe_whisper(wav: Path, language: str | None, model: str = "small") -> list[dict]:
    import tempfile

    from faster_whisper import WhisperModel

    from ..util import ff
    from . import read_wav

    # decode with our ffmpeg (avoids PyAV version issues) and hand Whisper a 16 kHz array
    with tempfile.TemporaryDirectory() as td:
        w16 = Path(td) / "w16.wav"
        ff("-i", str(wav), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(w16))
        audio, _ = read_wav(w16)
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, language=language, word_timestamps=True, beam_size=5, vad_filter=False)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
    # regroup into sentences by punctuation
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?…]$", w["text"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"text": " ".join(w["text"] for w in ws), "start": ws[0]["start"], "end": ws[-1]["end"], "words": ws}
            for ws in out if ws]


def build_transcript(build: Path, voice_meta: dict, script_text: str | None, mode: str = "auto",
                     language: str | None = None, whisper_model: str = "small") -> dict:
    wav = build / "voice_clean.wav"
    src = "phrases"
    sentences: list[dict]
    if mode == "whisper" or (mode == "auto" and not script_text and whisper_available()):
        sentences = transcribe_whisper(wav, language, whisper_model)
        src = "whisper"
    elif script_text and mode in ("auto", "script"):
        sentences = align_script(split_sentences(script_text), voice_meta["phrases"], voice_meta["duration"],
                                 voice_meta.get("pause_lengths"))
        src = "script"
    else:
        sentences = [{"text": "", "start": a, "end": b, "words": []} for a, b in voice_meta["phrases"]]
    data = {"source": src, "duration": voice_meta["duration"], "sentences": sentences}
    write_json(build / "transcript.json", data)
    return data
