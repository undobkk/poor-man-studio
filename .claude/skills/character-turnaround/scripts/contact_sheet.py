#!/usr/bin/env python3
"""Tile turnaround frames into one horizontal contact sheet on a white background.

Usage:
    contact_sheet.py <dir-or-frames...> <output.png> [--height 520] [--pad 8]

If the first arg is a directory, every `*_turn_*.png` inside it is used, sorted by
the numeric angle in the filename (…_turn_045.png -> 45) so the rotation reads in
order. Otherwise pass the frame paths explicitly followed by the output path.

Needs Pillow (`pip install pillow`). Kept dependency-light on purpose — this only
exists so the reviewer can see the whole 360° at a glance and catch a frame that
drifted off-model or under/over-rotated.
"""
import os
import re
import sys
import glob


def angle_key(path):
    m = re.search(r"turn[_-]?(\d+)", os.path.basename(path))
    return int(m.group(1)) if m else 0


def collect(args):
    if len(args) == 1 and os.path.isdir(args[0]):
        frames = glob.glob(os.path.join(args[0], "*_turn_*.png"))
        if not frames:  # fall back to any png that isn't already a contact sheet
            frames = [p for p in glob.glob(os.path.join(args[0], "*.png"))
                      if "contactsheet" not in os.path.basename(p)]
        return sorted(frames, key=angle_key)
    return list(args)


def main(argv):
    height, pad = 520, 8
    rest = []
    i = 0
    while i < len(argv):
        if argv[i] == "--height":
            height = int(argv[i + 1]); i += 2
        elif argv[i] == "--pad":
            pad = int(argv[i + 1]); i += 2
        else:
            rest.append(argv[i]); i += 1

    if len(rest) < 2:
        sys.exit("usage: contact_sheet.py <dir-or-frames...> <output.png> "
                 "[--height N] [--pad N]")

    from PIL import Image  # imported here so --help works without Pillow

    out = rest[-1]
    frames = collect(rest[:-1])
    if not frames:
        sys.exit("no frames found")

    scaled = []
    for f in frames:
        im = Image.open(f).convert("RGB")
        w, h = im.size
        scaled.append(im.resize((max(1, int(w * height / h)), height)))

    total_w = sum(im.size[0] for im in scaled) + pad * (len(scaled) + 1)
    sheet = Image.new("RGB", (total_w, height + pad * 2), "white")
    x = pad
    for im in scaled:
        sheet.paste(im, (x, pad))
        x += im.size[0] + pad
    sheet.save(out)
    print(f"wrote {out} ({sheet.size[0]}x{sheet.size[1]}, {len(scaled)} frames)")


if __name__ == "__main__":
    main(sys.argv[1:])
