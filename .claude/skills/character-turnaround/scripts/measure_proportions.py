#!/usr/bin/env python3
"""Pixel-box proportion measurement for character turnarounds.

Usage:
    python3 measure_proportions.py <reference.png> [<generated_frame.png> ...]

For each image, prints the figure's bounding box, W:H ratio, widest row, and
the vertical COLOR BANDS down the central strip (40-60% of figure width) as
percentages of figure height. Run it on the reference BEFORE writing the
identity lock (use the numbers, not adjectives), then on every generated frame
and diff the band table against the reference (tolerance ~2-3% per boundary).

Figure mask: alpha channel when present and meaningful, else near-white key
(generated frames come back on opaque white).
"""
import sys
import numpy as np
from PIL import Image


def measure(path):
    a = np.array(Image.open(path).convert('RGBA'))
    alpha, rgb = a[:, :, 3], a[:, :, :3].astype(int)
    m = alpha > 10
    if m.all() or not m.any():                    # opaque image -> white-key
        m = rgb.max(axis=2) < 245
    rows = np.where(m.sum(axis=1) > 0)[0]
    cols = np.where(m.sum(axis=0) > 0)[0]
    if not len(rows):
        print(f'== {path}: empty figure'); return
    y0, y1, x0, x1 = rows.min(), rows.max(), cols.min(), cols.max()
    H, W = y1 - y0 + 1, x1 - x0 + 1
    print(f'== {path}')
    print(f'figure bbox {W}x{H}  W:H = 1:{H/W:.2f}')
    widths = m.sum(axis=1)
    wy = int(np.argmax(widths))
    print(f'widest row at {(wy-y0)/H*100:.0f}% down '
          f'({widths[wy]/W*100:.0f}% of bbox width)')

    # vertical color bands down the central strip
    cx0, cx1 = int(x0 + 0.40 * W), int(x0 + 0.60 * W)
    bands = []                                    # [ystart, yend, color, n]
    for y in range(y0, y1 + 1):
        sel = m[y, cx0:cx1]
        col = (np.median(rgb[y, cx0:cx1][sel], axis=0)
               if sel.sum() >= max(3, (cx1 - cx0) // 10) else None)
        prev = bands[-1] if bands else None
        same = (prev is not None
                and (col is None) == (prev[2] is None)
                and (col is None or np.abs(col - prev[2]).max() < 40))
        if same:
            prev[1] = y
            if col is not None:
                prev[2] = (prev[2] * prev[3] + col) / (prev[3] + 1)
                prev[3] += 1
        else:
            bands.append([y, y, col, 1])
    print('central-strip bands (% of figure height, top->bottom):')
    for b in bands:
        if b[1] - b[0] < H * 0.02:                # skip slivers
            continue
        c = 'gap' if b[2] is None else 'rgb(%d,%d,%d)' % tuple(b[2])
        print(f'  {(b[0]-y0)/H*100:4.0f}% -> {(b[1]-y0)/H*100:4.0f}%  {c}')
    print()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        measure(p)
