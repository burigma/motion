"""BURIGMA Motion installer.

    python install.py                 # check deps, pip-install the toolkit, install skills for Claude Code + Codex
    python install.py --agent claude  # only Claude Code   (~/.claude/skills/burigma-motion)
    python install.py --agent codex   # only Codex         (~/.agents/skills/burigma-motion)
    python install.py --skip-pip      # do not touch the Python environment
    python install.py --venv          # create ./.venv and install there (Debian/Ubuntu, Homebrew Python)
    python install.py --dry-run       # show what would happen

Nothing is downloaded except the two Python packages (Pillow, NumPy) if missing.
FFmpeg must be installed by you (the doctor prints the command for your OS).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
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


def externally_managed() -> bool:
    """PEP 668: system Pythons on Debian/Ubuntu and Homebrew refuse `pip install` outside a virtual env."""
    if sys.prefix != sys.base_prefix:
        return False
    return (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").is_file()


def venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


VENV_HINT = r"""
This Python is managed by your OS / package manager (PEP 668), so pip will not install into it.
Use a virtual environment instead:

    python3 install.py --venv          # creates ./.venv and installs there
    # then run the toolkit as  .venv/bin/burigma-motion  (Windows: .venv\Scripts\burigma-motion)
    # or activate it first:    source .venv/bin/activate
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Install BURIGMA Motion")
    ap.add_argument("--agent", choices=["claude", "codex", "both", "none"], default="both")
    ap.add_argument("--skip-pip", action="store_true")
    ap.add_argument("--venv", action="store_true", help="create ./.venv and install the toolkit there")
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

    py = sys.executable
    if a.venv:
        venv = ROOT / ".venv"
        if not venv_python(venv).exists():
            do(f"create virtual environment {venv}", lambda: subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True))
        py = str(venv_python(venv))
    elif not a.skip_pip and externally_managed():
        print(VENV_HINT)
        return 1

    if not a.skip_pip:
        spec = str(ROOT) + ("[whisper]" if a.whisper else "")
        try:
            do(f"pip install -e {spec}", lambda: subprocess.run([py, "-m", "pip", "install", "-e", spec], check=True))
        except subprocess.CalledProcessError:
            print("\npip install failed (see above)." + (VENV_HINT if not a.venv else ""))
            return 1

    for dst in targets(a.agent, Path(a.home)):
        def copy(dst=dst):
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(SKILL, dst)
            (dst / "TOOLKIT_PATH.txt").write_text(str(ROOT), encoding="utf-8")
        do(f"install skill -> {dst}", copy)

    if not a.dry_run:
        print()
        if py != sys.executable:     # run the doctor inside the virtual environment
            rc = subprocess.run([py, "-m", "burigma_motion", "doctor"]).returncode
            print(f"\nToolkit command: {Path(py).parent / 'burigma-motion'}")
            return rc
        sys.path.insert(0, str(ROOT / "src"))
        from burigma_motion.doctor import check
        return 0 if check() else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
