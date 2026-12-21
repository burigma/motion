# plan.json reference

All times are **seconds in the final video** (the voice starts at `voice_offset`). The renderer follows the plan
exactly; edit it freely and re-render.

```jsonc
{
  "version": 1,
  "project": "my-video",
  "language": "en",                 // "tr" → Turkish-correct upper case (i → İ)
  "fps": 30,
  "duration": 24.85,                // video length (voice + ~0.9 s moving close)
  "voice_offset": 0.15,
  "seed": 4211,                     // deterministic choices (blinks, particles…)
  "enable_3d": true,
  "locked": false,                  // true → `make`/`plan` never overwrite this file
  "style": {
    "pack": "grid",                 // pulse | grid | orbit | bold | signal | radar | beam
    "motif": "grid",                // background: grid | dots | orbs | rays | waves | rings | diagonal
    "entrance": "rise",             // pop | rise | drop | slide | fade | type | scramble | stretch
    "emphasis": "underline",        // box | underline | color
    "case": "sentence",             // sentence | upper
    "transition_dur": 0.4,
    "overlays": {"handle": false, "progress": false}
  },
  "music": {"bpm": 104, "mood": "tech", "energy": 0.65, "root_hz": 110, "intro_end": 2.1, "outro_start": 21.7},
  "scenes": [
    {
      "id": "s01",
      "type": "hook",               // see table below
      "variant": "slam",
      "start": 0.0, "end": 2.1,
      "tone": "dark",               // dark | light | accent (from brand colors)
      "transition": "cut",          // transition INTO this scene: wipe_up|wipe_down|wipe_left|wipe_right|diagonal|iris|blinds|flash|cut
      "text": "Got a voice note? That's all you need.",
      "words": [{"text": "Got", "t": 0.17}, …],   // each word appears when spoken
      "emphasis": ["voice"],        // normalized words to highlight
      "entrance": null,             // optional per-scene override of style.entrance
      "emphasis_style": null,       // optional override of style.emphasis
      "mascot": {"pose": "point", "side": "right"},   // optional cameo (statement/hook/stat/list/compare/object3d)
      "data": {}                    // type-specific, below
    }
  ],
  "cues": [{"t": 0.17, "sfx": "impact", "gain": 0.24}]   // whoosh swish pop click tick riser impact chime type
}
```

| type | variants | data |
|---|---|---|
| `hook` | slam, zoom, reveal | – |
| `statement` | cascade, karaoke, card, terminal | `icon` (card): check, cross, arrow, bolt, play, star, mic, clock, plus, spark, wave, question |
| `stat` | counter, ring (% only), tally (2+ numbers), bars | `chart: true` allows bars (only for comparable numbers) |
| `list` | cards, checklist, chips | `items: [[startWord, endWord), …]`, `title_words: n` |
| `compare` | split, versus | `split: wordIndex`, `drop: [indices of "vs"/"instead of"]`, `better: "left"\|"right"\|null` |
| `question` | mark, bubble | – |
| `mascot` | side, bubble | `poses: [[secondsFromSceneStart, pose], …]` — idle, wave, point, think, cheer, shrug, present, hold |
| `object3d` | icosahedron, cube, octahedron, torus, prism, gem | – |
| `outro` | stamp, orbit | – (brand name/logo + handle from brand.json) |

Word indices count the scene's `words` array from 0. A riser cue *ends* on its time.
