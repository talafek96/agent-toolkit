---
name: photoshop-use
description: "Edit the user's open Adobe Photoshop document for them on macOS by scripting it (osascript + ExtendScript / Action Manager): colour grades, relighting, hair or sky recolouring, backlight and rim light, background mood changes, masks, smart-object blurs, stray-hair layers and other composite fixes, built as named, masked, reversible adjustment groups and checked on a preview before the user sees them. Use this skill whenever the user asks you to change, fix, grade, light, mask, or tidy something in Photoshop or in a .psd/.tif they have open in it, including casual asks like 'make the background less orange', 'add a rim light on her hair', 'fix that mask', 'make it moodier', 'put this in a group', or 'apply my friend's feedback to the edit', and whenever they ask how you are controlling Photoshop. Also use it to read what layers a document has. Not for: teaching someone to do it by hand with no editing (answer or write a guide instead), Lightroom, or generating images."
---

# photoshop-use

You drive the user's running Photoshop through its scripting engine. You can't see the screen; you
see only what your scripts return and the JPEG previews you export. Everything you make has to be
ordinary layers the user could have made by hand, so they can open, tune or delete any of it.

The person on the other side is usually a photographer with taste and a deadline. The two things that
lose their trust fastest: **touching layers they made**, and **showing them a result that looks fake**.
Most of this skill exists to prevent those two.

## Tools (in `scripts/`, next to this file)

| File | What it does |
|---|---|
| `run.sh <file.jsx>` | Runs a script in the newest installed Photoshop, prints the script's last expression. `run.sh --which` shows the app. |
| `ps.jsx` | Helper library. First line of each of your scripts: `//@include "<absolute path>/scripts/ps.jsx"` (an absolute path; relative includes resolve against Photoshop, not you). |
| `masks.py` | Pillow-only mask builder: luminance, ellipse falloff, ramps, feathered polygons, rim band from a cut-out's alpha, combine, `to-alpha`. |
| `preview.py` | Thumbnails, zoomed crops, side-by-side compare, and RGB sampling (before -> after) at fractional positions. |

Write your scripts and previews in a scratch folder, never next to the user's files. Run one script at
a time: there is one Photoshop, and two scripts at once (or a script while the user clicks) can act on
the wrong layer.

`ps.jsx` gives you: `listLayers()`, `docInfo()`, `findLayer(name, "layer"|"group")`, `idOf`, `selId`, `selMore`,
`loadT/addT/subT/intT` (selections from layer transparency), `maskFromSel`, `revealAll`, `deleteMask`,
`importPng`, `maskFromPng(path, targetId, [intersectIds])`, `groupSel(name)`, `mkAdj`, `mkAdjInGroup`,
`setAdj`, `mkSolid`, descriptor builders `curvesDesc`, `colorBalanceDesc`, `hueSatDesc`,
`photoFilterDesc`, `toSmartObject()`, `px2pt`, `saveJpg(path)`, `exportAlpha(layerId, path)`, and the
clipping guard `clipSnapshot()` / `clipRestore(ids)`. Read the comments in `ps.jsx` for signatures.

## The loop for every change

1. **Look first.** `listLayers()` + `docInfo()`, then `saveJpg` a preview of the current state and
   actually look at it (thumb, plus crops where the change goes). If no document is open, open the file
   the user named rather than guessing.
2. **Measure what "right" means.** If there is a reference (another version, a game still, a friend's
   preferred edit), sample the same kinds of region in both with `preview.py sample`: e.g. mountains
   (100,70,62) here vs (60,58,66) there tells you "darker, much less saturated, slightly blue" in
   numbers instead of adjectives.
3. **Build it as a named, masked group** (see below). Snapshot clipping before, restore after.
4. **Export and check on the real composite**, at full view *and* zoomed crops of every edge the change
   touches (hair against sky, blade against background, face edge). Sample the same points again, including the brightest spot the change touches: a lift that clips
   highlights to 255 reads as fake even when the colour is right.
5. **Judge it honestly before showing it.** Ask: would a photographer believe this light/colour exists in
   the scene? Is there a halo, a stripe, a haze, a hard edge, spill onto skin or clothes? If the answer
   is uncertain, adjust and re-check. Overdone is the usual failure: start subtle, the user can push
   opacity up; they can't easily un-see a garish preview.
6. **Save only once it passes** (`d.save()`), then report: what group you added, each layer's name and
   what it does, the key numbers, and how to tune it (group opacity, toggle to compare).

## How to build edits

**Groups.** One group per idea, named in plain words for what it does and why, e.g.
`Background: less orange, moodier blue` or `Hair: redder like the reference`. Layer names say the
adjustment too: `Less orange (Hue/Saturation)`. The group carries the mask; the layers inside are
plain adjustments. Place the group directly above the layer it should affect. To limit an effect to
some of the user's layers, mask it with their transparency; don't move their layers into a new group to
scope it. Composites often have a group and a layer inside it with the same name (`Subject` > `Subject`):
use `findLayer(name, "layer")` or `findLayer(name, "group")` so you get the one you mean.

**Masks.** Restrict every group so it cannot spill:
- to a cut-out: `loadT(subjectId)` then `maskFromSel()` on the group;
- to a region: build a PNG with `masks.py` (exactly the document's pixel size), then
  `maskFromPng(png, groupId, [layerIdToStayInside])`;
- soft is almost always right: blur 20-40 px at full size for grades, much less near hair edges.

**Light is Curves, not paint.** To light something (backlight, rim, glow), use a Curves layer that
brightens and warms through a mask shaped like the light. It keeps the texture underneath. Screen or
Overlay colour fills lay a haze over everything; Inner Glow / Outer Glow layer styles on a soft
cut-out make outlines and stripes that read as fake.

**Colour is not Curves.** Match or shift colour with the tools a retoucher would reach for:
Hue/Saturation, Color Balance, Selective Color, Photo Filter, or a Solid Color layer in Color or Soft
Light. Curves is for light and contrast: a few points on the RGB curve, on its own layer. Per-channel
or many-point Curves only when nothing simpler gets there, and then say so in the report. A fitted
R/G/B curve may match the numbers, but the user can't read it, tune it or learn from it.

**Rim light with volume** comes from the cut-out itself: `exportAlpha(subjectId, a.png)`, then
`masks.py rim a.png rim.png --thin 6 --thick 40 --y0 .25 --y1 .55` (thin at the top, thick lower
down), multiplied with a mask for the side the light comes from. Light comes from a source: decide
where it is and light the side facing it more.

**Recolouring** (hair, a sky): a Solid Color layer in `Clr ` (Color) blend at 40-60% plus a gentle
Curves, inside a group masked to just that area. Check skin and clothes next to it for spill.

**Background mood** (less orange, moodier, more blue): Hue/Saturation master saturation down,
Color Balance shadows/midtones toward blue with a little green to avoid purple, a Curves that lowers
shadows and mids but leaves highlights; mask with `masks.py lum` (protect bright sky) multiplied by an
inverted `ellipse` around the sun so the light source stays warm.

**Blur that stays editable:** convert to a smart object first (`toSmartObject()`), then apply the
filter; it becomes a smart filter the user can double-click and change.

**Hand-drawn texture** (stray hairs, sparks): draw it in Python as a transparent PNG at document
size, `importPng` it into a group, rename it, smart object, blur. Random-walk strands with tapering
width and fading opacity, in 2-3 depth layers, look natural; neat parallel lines don't.

More recipes with exact numbers, and the Action Manager details: `references/recipes.md`.
Known traps and their fixes: `references/pitfalls.md` (read it before your first script in a session).

## Rules that protect the user's work

- **Never toggle the visibility of the user's layers**, not even to export a "clean" preview, and
  never turn a layer back on that they hid: hidden usually means rejected. Export the composite as
  they see it. Toggle only layers you created.
- **Don't rename, move, merge, rasterise or delete their layers.** Add above them. If something of
  theirs must change, ask first.
- **Clipping guard:** `var clip=clipSnapshot();` at the start, `clipRestore(clip)` at the end of every
  script that adds or groups layers; report if it had to re-clip anything.
- **Work in their file only when they asked for that.** For risky or exploratory work, save a copy
  named like the original with a short suffix, and offer to merge back. Keep at most one backup;
  don't litter their folders.
- **No machine-learning features unless the user says AI is fine.** Many photo contests ban AI, and
  you may not know. Avoid Select Subject, Object Selection, Select Sky, Refine Hair, Remove tool,
  Generative Fill/Expand, Neural Filters, Sky Replacement and Relight. Build selections from layer
  transparency, luminance and hand-made shapes instead. If something truly needs ML, say so and ask.
- **Shared presets are theirs.** Don't add, delete or change brushes, swatches, actions or tool
  presets; if a task needs a brush pack, describe how they'd load it or ask first, and back up the
  preset file before anything touches it (see pitfalls).
- **Show only what you'd sign.** If a preview looks unreal, fix it or say what's wrong; don't pass it on
  hoping they'll like it.

## Reporting

Lead with what changed and where it is. Then a short list: group name -> each layer and what it does,
with the key settings; the before/after numbers you measured; one line on how to tune or undo. Give the
full path of any before/after image. If you couldn't verify something (an edge you didn't zoom on, a
filter that didn't apply), say so.
