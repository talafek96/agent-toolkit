#!/usr/bin/env python3
"""Look at and measure Photoshop previews (JPEGs from ps.jsx saveJpg) with Pillow only.

Positions are FRACTIONS of width/height (0..1).

  preview.py thumb   full.jpg out.jpg [--max 1100]
      a size you can read as an image
  preview.py crop    full.jpg out.jpg --at .12,.38 [--size 1100] [--show 700]
      a 1:1-ish crop at a point (top-left corner), to check edges, halos and masks zoomed in
  preview.py compare before.jpg after.jpg out.jpg [--max 1100]
      side by side, same scale
  preview.py sample  img.jpg [other.jpg] --at .1,.3 .93,.45 [--names mountain,sky] [--r 12]
      mean RGB in a small box at each point; with a second image prints before -> after
"""

import argparse
import sys

from PIL import Image


def _pt(s):
    x, y = s.split(",")
    return float(x), float(y)


def _mean(img, x, y, r):
    W, H = img.size
    box = (max(0, int(x * W) - r), max(0, int(y * H) - r), min(W, int(x * W) + r + 1), min(H, int(y * H) + r + 1))
    reg = img.crop(box)
    n = reg.size[0] * reg.size[1]
    sums = [0, 0, 0]
    data = reg.get_flattened_data() if hasattr(reg, "get_flattened_data") else reg.getdata()
    for p in data:
        for i in range(3):
            sums[i] += p[i]
    return tuple(round(v / n) for v in sums)


def cmd_thumb(a):
    im = Image.open(a.image).convert("RGB")
    im.thumbnail((a.max, a.max * 2))
    im.save(a.out, quality=88)
    print(a.out, im.size)


def cmd_crop(a):
    im = Image.open(a.image).convert("RGB")
    x, y = _pt(a.at)
    W, H = im.size
    x0, y0 = int(x * W), int(y * H)
    c = im.crop((x0, y0, min(W, x0 + a.size), min(H, y0 + a.size)))
    if a.show and c.size[0] > a.show:
        c = c.resize((a.show, int(c.size[1] * a.show / c.size[0])))
    c.save(a.out, quality=90)
    print(a.out, c.size)


def cmd_compare(a):
    x, y = Image.open(a.before).convert("RGB"), Image.open(a.after).convert("RGB")
    for im in (x, y):
        im.thumbnail((a.max, a.max * 2))
    out = Image.new("RGB", (x.size[0] + y.size[0] + 20, max(x.size[1], y.size[1])), "white")
    out.paste(x, (0, 0))
    out.paste(y, (x.size[0] + 20, 0))
    out.save(a.out, quality=88)
    print(a.out, out.size)


def cmd_sample(a):
    ims = [Image.open(p).convert("RGB") for p in a.images]
    names = a.names.split(",") if a.names else [str(p) for p in a.at]
    for i, p in enumerate(a.at):
        x, y = _pt(p)
        vals = [_mean(im, x, y, a.r) for im in ims]
        label = names[i] if i < len(names) else p
        print(f"{label:>16} @{p}: " + "  ->  ".join(str(v) for v in vals))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("thumb")
    q.add_argument("image")
    q.add_argument("out")
    q.add_argument("--max", type=int, default=1100)
    q.set_defaults(f=cmd_thumb)
    q = sp.add_parser("crop")
    q.add_argument("image")
    q.add_argument("out")
    q.add_argument("--at", required=True)
    q.add_argument("--size", type=int, default=1100)
    q.add_argument("--show", type=int, default=700)
    q.set_defaults(f=cmd_crop)
    q = sp.add_parser("compare")
    q.add_argument("before")
    q.add_argument("after")
    q.add_argument("out")
    q.add_argument("--max", type=int, default=1100)
    q.set_defaults(f=cmd_compare)
    q = sp.add_parser("sample")
    q.add_argument("images", nargs="+")
    q.add_argument("--at", nargs="+", required=True)
    q.add_argument("--names")
    q.add_argument("--r", type=int, default=12)
    q.set_defaults(f=cmd_sample)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    sys.exit(main())
