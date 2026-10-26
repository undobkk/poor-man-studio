#!/usr/bin/env python3
"""Render a shot list + panels as a conventional boarding sheet PDF.

Follows the layout a live-action/animation boarding sheet actually uses:
a title block on every page, then one row per panel — panel number and slug
in a left gutter, the clean frame in the middle, and the shot metadata broken
into labelled fields on the right (SHOT / CAMERA / DUR / ACTION / DIALOGUE).
Transitions print on a strip between panels, because the cut between two
frames is information the sheet has to carry.

Frames go in clean: arrows belong on the image, text belongs beside it.
Generate panels with `annotate_panel.py --no-bar` for this.

Usage:
    python3 boarding_sheet.py spec.json out.pdf

spec.json:
{
  "production": "FILM TITLE",
  "subtitle": "Client · project",
  "sequence": "Reel 1",
  "format": "16:9",
  "version": "v12",
  "date": "2026-09-03",
  "panels": [
    {"number": "15", "slug": "SC03 / SH02", "image": "panel-15.png",
     "shot": "CU / slight low", "camera": "static", "duration": "3s",
     "action": "...", "dialogue": "...", "note": "...",
     "transition_after": "MATCH CUT — eyes hold frame position"}
  ]
}

ponytail: Pillow straight to PDF. Every field is optional except number and
image, so the same script prints a rough sketch pass and a final board.
"""
import argparse
import json
import os
from PIL import Image, ImageDraw, ImageFont

# A4 landscape at 150 dpi — 16:9 frames want the width.
PAGE_W, PAGE_H = 1754, 1240
DPI = 150.0

# Every dimension below is in layout pixels at S = 1. --hires multiplies the
# canvas and all geometry together and raises the PDF resolution to match, so
# the physical page stays the same size while gaining real pixels. It is worth
# doing: the panel frames are ~1600px wide but an 8-up cell only uses ~400 of
# them at S = 1, so most of the source detail is discarded.
S = 1.0
_BASE = None


def px(n):
    return int(round(n * S))


def set_scale(scale):
    global S, PAGE_W, PAGE_H, MARGIN, HEADER_H, TRANSITION_H, NUM_COL, FRAME_COL, DPI, _BASE
    if _BASE is None:
        _BASE = (PAGE_W, PAGE_H, MARGIN, HEADER_H, TRANSITION_H, NUM_COL, FRAME_COL, DPI)
    bw, bh, bm, bhd, bt, bn, bf, bd = _BASE
    S = float(scale)
    PAGE_W, PAGE_H = px(bw), px(bh)
    MARGIN, HEADER_H, TRANSITION_H = px(bm), px(bhd), px(bt)
    NUM_COL, FRAME_COL = px(bn), px(bf)
    DPI = bd * S
MARGIN = 48
HEADER_H = 78
TRANSITION_H = 46
NUM_COL = 118
FRAME_COL = 900
ROWS_PER_PAGE = 2

# Grid mode (--per-page 8): 4x2 contact board. At this density the metadata
# cannot sit beside each frame, so it goes underneath as a compact caption —
# panel no., shot/camera/dur, one action line, and the continuity flag.
# 8-up comes in two shapes. Portrait 2x4 gives the biggest frames. Landscape
# 4x2 matches the 16:9 frame's own orientation and prints on a normal landscape
# sheet, at the cost of frame size — so it spends the freed vertical space on a
# fuller caption instead of leaving the bottom of the page blank.
GRID_COLS, GRID_ROWS = 2, 4
CAP_H = 96

# Two palettes. Dark is the default because the board is read on screen far more
# often than it is printed, and these are photographic frames — a black ground
# stops the page glare competing with the pictures. Values match the dark theme
# in board_html.py so the PDF and the browser agree.
THEMES = {
    "dark":  dict(BG=(20, 20, 22),  INK=(238, 238, 238), MUTED=(154, 154, 162),
                  RULE=(58, 58, 66), BAND=(30, 30, 34),  ACCENT=(255, 107, 107),
                  VO=(255, 214, 74)),
    "light": dict(BG=(255, 255, 255), INK=(17, 17, 17),  MUTED=(78, 78, 86),
                  RULE=(198, 198, 204), BAND=(243, 243, 245), ACCENT=(183, 28, 28),
                  VO=(150, 100, 0)),
}
BG = INK = MUTED = RULE = BAND = ACCENT = VO = None


def set_theme(name):
    global BG, INK, MUTED, RULE, BAND, ACCENT, VO
    t = THEMES[name]
    BG, INK, MUTED = t["BG"], t["INK"], t["MUTED"]
    RULE, BAND, ACCENT, VO = t["RULE"], t["BAND"], t["ACCENT"], t["VO"]


set_theme("dark")


# Sukhumvit covers Latin AND Thai in one face. Arial renders Thai as tofu
# boxes, which silently destroys any VO/SUPER line in a Thai script — so the
# multi-script font leads and Arial is only the fallback.
SUKHUMVIT = "/System/Library/Fonts/Supplemental/SukhumvitSet.ttc"


def _font(size, bold=False):
    size = max(1, int(round(size * S)))
    try:
        return ImageFont.truetype(SUKHUMVIT, size, index=5 if bold else 3)
    except OSError:
        pass
    cands = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if bold
             else ["/System/Library/Fonts/Supplemental/Arial.ttf"])
    cands += ["/System/Library/Fonts/Helvetica.ttc"]
    for c in cands:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            continue
    return ImageFont.load_default()


def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in str(text).split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_header(d, spec, page_no, pages_total):
    y = MARGIN - px(8)
    d.text((MARGIN, y), spec.get("production", "STORYBOARD"),
           font=_font(27, bold=True), fill=INK)
    sub = spec.get("subtitle", "")
    if sub:
        d.text((MARGIN, y + px(34)), sub, font=_font(16), fill=MUTED)

    bits = [("SEQUENCE", spec.get("sequence", "—")),
            ("FORMAT", spec.get("format", "—")),
            ("VERSION", spec.get("version", "—")),
            ("DATE", spec.get("date", "—")),
            ("PAGE", f"{page_no} / {pages_total}")]
    x = PAGE_W - MARGIN
    for label, val in reversed(bits):
        vw = max(d.textlength(val, font=_font(16, bold=True)),
                 d.textlength(label, font=_font(11, bold=True)))
        x -= vw + px(34)
        d.text((x, y + px(2)), label, font=_font(11, bold=True), fill=MUTED)
        d.text((x, y + px(18)), val, font=_font(16, bold=True), fill=INK)

    ry = MARGIN + HEADER_H - px(14)
    d.line([MARGIN, ry, PAGE_W - MARGIN, ry], fill=INK, width=max(1, px(2)))


def draw_field(d, x, y, w, label, value, font_v=None):
    """One labelled metadata field; returns the y after it."""
    if not value:
        return y
    d.text((x, y), label, font=_font(11, bold=True), fill=MUTED)
    y += 16
    fv = font_v or _font(15)
    for ln in wrap(d, value, fv, w):
        d.text((x, y), ln, font=fv, fill=INK)
        y += 19
    return y + 9


def draw_panel_row(page, d, p, top, row_h):
    """One panel row: number gutter | clean frame | ruled metadata form.

    The metadata side is laid out as fixed bands rather than flowing text.
    A short action line then leaves an empty *field* rather than a pool of
    raw white, which is the difference between a sheet that reads as a form
    and one that reads as unfinished.
    """
    left = MARGIN
    inner_pad = 12

    # ---- left gutter: panel number + slug
    d.rectangle([left, top, left + NUM_COL, top + row_h], fill=BAND)
    d.text((left + 12, top + 14), "PANEL", font=_font(11, bold=True), fill=MUTED)
    d.text((left + 12, top + 30), f"{p['number']}", font=_font(38, bold=True), fill=INK)
    if p.get("slug"):
        ty = top + 78
        for ln in wrap(d, p["slug"], _font(13, bold=True), NUM_COL - 22):
            d.text((left + 12, ty), ln, font=_font(13, bold=True), fill=MUTED)
            ty += 17

    # ---- centre: the frame, clean
    fx = left + NUM_COL + inner_pad
    box_w, box_h = FRAME_COL - inner_pad, row_h - 2 * inner_pad
    im = Image.open(p["image"]).convert("RGB")
    k = min(box_w / im.width, box_h / im.height, 1.6)
    im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    iy = top + (row_h - im.height) // 2
    page.paste(im, (fx, iy))
    d.rectangle([fx - 1, iy - 1, fx + im.width, iy + im.height],
                outline=INK, width=2)

    # ---- right: metadata as a ruled form
    ix = fx + FRAME_COL + 4
    right = PAGE_W - MARGIN
    iw = right - ix - 10
    d.line([ix - 10, top, ix - 10, top + row_h], fill=RULE, width=1)

    y = top + 12
    cols = [("SHOT", p.get("shot")), ("CAMERA", p.get("camera")),
            ("DUR", p.get("duration"))]
    cw = iw // 3
    for i, (lab, val) in enumerate(cols):
        d.text((ix + i * cw, y), lab, font=_font(11, bold=True), fill=MUTED)
        d.text((ix + i * cw, y + 18), str(val or "—"),
               font=_font(19, bold=True), fill=INK)
    y += 46
    d.line([ix - 10, y, right, y], fill=RULE, width=1)

    bands = [("ACTION", p.get("action"), 0.30, INK),
             ("DIALOGUE / VO", p.get("dialogue") or p.get("voiceover"), 0.24, VO),
             ("CONTINUITY", p.get("note"), 0.28, ACCENT),
             ("NOTES", None, 0.18, MUTED)]
    avail = (top + row_h) - y
    for i, (label, value, frac, colour) in enumerate(bands):
        bh = int(avail * frac)
        by = y + 9
        d.text((ix, by), label, font=_font(13, bold=True),
               fill=ACCENT if label == "CONTINUITY" else MUTED)
        by += 17
        if value:
            f = _font(17 if label in ("CONTINUITY", "NOTES") else 18)
            for ln in wrap(d, value, f, iw):
                if by > y + bh - 16:
                    break
                d.text((ix, by), ln, font=f, fill=colour)
                by += 19
        y += bh
        if i < len(bands) - 1:
            d.line([ix - 10, y, right, y], fill=RULE, width=1)

    d.rectangle([left, top, right, top + row_h], outline=INK, width=1)


def draw_transition(d, y, text):
    d.line([MARGIN, y + TRANSITION_H // 2, PAGE_W - MARGIN, y + TRANSITION_H // 2],
           fill=RULE, width=1)
    label = text or "CUT"
    f = _font(14, bold=True)
    tw = d.textlength(label, font=f)
    cx = (PAGE_W - tw) // 2
    d.rectangle([cx - 18, y + 8, cx + tw + 18, y + TRANSITION_H - 8], fill=BG)
    d.text((cx, y + 14), label, font=f,
           fill=ACCENT if text and text != "CUT" else MUTED)


def draw_grid_cell(page, d, p, x, y, w, h):
    """One cell of the contact board: frame above, labelled caption below.

    The caption is a labelled block, not a paragraph — VISUAL / ACTION / KEY /
    SFX / AMB / transition each on their own line with a small label. A
    reviewer scanning for one thing (what does it sound like? what is the cut?)
    finds it in the same place on every panel instead of reading prose.
    """
    fh = h - CAP_H
    im = Image.open(p["image"]).convert("RGB")
    k = min((w - px(8)) / im.width, (fh - px(8)) / im.height, 2.0)
    im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    ox = x + (w - im.width) // 2
    page.paste(im, (ox, y))
    d.rectangle([ox - 1, y - 1, ox + im.width, y + im.height],
                outline=INK, width=max(1, px(2)))

    big = CAP_H > px(120)          # landscape 4x2 has room for the full block
    fl = _font(14 if big else 11, bold=True)      # field label
    fv = _font(18 if big else 13)                 # field value
    lh = px(22 if big else 16)

    cy = y + im.height + px(9)
    d.text((x, cy), f"{p['number']}", font=_font(30 if big else 22, bold=True), fill=INK)
    nw = d.textlength(f"{p['number']}  ", font=_font(30 if big else 22, bold=True))
    if p.get("slug"):
        d.text((x + nw, cy + px(9)), p["slug"], font=_font(16 if big else 12, bold=True),
               fill=MUTED)
    meta = "  ·  ".join(str(v) for v in
                        (p.get("shot"), p.get("camera"), p.get("duration")) if v)
    d.text((x + nw, cy + px(30 if big else 21)), meta,
           font=_font(16 if big else 13, bold=True), fill=MUTED)
    cy += px(58 if big else 40)
    d.line([x, cy - px(6), x + w, cy - px(6)], fill=RULE, width=max(1, px(1)))

    limit = y + h - px(4)
    visual = p.get("visual", "")
    if visual.strip().rstrip(".") == (p.get("action") or "").strip().rstrip("."):
        visual = ""
    fields = [("VISUAL", visual, INK, 3),
              ("ACTION", p.get("action"), INK, 2),
              ("KEY", p.get("key_message"), INK, 2),
              ("VO", p.get("voiceover"), VO, 3),
              ("SFX (auto)", p.get("sfx"), MUTED, 1),
              ("AMB", p.get("ambient"), MUTED, 2),
              ("CONT.", p.get("note"), ACCENT, 2)] if big else [
              ("VO", p.get("voiceover"), VO, 2),
              ("ACTION", p.get("action"), INK, 2),
              ("CONT.", p.get("note"), ACCENT, 1)]

    # Measure the label column instead of hardcoding it: a longer label
    # ("SFX (auto)") silently collides with its own value otherwise.
    lab_w = int(max(d.textlength(lbl, font=fl) for lbl, *_ in fields)) + px(12)
    for label, value, colour, maxlines in fields:
        if not value or cy > limit - lh:
            continue
        d.text((x, cy + px(2)), label, font=fl, fill=MUTED)
        for i, ln in enumerate(wrap(d, value, fv, w - lab_w)[:maxlines]):
            if cy > limit - lh:
                break
            d.text((x + lab_w, cy), ln, font=fv, fill=colour)
            cy += lh
        cy += px(3)

    if p.get("transition_after") and cy <= limit - lh:
        d.text((x, cy + 1), ">> " + p["transition_after"],
               font=_font(13 if big else 11, bold=True), fill=ACCENT)


def build_grid(spec, out_path, landscape=False, per_page=8):
    global PAGE_W, PAGE_H, GRID_COLS, GRID_ROWS, CAP_H
    if landscape:
        # 6-up (3x2) gives noticeably larger frames than 4x2 at the same caption
        # size — the caption is the fixed cost, so fewer columns buys picture.
        GRID_COLS, GRID_ROWS = (3, 2) if per_page == 6 else (4, 2)
        avail = PAGE_H - (MARGIN + HEADER_H) - MARGIN
        # never let the caption take more than half the row
        CAP_H = min(px(344), int((avail / GRID_ROWS) * 0.52))
        if PAGE_W < PAGE_H:
            PAGE_W, PAGE_H = PAGE_H, PAGE_W
    elif PAGE_W > PAGE_H:
        PAGE_W, PAGE_H = PAGE_H, PAGE_W
    panels = spec["panels"]
    per = GRID_COLS * GRID_ROWS
    chunks = [panels[i:i + per] for i in range(0, len(panels), per)]
    pages = []
    for n, chunk in enumerate(chunks):
        page = Image.new("RGB", (PAGE_W, PAGE_H), BG)
        d = ImageDraw.Draw(page)
        draw_header(d, spec, n + 1, len(chunks))
        top = MARGIN + HEADER_H
        cw = (PAGE_W - 2 * MARGIN) // GRID_COLS
        ch = (PAGE_H - top - MARGIN) // GRID_ROWS
        for i, p in enumerate(chunk):
            draw_grid_cell(page, d, p,
                           MARGIN + (i % GRID_COLS) * cw,
                           top + (i // GRID_COLS) * ch,
                           cw - px(18), ch - px(12))
        pages.append(page)
    pages[0].save(out_path, "PDF", resolution=DPI, save_all=True,
                  append_images=pages[1:])
    return len(pages)


def build(spec, out_path):
    panels = spec["panels"]
    pages_total = (len(panels) + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    chunks = [panels[i:i + ROWS_PER_PAGE]
              for i in range(0, len(panels), ROWS_PER_PAGE)]
    out_pages = []

    for n, chunk in enumerate(chunks):
        page = Image.new("RGB", (PAGE_W, PAGE_H), BG)
        d = ImageDraw.Draw(page)
        draw_header(d, spec, n + 1, pages_total)

        top = MARGIN + HEADER_H
        avail = PAGE_H - top - MARGIN
        # Always size rows as if the page were full — otherwise the last page
        # of an odd-length board stretches one panel over the whole sheet and
        # reads as a layout error.
        row_h = (avail - (ROWS_PER_PAGE - 1) * TRANSITION_H) // ROWS_PER_PAGE

        for i, p in enumerate(chunk):
            draw_panel_row(page, d, p, top, row_h)
            top += row_h
            if i < len(chunk) - 1:
                draw_transition(d, top, p.get("transition_after"))
                top += TRANSITION_H
        out_pages.append(page)

    out_pages[0].save(out_path, "PDF", resolution=DPI, save_all=True,
                      append_images=out_pages[1:])
    return len(out_pages)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--landscape", action="store_true",
                    help="8-up only: 4x2 on a landscape sheet instead of 2x4 portrait")
    ap.add_argument("--hires", type=float, default=1.0, metavar="N",
                    help="render N x larger (3 = ~450dpi A4). Same physical page, "
                         "more pixels — uses the frames' native resolution")
    ap.add_argument("--fullhd", action="store_true",
                    help="1920x1080 pages (16:9 screen/deck) instead of A4")
    ap.add_argument("--light", action="store_true",
                    help="white background (default is dark, matching the HTML board)")
    ap.add_argument("--per-page", type=int, default=2, choices=(2, 6, 8),
                    help="2 = detail sheet (metadata beside frame); "
                         "8 = contact board (4x2, caption under frame)")
    a = ap.parse_args()
    set_theme("light" if a.light else "dark")
    if a.fullhd:
        PAGE_W, PAGE_H, DPI = 1920, 1080, 144.0   # 13.33x7.5in — deck widescreen
    if a.hires != 1.0:
        set_scale(a.hires)
    spec = json.load(open(a.spec))
    base = os.path.dirname(os.path.abspath(a.spec))
    for p in spec["panels"]:
        if not os.path.isabs(p["image"]):
            p["image"] = os.path.join(base, p["image"])
    n = (build_grid(spec, a.out, landscape=a.landscape, per_page=a.per_page)
         if a.per_page in (6, 8) else build(spec, a.out))
    print(f"wrote {a.out} — {n} page(s), {len(spec['panels'])} panels")
