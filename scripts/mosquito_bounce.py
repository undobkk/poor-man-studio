#!/usr/bin/env python3
"""Mosquito gets whacked, then bounces off toward the camera. 2D-game style.

Usage: python3 mosquito_bounce.py [src.png] [out.mp4]
Keeps the green screen background so the result stays keyable.
"""
import math, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
import numpy as np

SRC = Path(sys.argv[1])  # green-screen sprite PNG
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else
           "output/mosquito_bounce.mp4")
W, H, FPS = 1920, 1080, 30
DUR = 2.8

def cut_sprite(path):
    """Key out the flat green background -> RGBA sprite cropped to the bug."""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    bg = a[0, 0]                                   # corner = background colour
    dist = np.abs(a - bg).sum(2)
    alpha = np.where(dist < 90, 0, 255).astype(np.uint8)  # ponytail: hard key, flat bg so no spill fix needed
    rgba = np.dstack([np.asarray(im), alpha])
    sp = Image.fromarray(rgba, "RGBA")
    box = sp.getbbox()
    return sp.crop(box), tuple(int(c) for c in bg), box

def ease_in(t, p=3.0):   return t ** p
def ease_out(t, p=3.0):  return 1 - (1 - t) ** p

def pose(t):
    """t in 0..1 -> (scale, squash, angle_deg, dx, dy).

    Sharp hit up-and-right of centre, a long slow tumbling hang while it is
    still far away, then a whip-fast launch at the camera and three decaying
    overshoots onto the reference pose, which is the last frame exactly.
    """
    X0, Y0 = 230, -150                             # start point: right + above centre

    if t < 0.08:                                   # THE HIT: pinned in place, crushed flat
        k = t / 0.08
        return 0.055 + 0.02 * k, 0.30 + 0.35 * k, 60 * k, X0, Y0

    if t < 0.53:                                   # long slow hang: drifting, tumbling, tiny
        k = (t - 0.08) / 0.45
        return (0.075 + 0.03 * k, 0.65 + 0.35 * k, 60 + 190 * k,
                X0 - 25 * k, Y0 + 18 * k)

    if t < 0.70:                                   # launch: whips at the lens, stretched thin
        k = (t - 0.53) / 0.17
        e = ease_out(k, 4.0)                       # almost all the travel in the first frames
        stretch = 1.0 + 0.55 * (1 - k) ** 2        # speed stretch, gone by the end of the rush
        return (0.105 + 1.07 * e, stretch, 250 + 1190 * e,
                (X0 - 25) * (1 - e), (Y0 + 18) * (1 - e))

    k = (t - 0.70) / 0.20                          # snappy triple overshoot, squash <-> stretch
    d = math.exp(-5.0 * k) * math.cos(k * math.pi * 5.5)
    return 1.0 + 0.22 * d, 1.0 - 0.20 * d, 1440 - 14 * d, 9 * d, -14 * d

def main():
    sprite, bg, sprite_box = cut_sprite(SRC)   # anchor on the bug's real position
    n = int(DUR * FPS)
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(n):
            s, sq, ang, dx, dy = pose(i / (n - 1))
            w = max(2, int(sprite.width * s))
            h = max(2, int(sprite.height * s * sq))
            f = sprite.resize((w, h), Image.LANCZOS).rotate(ang, Image.BICUBIC, expand=True)
            frame = Image.new("RGB", (W, H), bg)
            if i < 2:                              # ponytail: 2-frame white flash = the punch
                f = Image.composite(Image.new("RGB", f.size, "white"), f.convert("RGB"),
                                    Image.new("L", f.size, 200 - 120 * i)).convert("RGBA")
                f.putalpha(sprite.resize((w, h), Image.LANCZOS).rotate(ang, Image.BICUBIC,
                                                                      expand=True).getchannel("A"))
            bx, by = sprite_box[0] + sprite.width / 2, sprite_box[1] + sprite.height / 2
            frame.paste(f, (int(bx + dx - f.width / 2), int(by + dy - f.height / 2)), f)
            frame.save(f"{tmp}/f{i:04d}.png")
        Image.open(SRC).convert("RGB").save(f"{tmp}/f{n-1:04d}.png")  # last frame == reference
        OUT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                        "-i", f"{tmp}/f%04d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(OUT)], check=True)
    print(OUT)

if __name__ == "__main__":
    main()
