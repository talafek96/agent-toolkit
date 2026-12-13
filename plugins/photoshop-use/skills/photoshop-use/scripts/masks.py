#!/usr/bin/env python3
"""Build soft masks for Photoshop layer masks with Pillow only (no numpy, no ML).

Every command writes a greyscale PNG (white = full effect) at the size you give, or the size of
the input image. Positions are FRACTIONS of width/height (0..1) so you can read them off a preview.
Finish with `to-alpha`, which stores the grey in a PNG's alpha: that is what ps.jsx maskFromPng()
loads as a selection.

  masks.py lum      composite.jpg out.png --low 150 --high 215 --floor 0.25 [--invert] [--blur 30]
      1 in darks/mids, falling to --floor in highlights (protect a bright sky, a lamp, a sun)
  masks.py ellipse  W H out.png --cx .92 --cy .21 --rx .30 --ry .10 [--strength .55] [--invert]
      soft radial falloff: 1 at the centre to 0 outside (with --invert: a hole, 1-strength at centre)
  masks.py ramp     W H out.png --y0 .27 --y1 .53 [--x] [--from 0 --to 1]
      linear ramp between two positions (vertical by default, --x for horizontal)
  masks.py poly     W H out.png --pts .1,.2 .4,.2 .3,.6 [--blur 20] [--value 1]
      filled polygon, feathered by --blur (px at full size)
  masks.py rim      alpha.png out.png --thin 6 --thick 40 [--y0 .25 --y1 .55]
      band just inside a cut-out's edge: alpha*(1-blur(alpha)); thin band at the top fading to
      thick at the bottom when y0/y1 are given (light that has volume low down, a line up top)
  masks.py combine  out.png a.png b.png [c.png ...] [--op multiply|screen|max|min]
  masks.py levels   in.png out.png [--gain 0.6] [--blur 10] [--invert]
  masks.py to-alpha in.png out.png
      grey -> white RGBA with that grey as alpha (the format maskFromPng expects)

Large images are processed at 1/4 size and scaled back up; masks are soft, so this is invisible.
"""

import argparse
import math
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SCALE = 4  # work size divisor


def _small(w, h):
    return max(1, w // SCALE), max(1, h // SCALE)


def _save(img, size, out):
    if img.size != size:
        img = img.resize(size, Image.BILINEAR)
    img.save(out)
    print(f"{out} {size[0]}x{size[1]}")


def _blur(img, px_full):
    return img.filter(ImageFilter.GaussianBlur(px_full / SCALE)) if px_full else img


def cmd_lum(a):
    src = Image.open(a.image).convert("L")
    size = src.size
    L = src.resize(_small(*size), Image.BILINEAR)
    L = _blur(L, a.blur)
    lo, hi, fl = a.low, a.high, a.floor

    def f(v):
        t = min(max((v - lo) / max(hi - lo, 1), 0), 1)
        t = t * t * (3 - 2 * t)
        m = 1 - (1 - fl) * t
        return int(255 * (1 - m if a.invert else m))

    _save(L.point(f), size, a.out)


def _ellipse_img(w, h, cx, cy, rx, ry, strength, invert):
    sw, sh = _small(w, h)
    img = Image.new("L", (sw, sh))
    px = img.load()
    for y in range(sh):
        for x in range(sw):
            dd = ((x - cx * sw) / (rx * sw)) ** 2 + ((y - cy * sh) / (ry * sh)) ** 2
            g = math.exp(-dd * 1.5) * strength
            px[x, y] = int(255 * ((1 - g) if invert else g))
    return img


def cmd_ellipse(a):
    img = _ellipse_img(a.W, a.H, a.cx, a.cy, a.rx, a.ry, a.strength, a.invert)
    _save(img, (a.W, a.H), a.out)


def cmd_ramp(a):
    sw, sh = _small(a.W, a.H)
    n = sw if a.x else sh
    p0, p1 = a.y0 * n, a.y1 * n
    line = []
    for i in range(n):
        t = min(max((i - p0) / max(p1 - p0, 1e-6), 0), 1)
        line.append(int(255 * (a.from_ + (a.to - a.from_) * t)))
    if a.x:
        img = Image.new("L", (sw, 1))
        img.putdata(line)
        img = img.resize((sw, sh))
    else:
        img = Image.new("L", (1, sh))
        img.putdata(line)
        img = img.resize((sw, sh))
    _save(img, (a.W, a.H), a.out)


def cmd_poly(a):
    sw, sh = _small(a.W, a.H)
    img = Image.new("L", (sw, sh), 0)
    pts = [(float(p.split(",")[0]) * sw, float(p.split(",")[1]) * sh) for p in a.pts]
    ImageDraw.Draw(img).polygon(pts, fill=int(255 * a.value))
    _save(_blur(img, a.blur), (a.W, a.H), a.out)


def cmd_rim(a):
    src = Image.open(a.alpha).convert("L")
    size = src.size
    A = src.resize(_small(*size), Image.BILINEAR)

    def band(px):
        inner = A.filter(ImageFilter.GaussianBlur(max(px / SCALE, 0.5)))
        return ImageChops.multiply(A, ImageChops.invert(inner))

    thin, thick = band(a.thin), band(a.thick)
    # normalise each band so the thin one is as strong as the thick one
    for b in (thin, thick):
        mx = b.getextrema()[1] or 1
        b.paste(b.point(lambda v, mx=mx: min(255, int(v * 255 / mx))))
    if a.y0 is not None and a.y1 is not None:
        sw, sh = A.size
        ramp = Image.new("L", (1, sh))
        ramp.putdata([int(255 * min(max((y - a.y0 * sh) / max((a.y1 - a.y0) * sh, 1), 0), 1)) for y in range(sh)])
        ramp = ramp.resize((sw, sh))
        out = Image.composite(thick, thin, ramp)
    else:
        out = thick
    _save(out, size, a.out)


def cmd_combine(a):
    imgs = [Image.open(p).convert("L") for p in a.inputs]
    size = imgs[0].size
    imgs = [i.resize(size, Image.BILINEAR) if i.size != size else i for i in imgs]
    op = {
        "multiply": ImageChops.multiply,
        "screen": ImageChops.screen,
        "max": ImageChops.lighter,
        "min": ImageChops.darker,
    }[a.op]
    out = imgs[0]
    for i in imgs[1:]:
        out = op(out, i)
    _save(out, size, a.out)


def cmd_levels(a):
    src = Image.open(a.image).convert("L")
    size = src.size
    img = src.resize(_small(*size), Image.BILINEAR).point(lambda v: min(255, int(v * a.gain)))
    if a.invert:
        img = ImageChops.invert(img)
    _save(_blur(img, a.blur), size, a.out)


def cmd_to_alpha(a):
    m = Image.open(a.image).convert("L")
    w = Image.new("RGBA", m.size, (255, 255, 255, 0))
    w.putalpha(m)
    w.save(a.out)
    print(f"{a.out} {m.size[0]}x{m.size[1]} (alpha)")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)

    q = sp.add_parser("lum")
    q.add_argument("image")
    q.add_argument("out")
    q.add_argument("--low", type=float, default=150)
    q.add_argument("--high", type=float, default=215)
    q.add_argument("--floor", type=float, default=0.25)
    q.add_argument("--blur", type=float, default=30)
    q.add_argument("--invert", action="store_true")
    q.set_defaults(f=cmd_lum)

    q = sp.add_parser("ellipse")
    q.add_argument("W", type=int)
    q.add_argument("H", type=int)
    q.add_argument("out")
    for k in ("cx", "cy", "rx", "ry"):
        q.add_argument(f"--{k}", type=float, required=True)
    q.add_argument("--strength", type=float, default=1.0)
    q.add_argument("--invert", action="store_true")
    q.set_defaults(f=cmd_ellipse)

    q = sp.add_parser("ramp")
    q.add_argument("W", type=int)
    q.add_argument("H", type=int)
    q.add_argument("out")
    q.add_argument("--y0", type=float, required=True)
    q.add_argument("--y1", type=float, required=True)
    q.add_argument("--x", action="store_true")
    q.add_argument("--from", dest="from_", type=float, default=0.0)
    q.add_argument("--to", type=float, default=1.0)
    q.set_defaults(f=cmd_ramp)

    q = sp.add_parser("poly")
    q.add_argument("W", type=int)
    q.add_argument("H", type=int)
    q.add_argument("out")
    q.add_argument("--pts", nargs="+", required=True)
    q.add_argument("--blur", type=float, default=20)
    q.add_argument("--value", type=float, default=1.0)
    q.set_defaults(f=cmd_poly)

    q = sp.add_parser("rim")
    q.add_argument("alpha")
    q.add_argument("out")
    q.add_argument("--thin", type=float, default=6)
    q.add_argument("--thick", type=float, default=40)
    q.add_argument("--y0", type=float)
    q.add_argument("--y1", type=float)
    q.set_defaults(f=cmd_rim)

    q = sp.add_parser("combine")
    q.add_argument("out")
    q.add_argument("inputs", nargs="+")
    q.add_argument("--op", default="multiply", choices=["multiply", "screen", "max", "min"])
    q.set_defaults(f=cmd_combine)

    q = sp.add_parser("levels")
    q.add_argument("image")
    q.add_argument("out")
    q.add_argument("--gain", type=float, default=1.0)
    q.add_argument("--blur", type=float, default=0)
    q.add_argument("--invert", action="store_true")
    q.set_defaults(f=cmd_levels)

    q = sp.add_parser("to-alpha")
    q.add_argument("image")
    q.add_argument("out")
    q.set_defaults(f=cmd_to_alpha)

    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    sys.exit(main())
