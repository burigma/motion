"""Generate the demo voiceover locally with the operating system's text-to-speech.

The generated file is NOT committed (see .gitignore): it is rebuilt on each machine,
so the repository ships no third-party voice audio. Natural pauses between sentences
are added on purpose so the pause-trimming step has something to do.

    python examples/demo/make_voice.py examples/demo/script.txt voice.wav

Windows: System.Speech (SAPI) · macOS: `say` · Linux: `espeak-ng`.
You can always replace voice.wav with your own recording.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape


def _sentences(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def _ffmpeg() -> str:
    try:
        from burigma_motion.util import ffmpeg
        return ffmpeg()
    except Exception:
        return shutil.which("ffmpeg") or "ffmpeg"


def synthesize(text: str, out: str | Path, pause_ms: int = 750) -> Path:
    out = Path(out).resolve()
    lines = _sentences(text)
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "tts_raw"
        if sys.platform == "win32":
            ssml = ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
                    + "".join(f'{escape(s)}<break time="{pause_ms}ms"/>' for s in lines) + "</speak>")
            sf = Path(td) / "s.xml"
            sf.write_text(ssml, encoding="utf-8")
            raw = raw.with_suffix(".wav")
            q = lambda p: "'" + str(p).replace("'", "''") + "'"  # PowerShell single-quoted literal  # noqa: E731
            ps = ("Add-Type -AssemblyName System.Speech;"
                  "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                  "$s.Rate = 1;"
                  f"$s.SetOutputToWaveFile({q(raw)});"
                  f"$s.SpeakSsml([IO.File]::ReadAllText({q(sf)}));"
                  "$s.Dispose()")
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], check=True)
        elif shutil.which("say"):
            raw = raw.with_suffix(".aiff")
            body = " ".join(f"{s} [[slnc {pause_ms}]]" for s in lines)
            subprocess.run(["say", "-o", str(raw), body], check=True)
        elif shutil.which("espeak-ng") or shutil.which("espeak"):
            raw = raw.with_suffix(".wav")
            exe = shutil.which("espeak-ng") or shutil.which("espeak")
            subprocess.run([exe, "-v", "en-us", "-s", "165", "-g", str(pause_ms // 10), "-w", str(raw), " ".join(lines)],
                           check=True)
        else:
            raise SystemExit("No text-to-speech engine found. Record the script yourself and save it as voice.wav.")
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-ac", "1", "-ar", "48000",
                        str(out)], check=True)
    print(f"voice: {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
    synthesize(Path(sys.argv[1]).read_text(encoding="utf-8"), sys.argv[2])
