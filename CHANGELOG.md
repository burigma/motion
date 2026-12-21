# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/). The version lives in
`src/burigma_motion/__init__.py`, `pyproject.toml` and the plugin manifests; bump them together.

## [Unreleased]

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
