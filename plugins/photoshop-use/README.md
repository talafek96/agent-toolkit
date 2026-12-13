# photoshop-use

Lets Claude edit the document you have open in Adobe Photoshop on macOS, by scripting Photoshop
directly (AppleScript `do javascript` → ExtendScript / Action Manager). No plugin inside Photoshop, no
screen clicking.

Everything it makes is ordinary layers you could have made by hand: named groups of adjustment layers
with masks, smart objects with smart filters. You can open, tune, hide or delete any of it.

## What it's good at
- Colour grades: "the background is too orange", "less yellow on her face", "a bit less blue on the sword".
- Light: backlight and rim light that has volume (masked Curves shaped from your cut-out), not glows.
- Recolouring hair, skies or props toward a reference, masked so it doesn't spill.
- Masks built from layer transparency, brightness and hand-traced shapes — **no ML features**
  (no Select Subject, Generative Fill, Neural Filters…) unless you say AI is fine, so it's safe for
  no-AI contests.
- Editable blurs (smart object first), hand-drawn texture layers such as stray hairs.
- Applying a friend's or client's feedback to an edit, then showing before/after numbers.

## How it protects your file
- It never shows or hides your layers (not even for a preview), never moves, renames or merges them,
  and checks that your clipped layers are still clipped after every script.
- It exports a preview and checks it zoomed in on every edge it touched before showing you anything,
  and saves only once it passes.
- It doesn't touch your brushes, swatches, actions or tool presets.

## Requirements
- macOS with Adobe Photoshop (any recent version; the newest installed one is used, or set
  `PHOTOSHOP_APP`).
- Python 3 with Pillow (`pip install pillow`) for masks and previews.
- The first run may ask macOS to let your terminal control Photoshop (Automation permission).

## What's inside
- `skills/photoshop-use/SKILL.md` — the workflow and rules.
- `skills/photoshop-use/scripts/run.sh` — runs a `.jsx` in Photoshop and prints the result; brings Photoshop forward and
  retries once if it refuses commands from the background.
- `skills/photoshop-use/scripts/ps.jsx` — helper library: layer lookup, selections from transparency, masks from PNGs,
  groups, adjustment layers (Curves, Color Balance, Hue/Saturation, Photo Filter), solid fills,
  smart objects, JPEG previews, alpha export, clipping guard.
- `skills/photoshop-use/scripts/masks.py` — soft masks with Pillow: luminance, ellipse falloff, ramps, polygons, rim band
  from a cut-out, combine, `to-alpha`.
- `skills/photoshop-use/scripts/preview.py` — thumbnails, zoomed crops, side-by-side compare, RGB sampling before → after.
- `skills/photoshop-use/references/recipes.md` — worked recipes with starting numbers; `pitfalls.md` — traps.
