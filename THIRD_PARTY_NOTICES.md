# Third-party notices

BURIGMA Motion ships **only its own code and text**. It contains no third-party source code, fonts, images,
music, sound effects or voice recordings.

## Runtime dependencies (installed separately, not redistributed)

| Component | Use | License |
|---|---|---|
| [Pillow](https://python-pillow.org) | drawing and image I/O | MIT-CMU (HPND) |
| [NumPy](https://numpy.org) | audio synthesis, 3D math | BSD-3-Clause |
| [FFmpeg](https://ffmpeg.org) | decoding, filters, encoding (called as an external program) | LGPL-2.1+ / GPL-2+ depending on the build; libx264 builds are GPL. Distributing *videos* made with it is unaffected. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (optional) | local transcription | MIT; model weights under their own licenses (Whisper: MIT) |

## Fonts

No fonts are bundled. The renderer uses fonts named in `brand.json`, fonts installed on request with
`burigma-motion fonts --install inter` — [Inter](https://github.com/rsms/inter) by Rasmus Andersson, SIL Open Font
License 1.1, downloaded from its official release into `~/.burigma_motion/fonts/inter/` together with its license —
or common system fonts already present on the machine (e.g. Segoe UI, Helvetica, DejaVu). You are responsible for
the license of any font you configure.

## Media

- Music and sound effects are synthesized from code at render time (`audio/synth.py`) and are covered by this
  project's MIT license.
- The demo voiceover is generated on your machine by your operating system's text-to-speech engine and is not part
  of the repository.
- The mascot "Bit" is an original design drawn from geometric primitives in `components/mascot.py`.
- The four-tile motif (`brandmark.py`), the launch film, the vertical showcase and the frames in `docs/media/`
  (except `logo.png`) are original works of this project (MIT).

## Trademark

The BURIGMA name and the BURIGMA logo (`docs/media/logo.png`, also used as `.claude-plugin/icon.png` and in the
showcase's closing) belong to the project owner. They are **not** licensed under the MIT license: you may refer to
the project by name, but do not use the logo for your own products, videos or forks. Replace it with your own logo
(see `LOGO_FILE` in `examples/showcase/film.py` and `examples/promo/film.py`).

## Inspiration

The agent-skill packaging (a `SKILL.md` plus Claude Code and Codex plugin manifests) follows the publicly
documented formats of those tools. Motion principles were informed by studying public launch films, including
the Cinetic v3 showcase (MIT project); see docs/MOTION_LANGUAGE.md. No code, artwork, footage or audio was copied.
