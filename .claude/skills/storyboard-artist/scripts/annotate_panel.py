#!/usr/bin/env python3
"""Burn standard storyboard annotations onto a generated panel image.

Adds: a bottom info bar (panel number, shot size/angle, duration) and a
bold camera-movement arrow near the frame edge, per the conventions in
../references/shot-notation.md.

Usage:
    python3 annotate_panel.py IN.png OUT.png \
        --number 4 --shot "MS / eye-level" --movement pan-right \
        --duration 3.5 [--action "Dad turns to camera"]

ponytail: PIL-only, no layout engine — good enough for a corner badge + one
arrow. If frames need multiple arrows (camera + subject) or dashed subject
arrows, extend --movement to accept a comma list rather than reaching for a
new library.
"""
import argparse
from PIL import Image, ImageDraw, ImageFont

MOVEMENTS = {
    "static": None,
    "pan-left": ("curve", "left"),
    "pan-right": ("curve", "right"),
    "tilt-up": ("straight", "up"),
    "tilt-down": ("straight", "down"),
    "zoom-in": ("zoom", "in"),
    "zoom-out": ("zoom", "out"),
    "dolly-in": ("zoom", "in"),
    "dolly-out": ("zoom", "out"),
    "track-left": ("straight", "left"),
    "track-right": ("straight", "right"),
}


def _font(size):
    for candidate in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_arrow(draw, xy0, xy1, width, fill):
    draw.line([xy0, xy1], fill=fill, width=width)
    import math
    ang = math.atan2(xy1[1] - xy0[1], xy1[0] - xy0[0])
    head = 18 + width
    for side in (0.5, -0.5):
        a = ang + math.pi - side
        draw.line(
            [xy1, (xy1[0] + head * math.cos(a), xy1[1] + head * math.sin(a))],
            fill=fill, width=width,
        )


def draw_movement(draw, w, h, movement):
    spec = MOVEMENTS.get(movement)
    if not spec:
        return
    kind, direction = spec
    fill = (255, 40, 40, 255)
    edge = 22
    if kind == "straight":
        if direction == "up":
            draw_arrow(draw, (w - edge, h * 0.7), (w - edge, h * 0.3), 8, fill)
        elif direction == "down":
            draw_arrow(draw, (w - edge, h * 0.3), (w - edge, h * 0.7), 8, fill)
        elif direction == "left":
            draw_arrow(draw, (w * 0.7, edge), (w * 0.3, edge), 8, fill)
        elif direction == "right":
            draw_arrow(draw, (w * 0.3, edge), (w * 0.7, edge), 8, fill)
    elif kind == "curve":
        y = edge
        x0, x1 = (w * 0.65, w * 0.35) if direction == "left" else (w * 0.35, w * 0.65)
        draw.arc([x0 - 60, y - 30, x0 + 60, y + 30], 200, 340, fill=fill, width=8)
        draw_arrow(draw, (x0, y), (x1, y), 8, fill)
    elif kind == "zoom":
        cx, cy = w / 2, h / 2
        r_in, r_out = 40, 90
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            if direction == "in":
                draw_arrow(draw, (cx + dx * r_out, cy + dy * r_out), (cx + dx * r_in, cy + dy * r_in), 6, fill)
            else:
                draw_arrow(draw, (cx + dx * r_in, cy + dy * r_in), (cx + dx * r_out, cy + dy * r_out), 6, fill)


def annotate(in_path, out_path, number, shot, movement, duration, action=None,
             bar=True):
    """Draw the camera-movement arrow, and optionally the info bar.

    When these panels feed boarding_sheet.py, pass bar=False: the sheet prints
    the same metadata in its own column, and burning a bar into the frame just
    covers the bottom of the composition the panel exists to show.
    """
    img = Image.open(in_path).convert("RGBA")
    w, h = img.size
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    draw_movement(draw, w, h, movement)

    if not bar:
        out = Image.alpha_composite(img, overlay).convert("RGB")
        out.save(out_path)
        return

    bar_h = max(64, h // 10)
    draw.rectangle([0, h - bar_h, w, h], fill=(0, 0, 0, 190))

    pad = bar_h // 6
    num_font = _font(bar_h // 2)
    meta_font = _font(bar_h // 4)

    draw.text((pad, h - bar_h + pad // 2), f"#{number}", font=num_font, fill=(255, 255, 255, 255))
    num_w = draw.textlength(f"#{number}  ", font=num_font)

    meta_lines = f"{shot}    {duration}s    {movement}"
    draw.text((pad + num_w, h - bar_h + pad), meta_lines, font=meta_font, fill=(220, 220, 220, 255))
    if action:
        draw.text((pad + num_w, h - bar_h + pad + bar_h // 3), action, font=meta_font, fill=(180, 220, 255, 255))

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(out_path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("in_path")
    p.add_argument("out_path")
    p.add_argument("--number", required=True)
    p.add_argument("--shot", required=True, help='e.g. "MS / eye-level"')
    p.add_argument("--movement", default="static", choices=list(MOVEMENTS))
    p.add_argument("--duration", required=True)
    p.add_argument("--action", default=None)
    p.add_argument("--no-bar", action="store_true",
                   help="arrows only — use when the panel goes into a boarding sheet")
    a = p.parse_args()
    annotate(a.in_path, a.out_path, a.number, a.shot, a.movement, a.duration,
             a.action, bar=not a.no_bar)
    print(f"wrote {a.out_path}")
