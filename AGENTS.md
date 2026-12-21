# Working on this repository (Codex, Claude Code and other agents)

- To **make a video or film**, follow `skills/burigma-motion/SKILL.md` (film mode: docs/FILM_API.md). Create projects outside this repository
  (or in the git-ignored `demo-output/`), never inside `src/`.
- Run the toolkit from a checkout with `PYTHONPATH=src python -m burigma_motion <command>` or after
  `pip install -e .` with `burigma-motion <command>`.
- Tests: `python -m unittest discover -s tests -v` (needs FFmpeg; renders a few seconds of video).
- Keep rendering offline and deterministic: no browser, no server, no network calls (only the explicit
  `fonts --install` downloads), no API keys;
  every frame must be a pure function of time and seed.
- Add only dependencies that are truly needed; Pillow and NumPy are the only required packages.
- Never commit generated media (`*.mp4`, `*.wav`, `out/`, `build/`), private brands, client footage or keys.
  Third-party media needs a compatible license recorded in `THIRD_PARTY_NOTICES.md`.
- User-facing changes go into `CHANGELOG.md`; bump the version in `src/burigma_motion/__init__.py`,
  `pyproject.toml`, `plugin.json` and `.claude-plugin/plugin.json` together.
