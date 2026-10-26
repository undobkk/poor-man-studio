#!/usr/bin/env python3
"""Turn the Stage 1 shot list (markdown) into a boarding_sheet spec.

Closes the gap between the two halves of the skill: the shot list is the source
of truth for numbering, shot sizes, durations and continuity notes, so the sheet
should be generated from it rather than retyped. Retyping is where panel numbers
and durations drift apart, and a board whose numbers disagree with the shot list
is worse than no board.

Panels find their art by convention: <art-dir>/panel-<NN>.png. Anything missing
gets a hatched TO BE DRAWN card written to <art-dir>, so a half-finished board
still prints — with its holes visible, which is the point.

Usage:
    python3 shotlist_to_spec.py SHOTLIST.md ART_DIR spec.json \\
        --production "FILM TITLE" [--subtitle "..."] [--version v12] \\
        [--date 2026-09-03] [--format 16:9] [--only 15,16,34,35]
"""
import argparse
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

SCENE_RE = re.compile(r"^##\s+(Scene\s+(\d+)|End card)\b(.*)$", re.I)
ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|(.+)\|\s*$")
TRANSITION_RE = re.compile(r"\b(MATCH CUT|DISSOLVE|SMASH CUT|WIPE|FADE)\b", re.I)

# ponytail: keyword pass, not sound design. It gives the board a first SFX
# column to react to; a supervisor edits it. Cheaper than leaving it blank and
# far cheaper than pretending to design sound from a shot list.
SFX = [
    (r"\brain\b", "rain on leaves, building"),
    (r"\bwater|stream|lagoon\b", "water over stone"),
    (r"\bbird|nest|roost\b", "birdcall, wingbeat"),
    (r"\brun|running|walk|walking|step|steps\b", "footsteps"),
    (r"\bdoor|doorway\b", "door, room tone shift"),
    (r"\bwind|canopy|leaves\b", "wind through leaves"),
    (r"\bhand|hands|touch|reach\b", "cloth and skin, close and quiet"),
    (r"\bsoil|plant|planting|seedling\b", "soil, small movements"),
    (r"\bdrawing|drawings|paper\b", "paper handled"),
    (r"\bcity|urban|traffic\b", "distant city hum"),
    (r"\bLOGO|SUPER|END CARD\b", "—"),
]


def sfx_for(text):
    hits = [lab for pat, lab in SFX if re.search(pat, text, re.I) and lab != "—"]
    return "; ".join(list(dict.fromkeys(hits))[:2])


def _font(size, bold=True):
    for path, idx in (("/System/Library/Fonts/Supplemental/SukhumvitSet.ttc",
                       5 if bold else 3),
                      ("/System/Library/Fonts/Supplemental/Arial.ttf", None)):
        try:
            return (ImageFont.truetype(path, size, index=idx) if idx is not None
                    else ImageFont.truetype(path, size))
        except OSError:
            continue
    return ImageFont.load_default()


def placeholder(path, number, brief):
    """A hatched 'not drawn yet' card — the board convention for a hole."""
    W, H = 800, 450
    im = Image.new("RGB", (W, H), (250, 250, 251))
    d = ImageDraw.Draw(im)
    for x in range(-H, W, 26):
        d.line([(x, H), (x + H, 0)], fill=(228, 228, 232), width=2)
    d.rectangle([0, 0, W - 1, H - 1], outline=(170, 170, 178), width=3)
    bh, by = 104, (H - 104) // 2
    d.rectangle([40, by, W - 40, by + bh], fill="white",
                outline=(170, 170, 178), width=2)
    d.text((60, by + 16), "TO BE DRAWN", font=_font(30), fill=(120, 120, 128))
    for i, ln in enumerate(_wrap(brief, 52)[:2]):
        d.text((60, by + 56 + i * 22), ln, font=_font(16, bold=False),
               fill=(120, 120, 128))
    d.text((W - 150, H - 34), f"PANEL {number}", font=_font(16),
           fill=(170, 170, 178))
    im.save(path)


def _wrap(text, n):
    out, cur = [], ""
    for w in str(text).split():
        if len(cur) + len(w) + 1 <= n:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


# Glyphs the multi-script sheet font has no coverage for. They render as empty
# boxes without erroring, so a shot list written with arrows quietly ships a
# board full of tofu — map them to ASCII at the source.
GLYPHS = {"\u2192": "->", "\u2190": "<-", "\u2191": "^", "\u2193": "v",
          "\u21d2": "=>", "\u2194": "<->"}


def clean(cell):
    """Markdown cell → plain text."""
    s = cell.strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    for bad, good in GLYPHS.items():
        s = s.replace(bad, good)
    return "" if s in ("—", "-", "") else s


def parse(md_path):
    scene, scene_no, panels = None, None, []
    shot_seq = 0
    for line in open(md_path, encoding="utf-8"):
        m = SCENE_RE.match(line)
        if m:
            scene_no = m.group(2) or "END"
            scene = m.group(0).lstrip("#").strip()
            shot_seq = 0
            continue
        r = ROW_RE.match(line)
        if not r:
            continue
        cells = [clean(c) for c in r.group(2).split("|")]
        if len(cells) < 5:
            continue
        # header/example rows from the template carry no numeric duration
        if not re.match(r"^[\d.]+\s*s?$", cells[3] or ""):
            continue
        shot_seq += 1
        num = r.group(1)
        sc = f"SC{int(scene_no):02d}" if str(scene_no).isdigit() else "END"
        action = cells[4] if len(cells) > 4 else ""
        note = cells[5] if len(cells) > 5 else ""
        panels.append({
            "number": num,
            "slug": f"{sc} / SH{shot_seq:02d}",
            "scene_no": str(scene_no),
            "scene": scene,
            "shot": " / ".join(x for x in (cells[0], cells[1]) if x) or "—",
            "camera": cells[2] or "static",
            "duration": cells[3],
            "action": action,
            "note": note,
            "sfx": sfx_for(action),
        })
    return panels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shotlist")
    ap.add_argument("art_dir")
    ap.add_argument("out")
    ap.add_argument("--production", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--sequence", default="Full board")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--date", default="")
    ap.add_argument("--format", dest="fmt", default="16:9")
    ap.add_argument("--only", default="",
                    help="comma-separated panel numbers to include")
    ap.add_argument("--scene-meta", default="",
                    help="JSON of per-scene key_message / ambient, keyed by scene no.")
    ap.add_argument("--prompts-dir", default="",
                    help="dir of prompts-scene<NN>.json — supplies the VISUAL field")
    a = ap.parse_args()

    panels = parse(a.shotlist)
    if a.only:
        keep = {x.strip() for x in a.only.split(",")}
        panels = [p for p in panels if p["number"] in keep]
    if not panels:
        raise SystemExit("no panels parsed — check the shot list table format")

    meta = json.load(open(a.scene_meta, encoding="utf-8")) if a.scene_meta else {}
    # Scene-meta is hand-written and routinely pasted from a deck, so it carries
    # the same unsupported glyphs the shot list does. Sanitize it on the way in
    # rather than trusting whoever wrote it.
    for m in meta.values():
        for k, v in list(m.items()):
            if isinstance(v, str):
                for bad, good in GLYPHS.items():
                    v = v.replace(bad, good)
                m[k] = v
    visuals = {}
    if a.prompts_dir:
        import glob
        for f in glob.glob(os.path.join(a.prompts_dir, "prompts-scene*.json")):
            for k, v in json.load(open(f, encoding="utf-8")).items():
                # The prompt's opening sentences are the visual description.
                # Drop the trailing style boilerplate, and drop the leading
                # framing sentence too — shot size, angle and move already have
                # their own columns, so repeating them here wastes the space
                # this field exists to use.
                txt = v.split(" Stylized 3D")[0].strip()
                first, _, rest = txt.partition(". ")
                if re.match(r"^(Extreme |Medium |Wide |Close|Tight)", first):
                    txt = rest.strip() or txt
                for bad, good in GLYPHS.items():
                    txt = txt.replace(bad, good)
                visuals[k] = txt

    os.makedirs(a.art_dir, exist_ok=True)
    missing = 0
    for p in panels:
        n = int(p["number"])
        real = os.path.join(a.art_dir, f"panel-{n:02d}.png")
        todo = os.path.join(a.art_dir, f"panel-{n:02d}.todo.png")
        if os.path.exists(real):
            # Real art always wins, and its arrival silently retires the card.
            if os.path.exists(todo):
                os.remove(todo)
            p["image"] = os.path.abspath(real)
        else:
            # Placeholders are named apart from real art on purpose: writing them
            # as panel-NN.png makes the next run see a file and report the board
            # complete, so the holes vanish from the count that exists to show them.
            placeholder(todo, p["number"], p["action"] or p.get("scene", ""))
            p["image"] = os.path.abspath(todo)
            missing += 1
        m = meta.get(p.get("scene_no", ""), {})
        p["key_message"] = m.get("key_message", "")
        p["ambient"] = m.get("ambient", "")
        # The scene's script text, verbatim, on EVERY panel of the scene (user, 2026-10-16:
        # "fill every text to all panel"). The reader sees the source beside each frame.
        p["script"] = m.get("script", "")
        # Voiceover: an inline `VO: "..."` in the action belongs to that panel;
        # otherwise the scene's narration sits on the scene's FIRST panel.
        # Every other panel prints "-" rather than nothing — a blank row is
        # ambiguous (no VO, or nobody filled it in?), an explicit dash says the
        # shot plays without narration, which is a decision the board records.
        inline = re.search(r'VO:\s*[""\"]?([^""\"]+)[""\"]?', p.get("action", ""))
        if inline:
            p["voiceover"] = inline.group(1).strip()
        elif p.get("slug", "").endswith("SH01") and m.get("voiceover"):
            p["voiceover"] = m["voiceover"]
        else:
            p["voiceover"] = "-"
        # VISUAL exists to add what ACTION cannot say. When the prompt was
        # built straight from the action line the two come out identical, and
        # printing the same sentence under two labels reads as padding rather
        # than detail — so drop it at the source, where every renderer sees it.
        vis = visuals.get(p["number"], "")
        norm = lambda t: re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()
        p["visual"] = "" if norm(vis) == norm(p.get("action")) else vis
        # Carry a transition onto the previous panel: the cut belongs between
        # two frames, and the sheet prints it under the frame it follows.
        p.pop("scene", None)
        p.pop("scene_no", None)

    for i, p in enumerate(panels[:-1]):
        nxt = panels[i + 1]
        m = TRANSITION_RE.search(nxt.get("action", "") + " " + nxt.get("note", ""))
        p["transition_after"] = m.group(1).upper() if m else "CUT"

    spec = {"production": a.production, "subtitle": a.subtitle,
            "sequence": a.sequence, "format": a.fmt, "version": a.version,
            "date": a.date, "panels": panels}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    print(f"wrote {a.out} — {len(panels)} panels, "
          f"{len(panels)-missing} with art, {missing} awaiting art")


if __name__ == "__main__":
    main()
