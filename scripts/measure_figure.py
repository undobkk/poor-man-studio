#!/usr/bin/env python3
"""Measure figure proportions against the 8-head canon.

Usage: measure_figure.py <image.png> [...]   # each image = ONE figure, or a
sheet of figures side by side on white (auto-split on white gutters).

Prints, per figure: height in heads, width:height, and the canon landmarks as
% of total height — crotch (canon 50%), knee (75%), shoulder, hip.
"""
import sys
import numpy as np
from PIL import Image

CANON = {'crotch': 50.0, 'knee': 75.0}  # 8-head canon, % of height from top


def figures(path):
    im = Image.open(path).convert('RGB')
    m = np.array(im).max(axis=2) < 245
    occ = np.where(m.sum(0) > 0)[0]
    runs, s, p = [], occ[0], occ[0]
    for c in occ[1:]:
        if c - p > 20:
            runs.append((s, p))
            s = c
        p = c
    runs.append((s, p))
    return [m[:, x0:x1 + 1] for x0, x1 in runs]


def measure(m):
    rows = np.where(m.sum(1) > 0)[0]
    y0, y1 = rows.min(), rows.max()
    m = m[y0:y1 + 1]
    H = m.shape[0]
    w = m.sum(1).astype(float)
    lo, hi = int(0.06 * H), int(0.30 * H)
    chin = int(np.argmin(w[lo:hi])) + lo          # neck = narrowest under head
    # crotch: topmost row below 40% with EXACTLY two runs (the two legs) and a
    # centred gap -- three runs means arm|torso|arm, not legs.
    W = m.shape[1]
    crotch = None
    for y in range(int(0.40 * H), int(0.75 * H)):
        xs = np.where(m[y])[0]
        if not len(xs):
            continue
        brk = np.where(np.diff(xs) > 1)[0]
        if len(brk) != 1:
            continue
        gap_mid = (xs[brk[0]] + xs[brk[0] + 1]) / 2
        if abs(gap_mid - W / 2) < 0.15 * W and xs[brk[0] + 1] - xs[brk[0]] > 0.03 * W:
            crotch = y
            break
    # knee: narrowest leg row between crotch and ankles
    knee = None
    if crotch:
        seg = w[crotch:int(0.93 * H)]
        if len(seg):
            knee = crotch + int(np.argmin(seg))
    return dict(H=H, heads=H / chin, wh=H / w.max(),
                crotch=None if crotch is None else crotch / H * 100,
                knee=None if knee is None else knee / H * 100)


def fmt(v):
    return '  n/a' if v is None else f'{v:5.1f}%'


if __name__ == '__main__':
    for path in sys.argv[1:]:
        for i, m in enumerate(figures(path), 1):
            r = measure(m)
            flag = ''
            if r['crotch'] is not None and abs(r['crotch'] - CANON['crotch']) > 3:
                flag = f"  <-- crotch off canon by {r['crotch'] - CANON['crotch']:+.1f}pts (legs too {'short' if r['crotch'] > 50 else 'long'})"
            print(f"{path} fig{i}: {r['heads']:.2f} heads | W:H 1:{r['wh']:.2f} | "
                  f"crotch {fmt(r['crotch'])} (canon 50%) | knee {fmt(r['knee'])} (canon 75%){flag}")
