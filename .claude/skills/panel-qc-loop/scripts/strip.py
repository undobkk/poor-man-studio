#!/usr/bin/env python3
"""Side-by-side crop strip for visual QC.

usage: strip.py OUT.png IMG[:x0,y0,x1,y1] IMG[:crop] ... [--height 500]
Transparent sheets are flattened onto dark grey so white details stay visible.
"""
import sys
from PIL import Image


def load(spec):
    path, _, crop = spec.partition(":")
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (40, 40, 40))
        bg.paste(im, mask=im.split()[3])
        im = bg
    else:
        im = im.convert("RGB")
    if crop:
        im = im.crop(tuple(int(v) for v in crop.split(",")))
    return im


def main(argv):
    h = 500
    if "--height" in argv:
        i = argv.index("--height")
        h = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    out, specs = argv[0], argv[1:]
    tiles = [load(s) for s in specs]
    tiles = [t.resize((max(1, int(t.width * h / t.height)), h)) for t in tiles]
    gap = 20
    strip = Image.new("RGB", (sum(t.width for t in tiles) + gap * (len(tiles) - 1), h), (255, 255, 255))
    x = 0
    for t in tiles:
        strip.paste(t, (x, 0))
        x += t.width + gap
    strip.save(out)
    print(out, strip.size)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1:])
