#!/usr/bin/env python3
"""Build per-panel image prompts from the shot list + a style bible.

Two things keep a batch on-model, and both are mechanical rather than
inspired: every prompt states the shot size and angle in plain words, and
every prompt repeats the *same* style, light, palette, character and
environment text verbatim. Prompts written one at a time drift; prompts
assembled from one bible do not.

Usage:
    python3 panel_prompts.py SHOTLIST.md BIBLE.json ART_DIR out-prompts.json
        [--scene 01] [--only 4,5,7]

Skips panels that already have art in ART_DIR, so it is safe to re-run as
frames land. Panels whose action begins with BLACK are emitted to a
"black_cards" list instead — a black frame is a solid fill, not something
worth a generation.

BIBLE.json:
{
  "style": "...", "light": "...", "palette": "...",
  "characters": {"b": {"match": ["mr b", " b "], "desc": "..."}, ...},
  "environment": "...",
  "environment_cues": ["forest", "boardwalk", "canopy"],
  "negatives": "..."
}
"""
import argparse
import json
import os
import re

SIZE = {
    "ECU": "Extreme close-up",
    "CU": "Close-up",
    "MCU": "Medium close-up, head and shoulders",
    "MS": "Medium shot, waist up",
    "MLS": "Medium long shot, knees up",
    "WS": "Wide shot taking in the whole setting",
    "EWS": "Extreme wide shot, a vast open view",
}
ANGLE = {
    "eye-level": "camera at eye level",
    "low-angle": "low camera angle looking up",
    "high-angle": "high camera angle looking down",
    "straight-down": "straight-down overhead aerial view",
    "aerial": "aerial view from above",
    "OTS": "over-the-shoulder framing",
    "POV": "point-of-view framing",
}
MOVE_HINT = {
    "dolly-in": "composed for a slow push in",
    "dolly-out": "composed for a slow pull back",
    "zoom-in": "composed for a slow push in",
    "zoom-out": "composed for a slow pull back",
    "track-left": "composed for a lateral tracking move",
    "track-right": "composed for a lateral tracking move",
    "pan-left": "composed for a horizontal pan",
    "pan-right": "composed for a horizontal pan",
    "tilt-up": "composed for an upward tilt",
    "tilt-down": "composed for a downward tilt",
}


def shot_phrase(shot, camera):
    size, _, angle = (shot or "").partition("/")
    size, angle = size.strip(), angle.strip()
    bits = [SIZE.get(size.upper(), "")]
    for key, phrase in ANGLE.items():
        if key.lower() in angle.lower():
            bits.append(phrase)
            break
    hint = MOVE_HINT.get((camera or "").strip())
    if hint:
        bits.append(hint)
    return ", ".join(b for b in bits if b)


def strip_meta(action):
    """Drop board shorthand that would otherwise be drawn literally."""
    s = re.sub(r"\b(MATCH CUT|SMASH CUT|DISSOLVE|CUT)\b[ —-]*", "", action, flags=re.I)
    s = re.sub(r"\bSUPER:.*?(?=(\.|$))", "", s)          # supers are added in post
    s = re.sub(r"\bVO:.*?(?=(\.|$))", "", s)             # narration is not on screen
    s = re.sub(r"\(S\d+[AB]\)|\bdeck board [a-z0-9]+\b", "", s, flags=re.I)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip(" .,—-") + "."


# Words that mean the shot legitimately contains people. Used only to decide
# whether to add the "no people" negative — an environment description is
# scene-setting prose, and a model reads prose about residences and paths as
# an invitation to populate the frame. An empty establishing shot has to say
# it is empty.
PEOPLE = re.compile(
    r"\b(she|he|her|his|they|them|child|children|kid|kids|boy|girl|man|woman|"
    r"men|women|people|family|families|parent|parents|father|mother|dad|mom|"
    r"grandparent|couple|resident|residents|crowd|figure|figures|hand|hands|"
    r"schoolchildren|adult|adults|face|eyes|B\b)", re.I)


def mentions(text, spec):
    """Whole-word match, so 'Ann' does not fire on 'planning'."""
    t = (text or "").lower()
    return any(re.search(r"\b" + re.escape(m.lower().strip()) + r"\b", t) for m in spec.get("match", []))


def scene_cast(panels, scene_no, bible):
    """Every character mentioned anywhere in the scene (actions + notes of all its rows), in story order.
    User rule 2026-10-16: every character in the scene context is attached as a reference on every panel
    of that scene, not only the ones named in the panel's own action."""
    blob = " ".join(p.get("action", "") + " " + p.get("note", "") for p in panels if p.get("scene_no") == scene_no)
    return [c for c, spec in bible.get("characters", {}).items() if mentions(blob, spec)]


def sheet_refs(cast, bible):
    """Reference sheets for the scene cast: all sheets per character, turnaround only when the cast is large."""
    refs, roles = [], []
    for c in cast:
        sheets = bible["characters"][c].get("sheets", [])
        sheets = sheets if len(cast) <= 3 else sheets[:1]
        if not sheets:
            continue
        first = len(refs) + 1
        refs += sheets
        which = f"Image {first}" if len(refs) == first else f"Images {first}-{len(refs)}"
        roles.append(f"{which}: the official turnaround/model sheet for {bible['characters'][c].get('name', c.title())}. "
                     "Wherever this character appears it must be near-identical to the sheet: silhouette, proportions, "
                     "colours, markings, outfit and small details. Ignore the sheet's background and layout.")
    return refs, roles


def build(panel, bible, cast=None):
    parts = []
    refs, roles = sheet_refs(cast or [], bible)
    if roles:
        parts += roles + ["Draw only the characters this shot calls for; the others are references for the scene."]
    sp = shot_phrase(panel.get("shot"), panel.get("camera"))
    if sp:
        parts.append(sp + ".")
    parts.append(strip_meta(panel.get("action", "")))

    blob = (panel.get("action", "") + " " + panel.get("note", "")).lower()
    matched_char = False
    for spec in bible.get("characters", {}).values():
        if mentions(blob, spec):
            parts.append(spec["desc"])
            matched_char = True

    if any(c.lower() in blob for c in bible.get("environment_cues", [])):
        parts.append(bible["environment"])

    action = panel.get("action", "")
    if not matched_char and not PEOPLE.search(action):
        parts.append("No people or figures in the frame.")

    parts += [bible["style"], bible["light"],
              "Colour palette: " + bible["palette"] + ".",
              "16:9 widescreen horizontal composition.",
              bible["negatives"]]
    return " ".join(p for p in parts if p).replace("  ", " "), refs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shotlist")
    ap.add_argument("bible")
    ap.add_argument("art_dir")
    ap.add_argument("out")
    ap.add_argument("--scene", default="", help="only this scene, e.g. 01")
    ap.add_argument("--only", default="", help="comma-separated panel numbers")
    a = ap.parse_args()

    import shotlist_to_spec as S
    panels = S.parse(a.shotlist)
    if a.scene:
        panels = [p for p in panels if p["slug"].startswith(f"SC{int(a.scene):02d}")]
    if a.only:
        keep = {x.strip() for x in a.only.split(",")}
        panels = [p for p in panels if p["number"] in keep]

    bible = json.load(open(a.bible, encoding="utf-8"))
    prompts, black, have, refs_out = {}, [], [], {}
    everything = S.parse(a.shotlist)
    for p in panels:
        n = int(p["number"])
        if os.path.exists(os.path.join(a.art_dir, f"panel-{n:02d}.png")):
            have.append(p["number"])
            continue
        if re.match(r"^\s*BLACK\b", p.get("action", ""), re.I):
            black.append(p["number"])
            continue
        cast = scene_cast(everything, p.get("scene_no"), bible)
        prompts[p["number"]], refs_out[p["number"]] = build(p, bible, cast)

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(prompts, f, ensure_ascii=False, indent=1)
    # gen_frame.py attaches these automatically (sheets first, in the order the role lines number them)
    with open(re.sub(r"\.json$", "", a.out) + ".refs.json", "w", encoding="utf-8") as f:
        json.dump(refs_out, f, ensure_ascii=False, indent=1)
    print(f"wrote {a.out} — {len(prompts)} to generate, "
          f"{len(have)} already have art, {len(black)} black cards: {black}")


if __name__ == "__main__":
    main()
