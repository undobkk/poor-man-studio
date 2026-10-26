#!/usr/bin/env python3
"""Labelled pixel grid for reading landmark coordinates off an image.

usage: grid.py IMG OUT.png [--step 50] [--zoom x0,y0,x1,y1 [--scale 2]]
Labels are in ORIGINAL image pixels, also on the zoom output, so readings need no conversion
beyond: orig = zoom_origin + zoom_px / scale.
"""
import argparse
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("img")
ap.add_argument("out")
ap.add_argument("--step", type=int, default=50)
ap.add_argument("--zoom")
ap.add_argument("--scale", type=int, default=2)
a = ap.parse_args()

im = Image.open(a.img).convert("RGBA")
bg = Image.new("RGB", im.size, (40, 40, 40))
bg.paste(im, mask=im.split()[3])
im = bg
d = ImageDraw.Draw(im)
for x in range(0, im.width, a.step):
    d.line([(x, 0), (x, im.height)], fill=(255, 255, 0), width=1)
    d.text((x + 2, 2), str(x), fill=(255, 255, 0))
for y in range(0, im.height, a.step):
    d.line([(0, y), (im.width, y)], fill=(255, 255, 0), width=1)
    d.text((2, y + 2), str(y), fill=(255, 255, 0))
if a.zoom:
    x0, y0, x1, y1 = (int(v) for v in a.zoom.split(","))
    im = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * a.scale, (y1 - y0) * a.scale), Image.LANCZOS)
im.save(a.out)
print(a.out, im.size)
