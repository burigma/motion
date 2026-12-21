"""Optional font installer. Fonts are downloaded from their official release, never bundled.

    burigma-motion fonts --install inter     # Inter (SIL Open Font License 1.1) by Rasmus Andersson

Files go to ~/.burigma_motion/fonts/<name>/ together with the license text.
"""

from __future__ import annotations

import io
import shutil
import urllib.request
import zipfile

from .typo import fonts_home

PACKS = {
    "inter": {
        "url": "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip",
        "files": ["InterVariable.ttf", "InterVariable-Italic.ttf", "LICENSE.txt"],
        "license": "SIL Open Font License 1.1",
    },
}


def install(name: str) -> list[str]:
    pack = PACKS[name]
    dest = fonts_home() / name
    dest.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(pack["url"], headers={"User-Agent": "burigma-motion-font-installer"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    got = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            base = info.filename.rsplit("/", 1)[-1]
            if base in pack["files"] and base not in got:
                with z.open(info) as src, open(dest / base, "wb") as out:
                    shutil.copyfileobj(src, out)
                got.append(base)
    # the typography cache must see the new files
    from . import typo
    typo.resolve.cache_clear()
    typo.font.cache_clear()
    return [str(dest / g) for g in got]


def status() -> dict:
    home = fonts_home()
    return {n: sorted(p.name for p in (home / n).glob("*")) if (home / n).is_dir() else [] for n in PACKS}
