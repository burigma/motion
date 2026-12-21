"""BURIGMA Motion installer.

    python install.py                 # check deps, pip-install the toolkit, install skills for Claude Code + Codex
    python install.py --agent claude  # only Claude Code   (~/.claude/skills/burigma-motion)
    python install.py --agent codex   # only Codex         (~/.agents/skills/burigma-motion)
    python install.py --skip-pip      # do not touch the Python environment
    python install.py --dry-run       # show what would happen

Nothing is downloaded except the two Python packages (Pillow, NumPy) if missing.
FFmpeg must be installed by you (the doctor prints the command for your OS).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "skills" / "burigma-motion"


def targets(agent: str, home: Path) -> list[Path]:
    out = []
    if agent in ("claude", "both"):
        out.append(home / ".claude" / "skills" / "burigma-motion")
    if agent in ("codex", "both"):
        out.append(home / ".agents" / "skills" / "burigma-motion")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Install BURIGMA Motion")
    ap.add_argument("--agent", choices=["claude", "codex", "both", "none"], default="both")
    ap.add_argument("--skip-pip", action="store_true")
    ap.add_argument("--whisper", action="store_true", help="also install faster-whisper (optional)")
    ap.add_argument("--home", default=str(Path.home()), help="override the home folder (testing)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if sys.version_info < (3, 10):
        print("Python 3.10+ is required.")
        return 1

    def do(desc, fn):
        print(("[dry-run] " if a.dry_run else "") + desc)
        if not a.dry_run:
            fn()

    if not a.skip_pip:
        spec = str(ROOT) + ("[whisper]" if a.whisper else "")
        do(f"pip install -e {spec}",
           lambda: subprocess.run([sys.executable, "-m", "pip", "install", "-e", spec], check=True))

    for dst in targets(a.agent, Path(a.home)):
        def copy(dst=dst):
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(SKILL, dst)
            (dst / "TOOLKIT_PATH.txt").write_text(str(ROOT), encoding="utf-8")
        do(f"install skill -> {dst}", copy)

    if not a.dry_run:
        sys.path.insert(0, str(ROOT / "src"))
        from burigma_motion.doctor import check
        print()
        return 0 if check() else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
