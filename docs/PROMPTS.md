# Example prompts

Paste these into Claude Code or Codex after installing the skill (see the [README](../README.md#install)).
Replace the parts in `<angle brackets>`. Türkçe örnekler: [KULLANIM_REHBERI.md](KULLANIM_REHBERI.md#6-örnek-promptlar).

**Everything optional is optional.** Voiceover, mascot, captions, music and sound effects are all off-by-choice
features: say "no voiceover", "no mascot", "no captions", "no music" or "silent" and the agent leaves them out.
Films (custom motion design) have no voice by default; explainers can be driven by a script alone.

Good prompts name: the **subject** and the one thing the viewer should understand, the **length**, the
**format(s)**, the **brand** (or "use the default look"), and anything **optional** you do or do not want.

## Product launch / promo

> Use burigma-motion to make a 20-second launch film for `<product>`, a `<one-line description>`.
> 1920×1080 at 60 fps. Use my brand kit in `<path>/brand.json` and the logo in `<path>/logo.png`.
> Story: the problem in 3 seconds, the product solving it, three features as animated UI cards, logo lock-up.
> Original music with a hit on the logo. No voiceover, no mascot.

> Make a 9:16 vertical teaser (15 s) for our app launch on `<date>`. Show the screenshot in `<path>/screen.png`
> tilting in perspective, kinetic type for "`<headline>`", end on the logo. Also export 1:1 for the feed.

## Kinetic typography

> Make a 12-second kinetic typography piece for the quote "`<quote>`". Letters with weight: drop, bounce,
> squash and stretch; one word morphs into the next. Off-white paper texture, black type, one accent colour.
> 1080×1920, 60 fps, music only, no captions.

> Create a 6-second animated title card that says "`<title>`" for the start of my YouTube videos. Variable-weight
> type that breathes, a short whoosh and a soft hit. Dark background, 1920×1080.

## Educational / explainer video

> Turn this script into a 45-second 9:16 explainer about `<topic>`: `<paste script>`.
> No voiceover — let the script set the pace. Word-synced captions on, mascot off, calm tone, music low.

> Make a 30-second explainer on "how `<concept>` works" as a custom film: build one diagram step by step
> (shapes morphing into the next step), label each part with kinetic type, 16:9. Check facts before putting
> numbers on screen.

## Ad

> Make three 10-second ad variants for `<product>` in 9:16 and 4:5, each with a different hook line:
> "`<hook 1>`", "`<hook 2>`", "`<hook 3>`". Same brand colours (`<hex codes>`), price `<price>` on screen at the end,
> call to action "`<CTA>`". Punchy music, no voiceover, no mascot.

> Make a 15-second Instagram ad for our coffee shop: paint-splash transitions, the cup photo in
> `<path>/cup.jpg`, opening hours as kinetic type, our logo at the end. 4:5 and 9:16.

## Voiceover content

> Use burigma-motion to turn `<path>/voice.wav` into a 9:16 explainer in our brand colours. The exact words are
> in `<path>/script.txt`. Trim long pauses, speed up slightly, word-timed kinetic type, captions on,
> mascot off, music ducked under the voice, and a cover image.

> I recorded `<path>/episode.m4a` in Turkish. Make a 60-second 9:16 clip from it with Turkish captions, our
> mascot `<path>/mascot.png` (transparent PNG) in the mascot scenes, and SFX on key words. Export 4:5 too.

## Your brand, assets and formats

> Create a brand kit from `<path>/logo.png` named "`<Brand>`", show me the palette, then use it for every video
> in this folder.

> Re-export the film in `<dir>/film.py` as 9:16, 4:5 and 1:1 — design each format natively, don't crop.

> Render a preview first and show me a contact sheet of the key moments before the final render.
