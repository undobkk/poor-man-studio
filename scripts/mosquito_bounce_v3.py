#!/usr/bin/env python3
"""v3 -- mosquito gets whacked, hangs far off, then bounces off toward the camera.

Smooth like v2 (60fps, sub-pixel affine placement, 3-sample motion blur), but
it bursts out of the hit fast and decelerates the whole way in, braking hard
just before the lens.
Last frame is the reference image, exactly. Green screen stays keyable.

Usage: python3 mosquito_bounce_v3.py [src.png] [out.mp4]
"""
import math, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
import numpy as np

SRC = Path(sys.argv[1])  # green-screen sprite PNG
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else
           "output/mosquito_bouncev3.mp4")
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

# depth keyframes: (t, progress). Each key has zero velocity, so it slows into
# every one of them. Front-loaded: it covers most of the distance in the first
# third, then decelerates all the way to the lens.
KEYS = [(0.04, 0.0), (0.26, 0.60), (0.58, 0.87), (0.84, 0.955), (0.95, 1.0)]

def approach(t):
    """0 -> 1 depth progress: bursts out of the hit, then decelerates to the lens."""
    if t <= KEYS[0][0]:
        return 0.0
    if t >= KEYS[-1][0]:
        return 1.0
    for (t0, a0), (t1, a1) in zip(KEYS, KEYS[1:]):
        if t < t1:
            u = smootherstep((t - t0) / (t1 - t0))
            if (t0, a0) == KEYS[0]:
                u = u ** 0.55          # burst out of the hit, no wind-up
            return a0 + (a1 - a0) * u
    return 1.0

def pose(t):
    """t in 0..1 -> (scale_x, scale_y, angle_deg, dx, dy).

    One continuous approach curve `a` drives depth, spin and travel together, so
    there are no velocity jumps between beats. Slow start, steep middle, soft
    landing, plus a damped spring that only wakes up once it arrives.
    """
    a = approach(t)
    spring = 0.0
    if t > 0.95:                                   # arrival wobble, dies out smoothly
        u = (t - 0.95) / 0.10
        spring = math.exp(-4.5 * u) * math.sin(u * math.pi * 4.5)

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
