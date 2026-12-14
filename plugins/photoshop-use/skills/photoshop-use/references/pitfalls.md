# Pitfalls (each one cost a real session time)

**Running scripts**
- `Error 1302: No such element` on `app.activeDocument` → no document is open. Open the file
  (`app.open(new File(path))`) rather than guessing which one the user means.
- `Error 48: File or folder does not exist` on an include → `#include "lib.jsx"` is resolved relative
  to Photoshop, not your folder. Use `//@include "/absolute/path/ps.jsx"`.
- `General Photoshop error ... may not be available in this version` is the wrapper around almost any
  script error; the useful part is the line after it (`- Error NNNN: ... Line: N`).
- `The command "Get" is not currently available` (or "Make") on every script, even a trivial one, with
  no dialog open: Photoshop is in the background and refusing commands. `run.sh` probes with a harmless
  command first and activates Photoshop if needed; it never re-runs your script (a script that failed halfway
  already changed the document, and a second run would duplicate its layers). If it still fails, a dialog or
  an active tool (text, transform) really is open; ask the user.
- A script that fails halfway leaves its layers behind. Build into one named group and, on failure, delete
  only that group before trying again.
  (The same message from ONE specific `mkAdj` call instead means a wrong type id, e.g. `PhtF`.)
- A PNG's size read back in Photoshop can be off by a fraction of a pixel; compare sizes rounded.
- Long operations (open, save of a 500 MB TIFF, big smart-object edits) can take minutes; give the
  shell command a long timeout instead of re-running it.
- The user may be clicking in Photoshop while you work. Keep scripts short and self-contained, select
  layers by id/name inside the script, and never assume the active layer is what you left.

- A scripted **Place** (`Plc `) can leave Photoshop inside a pending free transform: every later command
  fails with "Select is not currently available". Instead open the file (`app.open`), duplicate its layer into
  the document (`layer.duplicate(targetDoc)`), close it, convert to a smart object, then transform with
  `layer.resize` / `rotate` / `translate` or Action Manager `transform`. (If it already happened, the user
  presses Return or Esc in Photoshop.)

**Units and geometry**
- `ps.jsx` sets ruler units to pixels, but **path point coordinates are in points**:
  multiply pixels by `72 / d.resolution` (`px2pt`). Strokes built in pixels land in the wrong place or
  paint nothing at 300 ppi.
- **Text layers:** `textItem.size` is in points, not pixels: at 300 ppi, 100 "px" of type is `100*72/300` pt. Set
  the ruler and type units explicitly (`app.preferences.typeUnits = TypeUnits.PIXELS`) or convert with `px2pt`,
  and check the text layer's bounds after creating it. `textItem.position` is the baseline start, not the top-left.
- A PNG you import must be exactly the document's pixel size; duplicating a layer between documents
  keeps its pixel position, so a smaller PNG ends up offset.

**Layers**
- `layer.duplicate()`, the `Ungr` action, moving layers, and setting `grouped=false` near clipped layers
  can silently **unclip the user's clipped adjustment layers**. Snapshot with `clipSnapshot()` and
  restore with `clipRestore()` every time.
- A new layer created directly above a layer that has clipped layers on it is inserted *into* that
  clipping chain and comes out clipped too (seen: a Color fill meant for the whole subject clipped to
  it). If that's not what you want, set `d.activeLayer.grouped=false` on YOUR new layer only, or
  create it above the top of the chain.
- **Inserting an adjustment inside a clipping chain** (above the base, below an already-clipped layer) leaves
  it unclipped, and Photoshop also unclips the layer above it: the adjustment then grades everything below (a
  whole photo went matte). `mkAdj` now detects the chain before inserting, clips the new layer and re-clips the
  one above; pass `clip=true` to force clipping, `clip=false` to prevent it. `clipRestore` can't catch this (the new
  layer was never in the snapshot); read the layer list after adding.
- **Bringing a layer in (duplicate from another document, place, move) right above a clipped adjustment**
  can break the chain and leave an adjustment unclipped, grading the whole picture. Build in this order: bring
  in every image layer of the object first, add its clipped adjustments last, then read the layer list and
  check every adjustment meant for one object says `clipped`. `clipRestore` only protects layers that existed
  before the script.
- **Replace Contents on a smart object** with a file of a different pixel size rescales it to the old bounds, so
  the new content lands at the wrong size and place. Keep replacement files the exact size of the original (pad
  with transparency), or delete and rebuild the layer, then re-add its clipped adjustments (they go last).
- **Masking a layer that has clipped adjustments above it** (delete + make a mask) unclipped them all, and the
  unmasked ones graded the whole photo. `maskFromSel`, `revealAll` and `deleteMask` now restore that clipping chain.
- **Running a filter on a layer mask** (Clouds, Blur, Noise) from a script fails with a general error (8800/8194) if
  the layer or its pixels are targeted. Target the mask first: Action Manager `slct` on `Chnl`/`Msk ` with
  `MkVs=false`, then `executeAction(c("Clds"), undefined, DialogModes.NO)` (no descriptor for Clouds; Difference
  Clouds is `DfrC`). The layer must be visible, or Photoshop refuses ("cannot apply a filter to a hidden layer").
- `mkAdj` puts the new layer above the active layer. To land inside a group, select a layer inside it;
  for an empty group use `mkAdjInGroup` (adds and removes a throwaway layer).
- **Moving a group to sit next to another group** (both inside a parent): `move(sibling, PLACEAFTER)` on the
  last sibling moves it OUT of the parent, one level up; an Action Manager `move` to `itemIndex - 1` of the
  sibling's lowest layer puts it INSIDE that sibling (the hidden group-end marker sits there). What works:
  `group.move(siblingGroup, ElementPlacement.PLACEBEFORE)`, then reorder siblings with PLACEBEFORE only.
  To put a group INTO an empty parent, `move(parent, ElementPlacement.INSIDE)`. Check with a layer listing.
- `DocumentFill.BLACK` doesn't exist; create with `TRANSPARENT` (or WHITE) and fill.
- Minimum/Maximum (and most filters) on a layer that is mostly transparent don't grow or shrink the
  shape the way you'd expect. Export the alpha (`exportAlpha`) and do the morphology in Python.
- Gaussian Blur on a pixel layer is permanent. Convert to a smart object first so the blur is a smart
  filter the user can re-open and change.

**Looks that read as fake (seen, rejected)**
- Inner Glow / Outer Glow / Stroke styles as a rim light on a cut-out: a bright outline, stripes,
  "almost blonde" hair. Use a Curves layer through a rim-band mask instead.
- Screen-mode colour fills for "dreamy light": a flat haze over hair and sky. Use masked Curves.
- Recolour masks that reach skin, neck, ears, clothing or a prop in front of the hair: always check
  zoomed at the boundaries, and keep a margin where hair meets a hard object, without cutting the hair
  that shows *through* a transparent object.
- Colour corrections pushed past the target: removing yellow can turn skin lilac; adding blue to an
  orange background makes it purple (add a little green with it). Measure, then go half as far as the
  first instinct.
- Brightening a sky that is already bright. Darkening and desaturating around a light source almost
  always reads better than lifting the light.

**Presets and settings**
- Photoshop writes brush presets to `~/Library/Preferences/Adobe Photoshop <year> Settings/Brushes.psp`
  only **when it quits**. Deleting brushes by script can't be cleanly undone while it runs. Before any
  preset change: copy `Brushes.psp` (and `MRUBrushes.psp`) aside; to restore, the user quits
  Photoshop, you copy the backup back, then relaunch. Better: don't change presets at all.
- Selecting a brush by a non-ASCII (e.g. Korean) preset name from a script can fail and an index-based
  fallback picks the wrong brush. If you need a specific look, draw it in Python and import it.

