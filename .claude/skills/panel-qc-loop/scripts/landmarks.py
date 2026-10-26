#!/usr/bin/env python3
"""Landmark ratios in units of a local feature width, plus an annotated comparison image.

usage: landmarks.py SPEC.json OUT.png

SPEC.json:
{
  "unit": "eye width",
  "items": [
    {"name": "hero", "image": "/abs/hero.png", "crop": [0,100,560,460],
     "unit_px": 50,                          # the feature width in this image (e.g. eye opening)
     "points": {"snout": [5,220], "eye": [365,277], "mouth_corner": [330,305]},
     "measure": [["snout","eye"], ["snout","mouth_corner"]]}
  ]
}
Points are read off grid.py output in original pixels. Each distance is printed as
distance / unit_px. Corner-vs-anchor offsets: add [["eye","mouth_corner","offset"]] to get
dx, dy in units (dx > 0 = second point is LEFT of the first, i.e. "in front" for a left-facing head).
These are estimated landmarks: report them as estimates, and keep them out of prompts.
"""
import json
import math
import sys
from PIL import Image, ImageDraw

COLORS = [(255, 60, 60), (60, 255, 120), (80, 160, 255), (255, 200, 0)]


def load(path):
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGB", im.size, (40, 40, 40))
    bg.paste(im, mask=im.split()[3])
    return bg


def main(spec_path, out):
    spec = json.load(open(spec_path))
    unit = spec.get("unit", "unit")
    tiles, H = [], 420
    for it in spec["items"]:
        im = load(it["image"])
        d = ImageDraw.Draw(im)
        w = max(2, im.width // 300)
        u = it["unit_px"]
        pts = it["points"]
        parts = []
        for i, m in enumerate(it["measure"]):
            a, b = pts[m[0]], pts[m[1]]
            c = COLORS[i % len(COLORS)]
            if len(m) > 2 and m[2] == "offset":
                dx, dy = (a[0] - b[0]) / u, (b[1] - a[1]) / u
                parts.append(f"{m[1]} vs {m[0]}: {dx:+.1f} in front, {dy:+.1f} below")
                continue
            d.line([tuple(a), tuple(b)], fill=c, width=w)
            for p in (a, b):
                d.ellipse([p[0] - 3 * w, p[1] - 3 * w, p[0] + 3 * w, p[1] + 3 * w], fill=c)
            parts.append(f"{m[0]}->{m[1]} {math.dist(a, b) / u:.1f}")
        line = f"{it['name']}: " + " | ".join(parts) + f"  ({unit}s)"
        print(line)
        crop = it.get("crop") or [0, 0, im.width, im.height]
        t = im.crop(tuple(crop))
        t = t.resize((int(t.width * H / t.height), H))
        ImageDraw.Draw(t).text((8, 8), line, fill=(255, 255, 255))
        tiles.append(t)
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + 20 * (len(tiles) - 1), H), (255, 255, 255))
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.width + 20
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
