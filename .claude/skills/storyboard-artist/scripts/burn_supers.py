#!/usr/bin/env python3
"""Burn each panel's SUPER into the centre of its frame.

A board that only *notes* its titles in the caption leaves the director
guessing whether the words fit, whether they collide with the subject, and
whether the frame has anywhere to put them. Compositing them onto the plate
answers all three at a glance, which is the whole reason to do it before the
edit rather than during.

The plate is never overwritten: originals are copied to `<art-dir>/plates/`
on first run and every burn is composited from that copy, so re-running with
different text is lossless.

Usage:
    python3 burn_supers.py ART_DIR supers.json [--size 0.052] [--dry-run]

supers.json:
    {"25": {"lines": [["Value beyond price.", 1.0]]},
     "49": {"lines": [["FOREST CORE - Over 30 rai", 1.0],
                      ["Recorded plant species  53 -> 557", 0.55],
                      ["Recorded animal species  83 -> 176", 0.55]]},
     "13": {"logo": "/abs/path/logo.png", "scale": 0.30}}

Each line carries its own size multiplier, so a headline and its supporting
stats keep their hierarchy.
"""
import argparse
import json
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FUTURA = "/System/Library/Fonts/Supplemental/Futura.ttc"
FALLBACK = "/System/Library/Fonts/Supplemental/Arial.ttf"


def font(px):
    try:
        return ImageFont.truetype(FUTURA, px, index=0)
    except OSError:
        return ImageFont.truetype(FALLBACK, px)


def scrim(size, strength=0.42):
    """Soft centre-weighted darkening so white type reads on any plate.

    A plain drop shadow fails on bright frames and a hard box looks pasted;
    a wide, very soft band behind the text block does neither.
    """
    W, H = size
    ys = np.linspace(0, 1, H)[:, None]
    band = np.exp(-((ys - 0.5) ** 2) / (2 * 0.16 ** 2))
    a = np.repeat(band, W, axis=1) * strength
    return Image.fromarray(
        np.dstack([np.zeros((H, W))] * 3 + [a * 255]).astype("uint8"), "RGBA")


def tracked_width(d, text, f, track):
    return sum(d.textlength(c, font=f) for c in text) + track * (len(text) - 1)


def draw_tracked(d, cx, y, text, f, fill, track):
    x = cx - tracked_width(d, text, f, track) / 2
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + track


def burn(plate_path, out_path, spec, base_size):
    im = Image.open(plate_path).convert("RGBA")
    W, H = im.size
    # Bright, busy plates need more scrim than dark ones — per-panel override.
    im = Image.alpha_composite(im, scrim((W, H), spec.get("scrim", 0.42)))
    d = ImageDraw.Draw(im)

    if spec.get("logo"):
        lg = Image.open(spec["logo"]).convert("RGBA")
        w = int(W * spec.get("scale", 0.30))
        h = int(lg.height * w / lg.width)
        if h > H * 0.62:
            h = int(H * 0.62); w = int(lg.width * h / lg.height)
        lg = lg.resize((w, h), Image.LANCZOS)
        im.alpha_composite(lg, ((W - w) // 2, (H - h) // 2))
        im.convert("RGB").save(out_path)
        return

    lines = spec["lines"]
    px = [max(11, int(W * base_size * m)) for _, m in lines]
    fonts = [font(p) for p in px]
    tracks = [p * 0.16 for p in px]
    gaps = [int(p * 0.62) for p in px]
    total = sum(px) + sum(gaps[:-1])
    y = (H - total) // 2
    for (text, _), f, p, tr, g in zip(lines, fonts, px, tracks, gaps):
        # shrink any line that would run into the frame edge
        while tracked_width(d, text, f, tr) > W * 0.86 and p > 12:
            p = int(p * 0.94); f = font(p); tr = p * 0.16
        draw_tracked(d, W / 2, y, text, f, (255, 255, 255, 255), tr)
        y += p + g
    im.convert("RGB").save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("art_dir")
    ap.add_argument("supers")
    ap.add_argument("--size", type=float, default=0.052,
                    help="headline cap size as a fraction of frame width")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    supers = json.load(open(a.supers, encoding="utf-8"))
    plates = os.path.join(a.art_dir, "plates")
    os.makedirs(plates, exist_ok=True)

    for num in sorted(supers, key=int):
        panel = os.path.join(a.art_dir, f"panel-{int(num):02d}.png")
        plate = os.path.join(plates, f"panel-{int(num):02d}.png")
        if not os.path.exists(panel):
            print(f"  {num}: no panel art, skipped"); continue
        if not os.path.exists(plate):
            shutil.copy(panel, plate)          # first run captures the clean plate
        if a.dry_run:
            print(f"  {num}: would burn {supers[num]}"); continue
        burn(plate, panel, supers[num], a.size)
        what = "logo" if supers[num].get("logo") else \
               " / ".join(t for t, _ in supers[num]["lines"])[:60]
        print(f"  {num}: {what}")
    print(f"done — plates kept in {plates}")


if __name__ == "__main__":
    main()
