<p align="center"><img src="docs/media/logo.png" alt="BURIGMA logo" width="160"></p>

# BURIGMA Motion

**Motion design written in code by your coding agent, rendered on your machine.**

[![tests](https://github.com/burigma/motion/actions/workflows/tests.yml/badge.svg)](https://github.com/burigma/motion/actions/workflows/tests.yml)
![license: MIT](https://img.shields.io/badge/license-MIT-blue)
![python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

[![Frames from the BURIGMA Motion vertical showcase](docs/media/showcase-strip.jpg)](https://github.com/burigma/motion/releases/latest)

<sub>Frames from the 34-second vertical showcase (1080×1920, 60 fps, original score, no voiceover), made entirely
with this toolkit from [`examples/showcase/film.py`](examples/showcase/film.py). Watch it on the
[latest release](https://github.com/burigma/motion/releases/latest).</sub>

BURIGMA Motion is an open-source motion design toolkit for **Claude Code** and **Codex**. You describe the video;
the agent writes it as Python; the toolkit draws every frame with Pillow + NumPy, scores it with synthesized music
and sound effects, and encodes it with FFmpeg.

- **No browser, no localhost, no API key.** Renders run offline and are deterministic: every frame is a pure
  function of time and seed. Your agent works with the subscription you already have.
- **Your brand, not ours.** Colours, fonts, logos, product shots and a mascot come from your own `brand.json`
  and files. The BURIGMA look is just the default.
- **Every part is optional.** Voiceover, mascot, captions, music and sound effects can each be switched off.
  A film needs none of them; an explainer can run on a script alone.
- **License-clean output.** Music and SFX are synthesized from code. No third-party media ships with the toolkit.

## Two modes

| | **Film** (custom motion design) | **Explainer pipeline** (fast social videos) |
|---|---|---|
| Best for | launch films, promos, ads, logo reveals, kinetic typography, title cards | many short informative videos from a voice note or a script |
| Input | a brief; the agent writes `film.py` | `voice.wav` and/or `script.txt` + a prompt |
| You get | vector shapes and morphs, track mattes and layers, variable-font kinetic type with physics (drop, bounce, squash & stretch), letter-to-letter metamorphosis, goo, paint splashes, particles, textures, a perspective camera, extruded 3D, motion blur, an original score | trimmed and sped-up voice, word-timed kinetic type, a planned storyboard you can edit, optional mascot and captions, music bed and SFX, a cover image |
| Formats | any size and frame rate (e.g. 1920×1080 or 1080×1920 at 60 fps) | 9:16, 16:9, 4:5, 1:1 with safe areas |
| Docs | [Film API](docs/FILM_API.md) · [technique recipes](skills/burigma-motion/references/techniques.md) · [motion language](docs/MOTION_LANGUAGE.md) | [plan schema](skills/burigma-motion/references/plan-schema.md) · [architecture](docs/ARCHITECTURE.md) |

## Install

**Requirements:** Python 3.10+ and FFmpeg with ffprobe.

| OS | FFmpeg |
|---|---|
| Windows | `winget install Gyan.FFmpeg` (found automatically even when it is not on PATH) |
| macOS | `brew install ffmpeg` |
| Debian / Ubuntu | `sudo apt install ffmpeg` (plus `fonts-dejavu-core` on minimal systems) |

Then, from a clone:

```sh
git clone https://github.com/burigma/motion.git burigma-motion && cd burigma-motion
python install.py            # Windows. On macOS / Linux use python3.
```

`install.py` pip-installs the toolkit in editable mode (Pillow and NumPy are the only dependencies), copies the agent
skill for Claude Code and Codex, and runs `burigma-motion doctor`. Options:

| Option | Effect |
|---|---|
| `--venv` | create `./.venv` and install there. Use this on Debian/Ubuntu or Homebrew Python, where pip refuses to install system-wide ("externally-managed-environment"); the installer tells you when it applies |
| `--agent claude` / `--agent codex` / `--agent none` | install the skill for one agent only, or for none (default: both) |
| `--skip-pip` | only copy the skill; do not touch the Python environment |
| `--whisper` | also install faster-whisper for word timings without a script (optional, runs locally) |
| `--dry-run` | print what would happen |

### Claude Code

Pick one:

- **Plugin:** inside Claude Code run `/plugin marketplace add burigma/motion`, then
  `/plugin install burigma-motion@burigma-motion`.
- **Skill copy:** `python install.py --agent claude` (installs to `~/.claude/skills/burigma-motion`).

### Codex

Pick one:

- **Plugin:** `codex plugin marketplace add burigma/motion`, then `codex plugin add burigma-motion@burigma-motion`.
- **Skill copy:** `python install.py --agent codex` (installs to `~/.agents/skills/burigma-motion`).

When the skill is installed as a plugin and the `burigma-motion` command is not available yet, it tells the agent how
to install the toolkit from the plugin folder. Install from GitHub or a clean clone: adding a working folder as a
local marketplace also copies its renders.

Check everything with:

```sh
burigma-motion doctor
```

## First videos

Just ask your agent, for example:

> Use burigma-motion to make a 20-second launch film for my app, 1920×1080 at 60 fps, in our brand colours from
> `brand/brand.json`, logo at the end. No voiceover.

More, by category (product launch, kinetic typography, education, ads, voiceover): **[example prompts](docs/PROMPTS.md)**.

Or drive it yourself:

```sh
# Film mode: render the bundled examples
burigma-motion fonts --install inter                          # optional: Inter (OFL), downloaded from its release
burigma-motion film examples/showcase/film.py --frames 2,9,18  # contact sheet PNG, seconds
burigma-motion film examples/showcase/film.py --preview        # half size, 30 fps
burigma-motion film examples/showcase/film.py                  # final 1080×1920, 60 fps MP4 in examples/showcase/out

# Explainer pipeline: the demo builds an example end to end (voice from your OS text-to-speech)
burigma-motion demo

# Your own explainer
burigma-motion new my-video --voice voice.wav --prompt "Three tips for better sleep, calm tone" --formats 9:16,4:5
burigma-motion brand logo.png --name "Acme" --out my-video/brand.json   # optional starter palette
burigma-motion plan my-video      # my-video/build/plan.json: review or edit it
burigma-motion frames my-video    # contact sheet PNG with safe-area guides
burigma-motion make my-video      # mix, an MP4 per format and cover PNGs in my-video/out
```

Without a voiceover, put the text in `script.txt` and leave `--voice` out: the script sets the pace.

## Optional features

| Feature | Default | How to change it |
|---|---|---|
| Voiceover | none in films; used in explainers when you give one | explainer: omit `--voice` and give `script.txt` |
| Mascot | off in films; on in explainers ("Bit", drawn from code) | `project.json` → `visual.mascot: false`, your PNG via `brand.json` → `mascot.image`, or its colours, shape and antenna |
| Captions | off | explainer: `project.json` → `visual.captions: true` (word-synced); film: draw them with `cv.text` |
| Music | original score synthesized from code | explainer: `audio.music: "none"` or a licensed file path; film: leave `film.score` unset, or set `film.music_file` |
| Sound effects | on, auto-balanced under the music | explainer: `audio.sfx: false`; film: don't call `score.sfx` |
| 3D, motion blur, grain | per film | `Film(motion_blur=…, grain=…, vignette=…)`, `extrude` + `draw_mesh` |

## Your brand and assets

`brand.json` holds `colors` (dark, light, accent, accent2, ink), `fonts` (a .ttf/.otf per role: display, bold,
regular, mono; system fonts otherwise), `logo`, `handle` and `mascot`. Paths are relative to the brand file.

- **Explainers** read it from the project (`burigma-motion new … --brand brand.json`).
- **Films** load it with `load_brand(...)` and place logos, screenshots or product photos with
  `cv.image(path, x, y, w=…)`, including inside perspective layers ([Film API → Your brand and images](docs/FILM_API.md#your-brand-and-images)).
- `burigma-motion brand logo.png --name "Acme"` derives a starter palette from any logo or screenshot.

Keep client brands, logos, footage and private mascots outside this repository, or in the git-ignored `brands/` and
`private/` folders. Only use fonts, images, music and footage you have the rights to.

## Performance

Frames render in parallel worker processes, so the total time depends on your CPU count. One worker on a recent
desktop (Windows, Python 3.12) averages about 0.6 s per 1080p frame for both bundled films. Version 2.2 made the
vertical showcase about 2.3× faster than 2.1 with pixel-identical output.

The number of workers follows free RAM. Each 1080p worker peaks around 0.4–0.5 GB, so if memory runs low fewer
segments run at once. An interrupted render resumes from its finished ~2 s segments. Resolution, frame rate and
quality never change. For quick checks use `--frames` (PNG contact sheet), `--preview` (half size, 30 fps) or
`--from/--to` (one passage).

## Commands

| Command | Purpose |
|---|---|
| `doctor` | check Python, Pillow, NumPy, FFmpeg and its encoder, fonts, optional Whisper, installed skills |
| `film <film.py> [--frames t,…] [--preview] [--from s --to s] [--workers N]` | render a custom film |
| `new <dir>` | create an explainer project with `project.json` |
| `brand <image> --name <Brand>` | derive a starter `brand.json` palette from a logo or screenshot |
| `voice <dir>` | clean and speed up the voice, build the timed transcript |
| `plan <dir> [--force] [--seed N]` | write the time-coded storyboard |
| `frames <dir> [--at 1.2,4.5] [--format 16:9]` | contact sheet PNG for visual QA |
| `render <dir> [--format] [--preview] [--from s --to s]` | render MP4s (or one segment) |
| `cover <dir> [--title]` | render cover PNG(s) |
| `make <dir>` | every step, cached |
| `catalog` | scene types, variants, styles, transitions, SFX and poses as JSON |
| `demo` | build the example explainer end to end |
| `fonts [--install inter]` | list or install optional open-license fonts |
| `brandmark [--out file.png]` | export the four-tile motif used by the example films (not the official logo) |

## Project layout

```
src/burigma_motion/
  motion/       film engine: geometry, morphs, canvas (mattes, layers, images, blur), typography, physics, camera
  audio/        voice cleanup, alignment, synthesized SFX, music bed and film score, mix and loudness
  plan/         explainer planner and style packs
  engine/       explainer canvas, fonts, text fitting, composer, parallel renderer
  components/   kinetic type, backgrounds, mascot, icons and charts, transitions, 3D
  scenes/       hook, statement, stat, list, compare, question, mascot, object3d, outro
skills/burigma-motion/   agent skill (Claude Code + Codex)
examples/showcase/       vertical showcase film (1080×1920 @ 60 fps)
examples/promo/          launch film (1920×1080 @ 60 fps)
examples/demo/           explainer example: script, brand, OS text-to-speech voice generator
docs/                    Film API, motion language, architecture, prompts, Turkish guide
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `FFmpeg was not found` | install it (table above) or set `BURIGMA_FFMPEG` to the full path of `ffmpeg` |
| `externally-managed-environment` from pip | `python3 install.py --venv` |
| `burigma-motion: command not found` after installing | open a new terminal, or run `python -m burigma_motion …` with the same Python |
| Doctor warns about the H.264 encoder | it works (libopenh264); an FFmpeg build with libx264 gives smaller, sharper files |
| `No usable font found` (minimal Linux) | `sudo apt install fonts-dejavu-core`, or set fonts in `brand.json` |
| Render slower than expected | check the worker count printed at the start; close memory-heavy apps; motion blur multiplies frame cost |

## Status and compatibility

Version 2.2.0. Tested locally on Windows 11 with Python 3.12. The [CI workflow](.github/workflows/tests.yml)
runs the test suite on Windows, macOS and Ubuntu with Python 3.10 and 3.13. Film scripts, `project.json` files
and plans from 2.0 and 2.1 still work; see the [changelog](CHANGELOG.md).

More: [Türkçe kullanım rehberi](docs/KULLANIM_REHBERI.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## License

MIT, see [LICENSE](LICENSE). The BURIGMA name and logo are not covered by the MIT license; see the
[trademark note](THIRD_PARTY_NOTICES.md#trademark). FFmpeg is used as an external program and is not distributed with this project.
