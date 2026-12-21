---
name: burigma-motion
description: Design and render original motion graphics locally with Python and FFmpeg — launch films, product promos, kinetic typography, logo reveals, shape morphs, masks and layered transitions with an original score and balanced SFX — plus quick animated explainers for Reels/Shorts/TikTok from an optional voiceover or script. Use for any short animated video, 9:16 / 16:9 / 4:5 / 1:1 exports, brand intros and outros, cover images, and editing BURIGMA Motion projects (film.py or build/plan.json).
license: MIT
---

# BURIGMA Motion

You are the motion designer; the toolkit rasterizes, scores and encodes. Every frame is drawn by Python
(Pillow + NumPy) and encoded by FFmpeg. **Never** open a browser preview, start a server or ask for an API key.
Check work with PNG contact sheets and the final MP4.

## 0. Find the toolkit

Run `burigma-motion doctor`. If the command is missing, find the toolkit root: the path in `TOOLKIT_PATH.txt`
next to this file (installer copy), or two folders above this file (plugin install / repository checkout).
Then `python -m pip install -e "<root>"` (if pip refuses with "externally-managed-environment", run
`python3 "<root>/install.py" --venv --agent none` and use `<root>/.venv/bin/burigma-motion`, on Windows
`<root>\.venv\Scripts\burigma-motion`), or run `python -m burigma_motion` with `PYTHONPATH=<root>/src`.
Links below such as `docs/FILM_API.md` and `examples/…` are relative to the toolkit root.
For premium type run `burigma-motion fonts --install inter` once (OFL font, downloaded from its release).
If FFmpeg is missing, give the user the install command the doctor prints; do not download binaries yourself.

## 1. Choose the mode

| Brief | Mode |
|---|---|
| Launch film, promo, logo reveal, brand piece, anything that needs topic-specific animation | **Film** (§2) |
| Many quick explainers from voice notes or scripts, speed over craft | **Explainer pipeline** (§3) |

Voiceover, mascot, captions, music and SFX are all optional in both modes. Films usually have no voice.
Ask only for what changes the result (topic, length, format, brand); otherwise pick sensible defaults.

**The user's own brand.** If they give a `brand.json`, logo, fonts or images, use them instead of the BURIGMA
look: `B = load_brand("brand.json")` in a film gives `B["colors"]`, `B["fonts"]` (pass a font path as
`family=`) and `B["logo"]`; `cv.image(path, x, y, w=…)` places a logo, screenshot or product photo.
`burigma-motion brand logo.png --name "<Brand>"` derives a starter palette. Never copy a user's private assets
into the toolkit repository.

## 2. Film mode — custom motion design

Read [docs/FILM_API.md](../../docs/FILM_API.md), [docs/MOTION_LANGUAGE.md](../../docs/MOTION_LANGUAGE.md) and the
technique recipes in [references/techniques.md](references/techniques.md): physics type (gravity, bounce, squash
& stretch, collisions), letter-to-letter metamorphosis, goo/metaballs, blobs, paint splashes, particles,
procedural textures, perspective camera over flat UI, extruded 3D solids, mattes and music sync.
Complete examples: `examples/showcase/film.py` (9:16, 34 s) and `examples/promo/film.py` (16:9, 22 s).

1. **Write the film before the shots.** One sentence of what the viewer should understand; then a beat sheet on
   a bar grid (e.g. 120 BPM → 2 s bars): what moves first, what each scene hands to the next, the hardest second.
2. **Pick one visual rule** from the subject or brand (shapes, palette, type) and develop it in different ways.
   Do not reuse the example's scenes; invent ones that only this subject could have. Vary ground, palette and
   technique between passages; alternate minimal and dense moments. Design each format natively (a 9:16 film
   stacks and uses the height; never crop a 16:9 composition).
3. **Continuity:** every scene passes an element to the next (morph, matte, the same object moving on).
   One place to read; regular/medium weight; accent one word.
4. **Timing:** compact transfers (6–18 frames at 60 fps), `SNAP` entrances, `PUSH` exits, holds long enough
   to read, motion blur only around fast moves (callable `motion_blur`).
5. **Sound:** a `Score` with sections that follow the picture, `hit()` on the key moment, effects with
   `score.sfx(t, kind, pan=…)` — they are auto-balanced under the music. Keep ~10–20 cues for 20 s.
6. **Check, then render:**
   ```sh
   burigma-motion film <dir>/film.py --frames 0.5,2,4.2,…   # look at the PNG; fix; repeat
   burigma-motion film <dir>/film.py --preview              # half size, 30 fps, whole timing
   burigma-motion film <dir>/film.py                        # final MP4 (e.g. 1920×1080 @ 60 fps)
   ```
   Judge transitions at native cadence: `ffmpeg -ss <t> -t 2 -i out.mp4 -vf "fps=10,scale=320:-1,tile=5x4" sheet.png`.
   Report the file, duration, resolution, fps and loudness (printed at the end).

Keep each film in its own folder outside the toolkit (`film.py`, generated `build/`, `out/`).

## 3. Explainer pipeline — voiceover or script to video

```sh
burigma-motion new <dir> [--voice <file>] [--script <file>] --prompt "<prompt>" --formats 9:16 --lang <en|tr>
burigma-motion brand <logo.png> --name "<Brand>" --out <dir>/brand.json
burigma-motion plan <dir>        # build/plan.json — read it, improve it (schema: references/plan-schema.md)
burigma-motion frames <dir>      # contact sheet with safe-area guides
burigma-motion make <dir>        # mix, MP4 per format, cover PNG
```

With a voiceover: pauses are trimmed, speech is sped up (pitch kept) and words are timed to the audio (script
alignment or local faster-whisper). Without one: `script.txt` alone sets the pace (`reading_speed` words/s).
Direct the plan: one idea per scene, real numbers only, varied variants/tones, `"locked": true` to keep edits.
Options in project.json: `visual.mascot`, `visual.captions` (word-synced), `audio.music` (`auto`/`none`/file),
`audio.sfx`.

## 4. Rules

- Inputs are read-only; outputs go to `build/` and `out/`. New versions get new file names.
- Verify facts you put on screen. Only spoken/real numbers in charts.
- External music, images, fonts or footage need a license that allows the use; record it next to the project.
  The built-in score and SFX are synthesized from code.
- Keep private brands, client footage and private mascots out of the toolkit repository.
- Talk to the user in their language.
