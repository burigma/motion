# Architecture

```
voice.wav ─┐                                     ┌─> mix.wav (−14 LUFS) ─────────────┐
script.txt ├─> audio/voice ─> audio/align ─> plan ┤                                   ├─> out/<name>_9x16.mp4 …
brand.json ┘   (trim, speed,   (timed words)  (plan.json, editable by the agent)     │
prompt          envelope)                         └─> engine/render (parallel frames) ┘   out/<name>_cover_9x16.png
```

## Design decisions

| Decision | Why |
|---|---|
| Python + Pillow + NumPy renderer, FFmpeg encoder | No browser or server, deterministic, two small pip dependencies, runs the same on Windows/macOS/Linux. |
| The plan is data (`plan.json`) | The agent is the creative director: it reads and rewrites a readable storyboard instead of generating rendering code each time. Re-rendering is reproducible. |
| Words timed from audio | Kinetic type lands on the spoken word. Script alignment uses dynamic programming over detected pauses, weighting long pauses as sentence ends; faster-whisper is optional. |
| Everything time-pure | Each frame is a function of `t` only (seeded hashes, no timers), so frames render in any order across processes. |
| Procedural audio | SFX and music are synthesized; no third-party media, no license risk, and music sections follow the plan (intro until the hook ends, groove, drum drop at the outro). |
| Cached sprites + supersampled local masks | Text, rounded shapes and glows are rasterised once; vector strokes are drawn 3× and box-filtered only inside their bounding box. ~60 fps render speed on 8 cores at 1080×1920. |
| Variety by construction | Style packs × variants × tones × transitions, a per-video seed and a local history of past signatures. |

## Modules

- `audio/voice.py` — decode, `silencedetect`, middle-cut of long pauses with crossfades, `atempo`, high-pass,
  3:1 compressor, limiter; `TimeMap` maps raw → processed time; 10 ms loudness envelope (lip sync).
- `audio/align.py` — sentence split, speech-time axis, DP boundary placement, word spreading; Whisper adapter.
- `audio/synth.py` — STFT-shaped noise whooshes, pops, ticks, risers, impacts, chimes; additive pad, bass, kick,
  hats and arp arranged by plan sections.
- `audio/mix.py` — voice + ducked music + SFX track, two-pass `loudnorm`, measurements in `build/mix.json`.
- `plan/planner.py` — units (split long, merge short, ~2 s hook), classification, variant choice with history
  penalty, tones, transitions, cue placement with density cap and beat snapping.
- `engine/` — `Canvas` (sprites, masks, text), `TextBlock` (wrap + auto-fit inside a box), `Composer`
  (background → scene → transition → overlays), `render` (process pool → FFmpeg segments → concat → mux).
- `components/` — kinetic text (8 entrances, 3 emphasis styles), backgrounds (7 motifs), mascot, icons, ring,
  bars, burst, cards, transitions (9), 3D meshes (6).
- `scenes/` — one class per scene type, each with variants, all layouts derived from the format's safe area.
- `cover.py` — cover per format; 4:5 crop check for 9:16.

## Extending

- **New scene:** subclass `scenes.base.Scene`, set `type` and `variants`, implement `setup()` and
  `draw_scene(cv, t)`, decorate with `@register`. Use `self.content_box()`, `self.kinetic(...)` and layout units
  (`self.u`) so it works in every format.
- **New style pack:** add an entry to `plan/styles.py: PACKS`.
- **New SFX:** add a branch to `audio/synth.py: sfx()` and to `SFX_KINDS`.
