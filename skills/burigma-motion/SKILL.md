---
name: burigma-motion
description: Turn a voiceover, brand references and a short prompt into a short animated social video (Reels/Shorts/TikTok/feed) with kinetic typography, a customizable mascot, optional 3D, synced SFX and music, rendered locally to MP4 with FFmpeg, plus a separate cover image. Use for informative explainer clips, product or tip videos, "make a video from this voice note", 9:16 / 16:9 / 4:5 / 1:1 exports, voiceover pause trimming and speed-up, and editing an existing BURIGMA Motion project (build/plan.json).
license: MIT
---

# BURIGMA Motion

You direct; the toolkit renders. Every frame is drawn by Python (Pillow + NumPy) and encoded by FFmpeg.
**Never** open a browser preview, start a local server or ask for an API key. Check results with PNG
contact sheets (`frames`) and the final MP4.

## 0. Find the toolkit

Run `burigma-motion doctor`. If the command is missing, find the toolkit root: the path in `TOOLKIT_PATH.txt`
next to this file (installer copy), or two folders above this file (plugin install / repository checkout).
Then run `python -m pip install -e "<root>"`, or call `python -m burigma_motion` with `PYTHONPATH=<root>/src`.
Fix every `[FAIL]` line before continuing (FFmpeg install commands are printed).

## 1. Collect the brief

You need: a voiceover file, brand references (colors, logo, handle, mascot wishes; a logo or screenshot is enough),
and a one-line prompt (topic, audience, tone). Ask only for what is missing. Also ask for the exact script text
if the user has it: it gives precise timing without Whisper.

## 2. Set up the project (outside this skill folder; never inside the toolkit repo)

```sh
burigma-motion new <dir> --voice <file> --prompt "<prompt>" --formats 9:16 --lang <en|tr|…>
burigma-motion brand <logo.png> --name "<Brand>" --out <dir>/brand.json   # starter palette, then adjust by eye
```

Copy the voiceover into the project; the original is never modified. Put the script in `<dir>/script.txt`
(one sentence per line). Without a script, `transcribe: "auto"` uses faster-whisper if installed; otherwise
transcribe the audio yourself into script.txt. Edit `project.json` for speed (`voice_processing.speed`,
1.05–1.15 typical), pause trimming, formats, music (`"auto"` = original synthesized bed, `"none"`, or a licensed
file path), mascot and 3D switches.

## 3. Plan, then direct the plan

```sh
burigma-motion plan <dir>          # voice cleanup → timed transcript → build/plan.json
```

`build/plan.json` is a time-coded storyboard. **Read it and improve it before rendering** — this is your
creative pass (schema: [references/plan-schema.md](references/plan-schema.md); all options:
`burigma-motion catalog`):

- One idea per scene. The first 1–2 s must move and read instantly (hook). Keep visual changes every ~1.5–3 s.
- Pick the scene type that *shows* the sentence: numbers → `stat`, A vs B → `compare`, enumerations → `list`,
  questions → `question`, personality → `mascot`, abstract claim → `object3d` (optional) or `statement`.
- Choose `emphasis` words that carry meaning (1–2 per scene). Never invent numbers: `stat` shows only spoken
  numbers; set `data.chart: true` only when the numbers are truly comparable.
- Vary variants, tones (`dark`/`light`/`accent`) and transitions; avoid repeating last videos (the planner
  already reads `~/.burigma_motion/history.json`; `--seed N` gives a fresh plan).
- Keep SFX supportive: ≤ ~22 cues/min, gains ≤ 0.35, voice always on top.
- Set `"locked": true` in plan.json so a later `make` keeps your edits.

## 4. Check frames, then render

```sh
burigma-motion frames <dir> [--format 16:9]       # contact sheet PNG with safe-area guides — look at it
burigma-motion render <dir> --preview             # optional: half size, 15 fps
burigma-motion make <dir>                         # audio mix, final MP4 per format, cover PNG
burigma-motion render <dir> --from 6 --to 9       # re-render only a segment while fixing something
```

Open the contact-sheet PNGs and judge them: text inside the red safe rectangle, nothing clipped, readable size,
emphasis on the right words, mascot not covering text, last frame still moving. Fix the plan, re-run `frames`,
then render. Report the output paths, duration and loudness (`build/mix.json`) to the user.

## 5. Rules

- Inputs are read-only; outputs go to `<dir>/build` and `<dir>/out`. New versions get new file names.
- Verify facts you put on screen; say so when you could not.
- Music/SFX/images from outside must have a license that allows this use; record it in the project.
  The built-in music and SFX are synthesized from code and carry no third-party rights.
- Keep private brand kits, client footage and private mascots out of the toolkit repository
  (use the git-ignored `brands/` folder or the project folder).
- Talk to the user in their language.
