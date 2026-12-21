# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/). The version lives in
`src/burigma_motion/__init__.py`, `pyproject.toml` and the plugin manifests; bump them together.

## [Unreleased]

## [2.1.0] - 2026-12-21

### Added
- Physics for type and objects: `drop` (gravity + bounces), `squash` (squash & stretch), `impulse`, `ballistic`;
  glyph effects `sx`, `sy`, `pivot="baseline"`.
- Fields: `cv.goo` (metaballs) and `cv.metamorph` (signed-distance morph between any two drawings, e.g. letters).
- Organic fx: `blob`, `splash`, `Particles`, `flow_points`, `sample_inside`, procedural `Texture` paints, `cv.dots`.
- Camera and 3D: `Persp` perspective camera (`cv.layer(warp=…)`), `extrude` + `draw_mesh` flat-shaded solids.
- Vertical showcase `examples/showcase/film.py` (34 s, 1080×1920, 60 fps, no voiceover).
- Optional word-synced captions in the explainer pipeline (`visual.captions`).
- Skill technique recipes (`references/techniques.md`).
- `cv.metamorph(..., travel=True)` carries a morph between shapes that are far apart.
- Memory-aware, resumable film rendering: worker count follows free RAM, fewer segments run at once when
  memory runs low, a crashed pool is retried with half the workers, and an interrupted render keeps its
  finished ~2 s segments. Resolution, frame rate and quality never change.

## [2.0.0] - 2026-12-21

### Added
- V2 film engine (`burigma_motion.motion`): vector paths, affine transforms, shape morphing, trim paths,
  premultiplied float compositing, track mattes, layers with blur/glow, linear/radial gradients, per-glyph
  kinetic typography with variable-font weight, motion blur, grain, vignette, parallel 60 fps rendering.
- Timing toolkit: cubic-bezier curves (SNAP, GLIDE, PUSH, SETTLE), keyframes, damped springs, beat grid.
- `Score`: original stereo score by sections (intro, groove, build, outro, hits) with sidechain, reverb and
  automatic SFX balancing against the music; panned and moving SFX.
- BURIGMA Motion brand mark (modular B) and `brandmark` export; motion language notes.
- `burigma-motion film`, `fonts --install inter` (OFL, downloaded from the official release, not bundled).
- V2 launch film `examples/promo/film.py` (22 s, 1920×1080, 60 fps, no voiceover).

### Changed
- The voiceover is optional in the explainer pipeline; `script.txt` alone sets the timing.
- Skill rewritten around two modes (film, explainer).

## [0.1.0] - 2026-12-21

### Added
- Offline renderer: Pillow + NumPy frames, parallel workers, FFmpeg H.264 (libx264 or libopenh264 fallback), AAC mux.
- Voice pipeline: pause trimming with crossfades, pitch-preserving speed-up, dynamics, loudness envelope.
- Script-to-speech alignment (dynamic programming over pauses) and optional faster-whisper transcription.
- Automatic scene planner with 9 scene types / 28 variants, 7 style packs, tones, 9 transitions and cross-video history.
- Kinetic typography (8 entrances, 3 emphasis styles), 7 animated background motifs, icons, charts, cards.
- Customizable procedural mascot "Bit" (poses, blinking, lip sync) and custom PNG mascot support.
- Optional software 3D (6 meshes, flat shading).
- Procedural SFX (9 kinds) and music bed arranged to the plan; ducking; two-pass loudness to −14 LUFS.
- Formats 9:16, 16:9, 4:5, 1:1 with safe areas; cover PNG per format with 4:5 crop check.
- CLI (`doctor`, `new`, `brand`, `voice`, `plan`, `frames`, `render`, `cover`, `make`, `catalog`, `demo`).
- Agent skill for Claude Code and Codex, plugin manifests, installer, original demo project, English README and Turkish guide.
