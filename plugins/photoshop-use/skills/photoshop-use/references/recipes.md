# Recipes

Starting numbers that looked natural on real composites. Treat them as a first try: measure, look,
adjust. `S` below is the absolute path of this skill's `scripts/` folder; `TMP` your scratch folder.

## Contents
1. Script skeleton
2. Background: less orange, moodier, cooler
3. Hair recolour toward a reference
4. Backlight on the sides of the hair (fades upward)
5. Rim light with volume
6. Warm/cool the subject (skin and costume)
7. Stray hairs / frizz layer
8. Small Action Manager notes

## 1. Script skeleton

```javascript
//@include "S/ps.jsx"
var clip = clipSnapshot();
d.selection.deselect();
// ... work ...
saveJpg("TMP/after.jpg");
docInfo() + "\n" + clipRestore(clip);   // last expression = what run.sh prints
```

Look before and after:
```bash
S/run.sh TMP/list.jsx                  # a script whose last line is listLayers()
python3 S/preview.py thumb   TMP/after.jpg TMP/after_s.jpg
python3 S/preview.py crop    TMP/after.jpg TMP/z1.jpg --at .12,.38
python3 S/preview.py sample  TMP/before.jpg TMP/after.jpg --at .1,.3 .9,.2 --names mountain,sun
python3 S/preview.py compare TMP/before_s.jpg TMP/after_s.jpg TMP/compare.jpg
```

## 2. Background: less orange, moodier, cooler

Typical complaint: "the subject is swallowed by the orange", "the other version was bluer and
more dramatic". Goal: mountains/haze go neutral-to-blue and darker; the light source stays warm.

Mask (protect bright sky and the sun area):
```bash
python3 S/masks.py lum TMP/before.jpg TMP/m_lum.png --low 150 --high 215 --floor 0.25 --blur 30
python3 S/masks.py ellipse W H TMP/m_sun.png --cx .92 --cy .21 --rx .30 --ry .10 --strength .55 --invert
python3 S/masks.py combine TMP/m_bg.png TMP/m_lum.png TMP/m_sun.png
python3 S/masks.py to-alpha TMP/m_bg.png TMP/m_bg_a.png
```

Layers, created with the background layer selected (they land just above it), then grouped:
```javascript
var bgId = idOf(findLayer("Background", "layer"));
selId(bgId);
var a1 = mkAdj("Darker, moodier (Curves)", c("Crvs"), curvesDesc([["Cmps",[[0,0],[64,54],[128,116],[200,192],[255,255]]]]));
var a2 = mkAdj("Cooler blue shadows and haze (Color Balance)", c("ClrB"), colorBalanceDesc([-14,4,12],[-12,4,8],[0,0,3]));
var a3 = mkAdj("Less orange (Hue/Saturation)", c("HStr"), hueSatDesc(0,-50,0));
selId(a3); selMore(a2); selMore(a1);
var g = groupSel("Background: less orange, moodier blue");
maskFromPng("TMP/m_bg_a.png", g, [bgId]);   // stays inside the background layer's pixels
```
Seen: warm brown (100,70,62) → grey-blue (69,63,63). First try with the Curves at 64→46 and no green
went too dark and purple; the +4 green and softer curve fixed it.

## 3. Hair recolour toward a reference

Group masked to the hair only (hand-traced polygon from `masks.py poly`, intersected with the
subject's transparency, minus a face polygon), containing:
- `Lighten hair a little (Curves)`: Cmps (0,0) (40,52) (120,140) (255,255)
- `Ginger colour (Color mode)`: `mkSolid(name, rgb(214,92,30), "Clr ", 55)`

Check zoomed: forehead, temple, ear, neck, shoulders, and any prop crossing the hair. Hair seen
through a transparent object (glass, a blade) must be included up to that object's edge.

## 4. Backlight on the sides of the hair (fades upward)

A Curves layer through a wedge mask: full on the side facing the light, ~60% on the other side,
fading out upward between ~27% and ~53% of the height (`masks.py poly` wedges × `ramp --y0 .27
--y1 .53`), intersected with the hair mask.
- Curves Cmps (0,0) (50,58) (140,200) (255,255) for the light, plus a warm Photo Filter or Color Balance (red and yellow up) for the colour.
Put it in a group `Backlight - hair sides`, group opacity ~85%.

## 5. Rim light with volume

```javascript
exportAlpha(idOf(findLayer("Subject", "layer")), "TMP/subj_alpha.png");
```
```bash
python3 S/masks.py rim TMP/subj_alpha.png TMP/rim.png --thin 6 --thick 40 --y0 .25 --y1 .55
python3 S/masks.py combine TMP/rim_side.png TMP/rim.png TMP/side_wedges.png TMP/hair.png
python3 S/masks.py to-alpha TMP/rim_side.png TMP/rim_side_a.png
```
Curves through it: Cmps (0,0) (40,62) (120,212) (255,255) for the light, plus a warm Photo Filter or Color Balance (red and yellow up) for the colour.
The result should look like translucent hair catching light, not an outline. Zoom on it.

## 6. Warm/cool the subject

Group masked to the subject's transparency:
- `Color Balance` "less yellow, redder": shadows (2,-1,1), mids (9,-3,4), highlights (6,-2,5)
- `Photo Filter` orange (236,138,0) density ~22, preserve luminosity
Watch skin: lilac means too much blue/magenta; go back halfway.

## 7. Stray hairs / frizz layer

Draw with Pillow at document size, 2× supersampled, RGBA, then import:
- each strand is a random walk: step ~4 px, curvature drifts randomly with damping, occasional kink;
- width tapers root→tip; opacity fades in at the root and out at the tip;
- 3 depth layers (far/mid/near) with different colour, opacity and blur; ~100-200 strands per side,
  rooted along the hair's outer edge and leaning outward;
- colour sampled from the hair near the edge, lighter where backlit.

```javascript
var t = importPng("TMP/frizz.png");      // RGBA strands, not a mask
selId(t); d.activeLayer.name = "Frizz - random flyaways (drawn)";
toSmartObject(); d.activeLayer.applyGaussianBlur(4.5);   // editable smart filter
```
Then move it into its own group (`groupSel`). Too sharp looks pasted-on; 3-5 px blur at 4k-6k px
height matched a shallow depth-of-field portrait.

## 8. Small Action Manager notes

- Blend-mode ids for `mkSolid`: Normal `Nrml`, Screen `Scrn`, Color `Clr `, Multiply `Mltp`,
  Soft Light `SftL`, Overlay `Ovrl`, Luminosity `Lmns`.
- Adjustment type ids: Curves `Crvs`, Color Balance `ClrB`, Hue/Saturation `HStr`,
  Photo Filter `s("photoFilter")` (stringID; `c("PhtF")` fails), Levels `Lvls`, Brightness/Contrast `BrgC`, Vibrance `vibrance` (stringID).
- Clip a layer you created to the one below: `d.activeLayer.grouped = true`.
- Group opacity: `findLayer(name, "group").opacity = 85`.
- Save: `d.save()` keeps format and path; JPEG previews use `saveAs(..., asCopy=true)` so the
  document isn't renamed.
