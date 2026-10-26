#!/usr/bin/env python3
"""v2 -- mosquito gets whacked, hangs far off, then bounces off toward the camera.

Smoother than v1: 60fps, one continuous approach curve instead of hard phase
splits, sub-pixel affine placement, and 3-sample motion blur on every frame.
Last frame is the reference image, exactly. Green screen stays keyable.

Usage: python3 mosquito_bounce_v2.py [src.png] [out.mp4]
"""
import math, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
import numpy as np

SRC = Path(sys.argv[1])  # green-screen sprite PNG
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else
           "output/mosquito_bounce_v2.mp4")
W, H, FPS, DUR = 1920, 1080, 60, 2.8
SUB = 3                    # motion-blur sub-samples per frame
S0 = 0.055                 # how small it starts (far away)
X0, Y0 = 230, -150         # start point: right + above centre
SPIN = 1440                # multiple of 360 so it lands upright

def cut_sprite(path):
    """Key out the flat green background -> RGBA sprite + its box + bg colour."""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    bg = a[0, 0]
    alpha = np.where(np.abs(a - bg).sum(2) < 90, 0, 255).astype(np.uint8)
    sp = Image.fromarray(np.dstack([np.asarray(im), alpha]), "RGBA")
    box = sp.getbbox()
    return sp.crop(box), box, tuple(int(c) for c in bg)

def smootherstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)     # zero velocity at both ends

def approach(t):
    """0 -> 1 depth progress. Slow hang, steep whip, soft landing."""
    return smootherstep((t - 0.06) / 0.66) ** 2.4

def pose(t):
    """t in 0..1 -> (scale_x, scale_y, angle_deg, dx, dy).

    One continuous approach curve `a` drives depth, spin and travel together, so
    there are no velocity jumps between beats. Slow start, steep middle, soft
    landing, plus a damped spring that only wakes up once it arrives.
    """
    a = approach(t)
    spring = 0.0
    if t > 0.72:                                   # arrival wobble, dies out smoothly
        u = (t - 0.72) / 0.28
        spring = math.exp(-5.5 * u) * math.sin(u * math.pi * 4.5)

    depth = math.exp(math.log(S0) * (1 - a))       # exponential in depth = real camera feel
    scale = depth * (1 + 0.20 * spring)
    crush = 0.32 + 0.68 * smootherstep(t / 0.16)   # the hit: flattened, then recovers
    speed = (approach(t + 0.008) - approach(t - 0.008)) / 0.016     # depth velocity
    stretch = 1 + 0.35 * min(1.0, speed / 2.5)                      # stretch while it whips in
    return (scale / math.sqrt(stretch), scale * crush * stretch * (1 - 0.18 * spring),
            SPIN * a - 12 * spring, X0 * (1 - a) - 22 * a, Y0 * (1 - a) + 16 * a)

def draw(sprite, sx, sy, ang, cx, cy, bgimg):
    """Sub-pixel scale+rotate+place. Pre-shrink with LANCZOS so small = clean."""
    w = max(1, round(sprite.width * sx))
    h = max(1, round(sprite.height * sy))
    s = sprite.resize((w, h), Image.LANCZOS)
    rx, ry = (sprite.width * sx) / w, (sprite.height * sy) / h   # leftover sub-pixel scale
    th = math.radians(ang)
    cos, sin = math.cos(th), math.sin(th)
    a_, b_ = cos / rx, sin / rx
    d_, e_ = -sin / ry, cos / ry
    m = (a_, b_, w / 2 - (a_ * cx + b_ * cy), d_, e_, h / 2 - (d_ * cx + e_ * cy))
    layer = s.transform((W, H), Image.AFFINE, m, Image.BICUBIC)
    return Image.alpha_composite(bgimg, layer), layer

def main():
    sprite, box, bg = cut_sprite(SRC)
    cx0, cy0 = box[0] + sprite.width / 2, box[1] + sprite.height / 2
    bgimg = Image.new("RGBA", (W, H), bg + (255,))
    n = int(DUR * FPS)
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(n):
            acc = np.zeros((H, W, 3), np.float32)
            for j in range(SUB):                   # motion blur: average sub-frame samples
                t = (i + (j + 0.5) / SUB - 0.5) / (n - 1)
                sx, sy, ang, dx, dy = pose(min(1.0, max(0.0, t)))
                f, _ = draw(sprite, sx, sy, ang, cx0 + dx, cy0 + dy, bgimg)
                acc += np.asarray(f.convert("RGB"), np.float32)
            frame = Image.fromarray((acc / SUB).round().astype(np.uint8))
            if i < 3:                              # ponytail: 3-frame white flash = the punch
                sx, sy, ang, dx, dy = pose(i / (n - 1))
                _, layer = draw(sprite, sx, sy, ang, cx0 + dx, cy0 + dy, bgimg)
                k = 0.75 - 0.25 * i
                mask = layer.getchannel("A").point(lambda v, k=k: int(v * k))
                frame.paste(Image.new("RGB", (W, H), "white"), (0, 0), mask)
            frame.save(f"{tmp}/f{i:04d}.png")
        Image.open(SRC).convert("RGB").save(f"{tmp}/f{n-1:04d}.png")   # land on the reference
        OUT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                        "-i", f"{tmp}/f%04d.png", "-c:v", "libx264", "-crf", "16",
                        "-pix_fmt", "yuv420p", str(OUT)], check=True)
    print(OUT)

if __name__ == "__main__":
    main()
