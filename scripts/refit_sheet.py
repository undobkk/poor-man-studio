#!/usr/bin/env python3
"""Refit a white-background figure sheet to target proportions without redrawing.

  refit_sheet.py IN.png OUT.png [--wh 3.165] [--heads 8.75]

Per figure: widens (or narrows) the body below the neck toward width:height `wh`,
ramping from the neck to the shoulders so there is no seam, and rescales the head
so the figure measures `heads` tall. Faces are only scaled, never redrawn.
"""
import argparse, sys
import numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from measure_figure import measure

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--wh', type=float, default=3.165)
ap.add_argument('--heads', type=float, default=8.75)
a = ap.parse_args()

im = np.array(Image.open(a.src).convert('RGB')).astype(np.float32)
mask = im.max(axis=2) < 245
out = np.full_like(im, 255)
occ = np.where(mask.sum(0) > 0)[0]
runs, s, p = [], occ[0], occ[0]
for c in occ[1:]:
    if c - p > 20: runs.append((s, p)); s = c
    p = c
runs.append((s, p))

for x0, x1 in runs:
    m = mask[:, x0:x1 + 1]
    rows = np.where(m.sum(1) > 0)[0]; y0, y1 = rows.min(), rows.max()
    info = measure(m)
    H = y1 - y0 + 1
    neck = y0 + int(round(H / info['heads']))       # chin row in image coords
    chin = neck - y0
    k = info['wh'] / a.wh                            # >1 widens the body
    cx = (x0 + x1) / 2
    # body: row-wise horizontal resample about cx, ramped over one head-height
    ramp = max(1, chin)
    pad = int((x1 - x0) * max(0.0, k - 1)) + 4
    lo, hi = max(0, x0 - pad), min(im.shape[1], x1 + pad + 1)
    own = np.full((im.shape[0], im.shape[1], 3), 255, np.float32)   # this figure only
    own[:, x0:x1 + 1] = im[:, x0:x1 + 1]
    xs = np.arange(lo, hi)
    for y in range(neck, y1 + 1):
        f = 1 + (k - 1) * min(1.0, (y - neck) / ramp)
        src_x = cx + (xs - cx) / f
        for ch in range(3):
            out[y, lo:hi, ch] = np.minimum(out[y, lo:hi, ch], np.interp(src_x, np.arange(im.shape[1]), own[y, :, ch]))
    # head: scale so total height / head height == target
    sh = (H / chin - 1) / (a.heads - 1)              # solve (H - c + c*sh)/(c*sh) = heads
    head = Image.fromarray(im[y0:neck, x0:x1 + 1].astype(np.uint8))
    hw, hh = max(1, round(head.width * sh)), max(1, round(head.height * sh))
    head = np.array(head.resize((hw, hh), Image.LANCZOS)).astype(np.float32)
    ty, tx = neck - hh, int(round(cx - hw / 2))
    reg = out[ty:neck, tx:tx + hw]
    out[ty:neck, tx:tx + hw] = np.minimum(reg, head[:reg.shape[0], :reg.shape[1]])
    print(f'fig x{x0}-{x1}: heads {info["heads"]:.2f}->{a.heads}, W:H 1:{info["wh"]:.2f}->1:{a.wh}, body x{k:.3f}, head x{sh:.3f}')

out[out.min(axis=2) >= 245] = 255   # near-white background -> pure white, no box edges
Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(a.dst)
