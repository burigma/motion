# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/). The version lives in
`src/burigma_motion/__init__.py`, `pyproject.toml` and the plugin manifests; bump them together.

## [Unreleased]

## [2.2.0] - 2026-12-21

Open-source release preparation. Existing film scripts, `project.json` files and plans keep working.

### Added
- `cv.image(src, x, y, w=, h=, anchor=, opacity=)`: place logos, screenshots and product photos in design space
  (follows transforms, works in layers, mattes and perspective layers). `load_brand` is exported by
  `burigma_motion.motion` so films can use your own brand kit.
- `install.py --venv` for Pythons that refuse system-wide pip installs (PEP 668: Debian/Ubuntu, Homebrew); the
  installer detects that case and explains it instead of failing with a pip traceback.
- GitHub Actions test matrix: Windows, macOS and Ubuntu with Python 3.10 and 3.13.
- Example prompts for product launches, kinetic typography, education, ads and voiceover content
  (`docs/PROMPTS.md`, Turkish versions in the guide).
- The official BURIGMA logo (`docs/media/logo.png`; not MIT-licensed, see the trademark note) as plugin icon,
  README header and the showcase's brand closing. README showcase frames and social preview (`docs/media/`).
- Tests for the new paths: optimized compositing and distance fields against the reference math, `cv.image`,
  apostrophes in paths, and an explainer with every optional part switched off.

### Changed
- Faster film rendering with pixel-identical output: in-place per-channel compositing, a factored distance
  field relaxation for `metamorph`, and glyph transforms limited to the glyph's own area. The vertical showcase
  renders ~2.3× faster per frame (≈1.4 s → 0.6 s at 1080×1920 on one worker).
- Lower memory: render workers keep NumPy's BLAS single-threaded (frames already run in parallel), which halves
  each worker's committed memory (≈0.78 → 0.41 GB at 1080p) and avoids CPU oversubscription.
- README and Turkish guide rewritten: installation per OS and agent, optional features, brand usage,
  performance, troubleshooting.
- The skill explains how to install the toolkit from a plugin folder, how to use the user's own brand assets,
  and that doc links are relative to the toolkit root.

- The vertical showcase closes on the official logo: the particles turn silver and red and gather into the
  logo, which resolves on a black ground matching its own; the wordmark, tagline and shine sweep are set to the
  logo (silver, logo red accents). All earlier scenes and the score are unchanged. The four-tile shape is
  now described as the example films' motif, not as the BURIGMA logo.
- The 16:9 launch film (`examples/promo/film.py`) also closes on the official logo: the four tiles flash into
  it on a matching black ground, and the wordmark is set beside it, centred on the B. Earlier scenes and the
  score are unchanged.

### Fixed
- The vertical showcase seeded its particle targets with Python's per-process `hash()`, so those frames changed
  between runs and could differ between render workers. Seeds are now stable (`zlib.crc32`).
- `visual.mascot: false` in `project.json` now also removes the mascot from outros and covers (the plan records
  the switch; plans without it behave as before).
- An explainer with no voice, no music and no sound effects failed at loudness normalization (silent mix);
  it now renders a silent soundtrack.
- macOS free-memory detection used a 4 KB page size; Apple silicon uses 16 KB pages, which made the renderer
  start too few workers.
- FFmpeg concat lists and the Windows demo TTS command now quote paths containing apostrophes.
- On Windows, an FFmpeg reported as `ffmpeg.EXE` (Chocolatey and other shims) made the toolkit use ffmpeg in
  place of ffprobe, so duration checks failed while the doctor reported success. ffprobe is now matched
  case-insensitively and never falls back to the ffmpeg binary.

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
