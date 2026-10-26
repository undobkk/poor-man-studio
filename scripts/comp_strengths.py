#!/usr/bin/env python3
"""Composite step1/step2/step3 single-figure renders into one 16:9 sheet.

Usage: comp_strengths.py <steps-dir> <out.png>
Figures are trimmed to their ink and scaled to a common height, so the three
render steps line up even when the model drifted the framing.
"""
import sys
import numpy as np
from PIL import Image

SH_W, SH_H = 2400, 1350


def trim(path):
    im = Image.open(path).convert('RGB')
    a = np.array(im).max(axis=2) < 245
    r, c = np.where(a.sum(1) > 0)[0], np.where(a.sum(0) > 0)[0]
    return im.crop((c.min(), r.min(), c.max() + 1, r.max() + 1))


d, out = sys.argv[1], sys.argv[2]
figs = [trim(f'{d}/{n}.png') for n in ('step1-real', 'step2-mid', 'step3-cartoon')]
fh = int(SH_H * 0.86)
figs = [f.resize((max(1, int(f.width * fh / f.height)), fh)) for f in figs]
sheet = Image.new('RGB', (SH_W, SH_H), 'white')
slot = SH_W // 3
for i, f in enumerate(figs):
    sheet.paste(f, (slot * i + (slot - f.width) // 2, int(SH_H * 0.07)))
sheet.save(out)
print(f'wrote {out} {sheet.size}')
