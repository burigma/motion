# BURIGMA Motion

**Voiceover in, animated social video out — directed by your coding agent, rendered on your machine.**

BURIGMA Motion is an open-source motion design toolkit for Claude Code and Codex, specialised in short,
informative, animated videos for Reels, Shorts, TikTok and feeds. Give it a voiceover, a few brand references
and a one-line prompt. It trims the pauses, speeds the voice up gently, plans time-coded scenes from what is
said, animates kinetic typography, a brand mascot and optional 3D, scores original music and sound effects in
sync, and renders MP4s plus a separate cover image.

- **No browser, no localhost, no API key.** Every frame is drawn by Python (Pillow + NumPy) and encoded by FFmpeg.
  Your agent works with its existing subscription; checks are done on PNG contact sheets.
- **A different video every time.** Seven style packs, 28 scene variants, nine transitions and a local history
  of past videos keep scene sequences from repeating.
- **Four formats from one plan:** 9:16, 16:9, 4:5 and 1:1, each with platform safe areas.
- **License-clean output.** Music and SFX are synthesized from code; no third-party media ships with the toolkit.

| Step | What happens |
|---|---|
| Voice | pause trimming (> 0.35 s → 0.2 s, 12 ms crossfades), pitch-preserving speed-up, compression, limiter |
| Transcript | your script aligned to detected speech (dynamic programming on pauses), or local faster-whisper |
| Plan | `build/plan.json`: scene type, variant, tone, transition, emphasis, mascot poses, SFX cues, music sections |
| Audio | original music bed arranged to the plan, ducked ~18 dB under speech; SFX snapped to the beat; −14 LUFS |
| Render | parallel frame rendering → H.264 MP4 (libx264, or libopenh264 fallback) |
| Cover | separate PNG per format; 9:16 titles verified inside the 4:5 profile crop |

## Quick start

Requirements: Python 3.10+, FFmpeg with ffprobe (`winget install Gyan.FFmpeg` · `brew install ffmpeg` · `sudo apt install ffmpeg`).

```sh
git clone <this repository> burigma-motion && cd burigma-motion
python install.py          # pip-installs the toolkit (Pillow, NumPy) and the agent skills, then runs the doctor
burigma-motion demo        # builds the original example video into ./demo-output
```

The demo voice is generated locally with your OS text-to-speech (Windows SAPI, macOS `say`, Linux `espeak-ng`)
and is not stored in the repository.

### Your own video

```sh
burigma-motion new my-video --voice voice.wav --prompt "Three tips for better sleep, calm tone" --formats 9:16,4:5
burigma-motion brand logo.png --name "Acme" --out my-video/brand.json   # optional starter palette
# optional but recommended: the exact words in my-video/script.txt
burigma-motion plan my-video      # writes my-video/build/plan.json — review / edit it
burigma-motion frames my-video    # PNG contact sheet with safe-area guides
burigma-motion make my-video      # audio mix, MP4 per format, cover PNG(s) in my-video/out
```

Or just ask your agent: *"Use burigma-motion to turn voice.wav into a 9:16 explainer in our brand colors."*

## Using it from an agent

| Agent | Install |
|---|---|
| Claude Code | `python install.py --agent claude` (copies the skill to `~/.claude/skills/burigma-motion`) or `/plugin marketplace add <owner>/<repo>` then `/plugin install burigma-motion@burigma-motion` |
| Codex | `python install.py --agent codex` (copies the skill to `~/.agents/skills/burigma-motion`) or `codex plugin marketplace add <owner>/<repo>` |

The skill ([skills/burigma-motion/SKILL.md](skills/burigma-motion/SKILL.md)) teaches the agent the workflow:
collect the brief, plan, **direct the plan** (the agent is the creative step: it reads and edits `plan.json`),
check frames, render, report. Schema: [plan-schema.md](skills/burigma-motion/references/plan-schema.md).

## Commands

| Command | Purpose |
|---|---|
| `doctor` | check Python, Pillow, NumPy, FFmpeg/encoder, fonts, optional Whisper, installed skills |
| `new <dir>` | create a project folder with `project.json` |
| `brand <image>` | derive a starter `brand.json` palette from a logo or screenshot |
| `voice <dir>` | clean + speed up the voice, build the timed transcript |
| `plan <dir> [--force] [--seed N]` | write the time-coded storyboard |
| `frames <dir> [--at 1.2,4.5] [--format 16:9]` | contact sheet PNG for visual QA |
| `render <dir> [--format] [--preview] [--from s --to s]` | render MP4s (or one segment) |
| `cover <dir> [--title]` | render cover PNG(s) |
| `make <dir>` | every step, cached |
| `catalog` | scene types, variants, styles, transitions, SFX, poses as JSON |
| `demo` | build the example project end to end |

## Brand and mascot

`brand.json` holds `colors` (dark, light, accent, accent2, ink), `fonts` (any .ttf/.otf per role; system fonts
are used otherwise), `logo`, `handle` and `mascot`. The default mascot **Bit** is an original hover bot drawn from
primitives every frame: it blinks, lip-syncs to the voice, and has poses (wave, point, think, cheer, shrug,
present). Change its colors, `shape` (capsule, box, round) and antenna — or set `mascot.image` to your own
transparent PNG. Keep private brands and mascots in the git-ignored `brands/` folder or outside the repository.

## Project layout

```
src/burigma_motion/
  audio/        voice cleanup, alignment, synthesized SFX + music, mix and loudness
  plan/         automatic planner and style packs (+ cross-video history)
  engine/       canvas, fonts, text fitting, easing, composer, parallel renderer
  components/   kinetic type, backgrounds, mascot, icons/charts, transitions, 3D
  scenes/       hook, statement, stat, list, compare, question, mascot, object3d, outro
  cover.py · pipeline.py · cli.py · doctor.py
skills/burigma-motion/   agent skill (Claude Code + Codex)
examples/demo/           original example: script, brand, TTS voice generator
docs/                    architecture, Turkish guide
```

More: [Architecture](docs/ARCHITECTURE.md) · [Türkçe kullanım rehberi](docs/KULLANIM_REHBERI.md) ·
[Changelog](CHANGELOG.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## License

MIT — see [LICENSE](LICENSE). FFmpeg is used as an external program and is not distributed with this project.
