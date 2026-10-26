#!/usr/bin/env python3
"""Prompt QC and image QC with TypeSafe Jev (text-only model).

  python3 scripts/jev_qc.py prompt PROMPT_FILE [--shot "shot description"]
  python3 scripts/jev_qc.py image IMAGE.png --shot "shot description" --notes "what is visible" [--sheet]
  python3 scripts/jev_qc.py image IMAGE.png --shot "shot description" --vision [--sheet]
  python3 scripts/jev_qc.py video CLIP.mp4 --shot "shot description"   (frames contact sheet + --vision)
  ... [--profile NAME]   add a project's house rules on top of the universal defaults

Exit 0 = PASS, 1 = FAIL, 2 = REVIEW (a person looks: borderline p_yes, low shot_match confidence,
or a vision "unclear").

Jev cannot see pixels: image QC judges the written notes plus
measure_figure.py output. --vision has headless Claude (`claude -p`) answer a
yes/no checklist from the pixels; its answers become the notes and also gate
on their own, plus a white-patch R/B warm-cast number (warn-only). Results are appended to output/qc/jev-qc-log.jsonl.
Key: $TYPESAFE_API_KEY or ~/.config/typesafe/api_key.
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "output/qc/jev-qc-log.jsonl"
# Three-way verdict (TypeSafe "Confidence" docs): clear -> act, middle band -> a person looks.
# p_bad = probability the rule is violated. p_bad < pass_below -> pass, >= FAIL_AT -> fail, else review.
FAIL_AT = 0.5
LOOSE, STRICT = 0.3, 0.15  # ponytail: starting guesses; retune from labelled rows in the QC log
CUT_LOOSE = 0.4  # ponytail: cut judgments read 0.2-0.46 on clean controls (2026-10-01); retune from labelled cuts
MATCH_BAR, MATCH_CONF = 1.8, 0.7  # 9.0/10 bar (user, 2026-09-28); below MATCH_CONF confidence -> review


def key():
    k = os.environ.get("TYPESAFE_API_KEY")
    return k or (Path.home() / ".config/typesafe/api_key").read_text().strip()


def jev(state, questions, assets=None, model="jev-latest"):
    """assets = {ref: {"type": "image", "format": "png", "data_base64": ...}} (see img_asset); write ref in state/instructions.
    Box questions need model="jev-preview" (Jev 1.14)."""
    body = {"state": state, "model": model, "questions": questions}
    headers = {"Authorization": f"Bearer {key()}", "Content-Type": "application/json"}
    if assets or any(q.get("type") == "box" for q in questions.values()):
        body["assets"] = assets or {}
        headers["TypeSafe-Danger-Zone-Images"] = "true"  # preview feature: format may change between releases
    req = urllib.request.Request("https://api.typesafe.ai/v1/systemone", data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["answers"]


def img_asset(path, max_side=1568):
    """PNG/JPEG -> Jev image asset; resized to fit Jev's 280-1568 px per side (it rejects, never resizes)."""
    import base64, io
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    if min(im.size) < 280:
        im = im.resize((max(280, im.width), max(280, im.height)))
    buf = io.BytesIO(); im.save(buf, "PNG")
    return {"type": "image", "format": "png", "data_base64": base64.b64encode(buf.getvalue()).decode()}, im.size


def noul(text):
    return {"type": "noul", "instructions": text}


# (question, which answer is good, pass_below) — STRICT where a miss is costly (the user rejects the frame)
# DEFAULT holds checks that hold for any project. A profile adds a project's own house rules and is
# only applied with --profile; the skill asks the user to confirm the project first.
DEFAULT_PROMPT = {
    "body_number": (noul("The `prompt` gives a numeric body proportion for a character (a head count such as '8 heads tall', or a ratio), or tells the model to shorten legs or torso, or to scale the head up."), "no", STRICT),
    "ref_roles": (noul("Either the `prompt` attaches no reference images, or every reference image is numbered (Image 1, Image 2...) and given a specific role."), "yes", LOOSE),
    "no_text": (noul("Either the `prompt` asks for specific text to appear in the image, or it forbids text, captions, watermarks or logos in the image."), "yes", LOOSE),
}
DEFAULT_IMAGE = {
    "text_in_image": (noul("The `image_notes` report text, captions, watermarks or logos visible in the image that the `shot` does not call for."), "no", LOOSE),
    "physics_context": (noul("The `image_notes` report movement that breaks real-world physics or space (camera passing through solid things, an interior turning into an exterior, objects vanishing or swapping, characters floating or leaping unnaturally), or staging that is logically wrong for the situation in the `shot` (e.g. an aircraft door opening straight onto the ground)."), "no", STRICT),
}
PROFILES = {
    # Add a project's house rules here; applied only with --profile <name>. Shape (every key optional):
    # "myproject": {
    #     "prompt": {"rule": (noul("..."), "yes"|"no", LOOSE|STRICT)},
    #     "image":  {...}, "sheet": {...},
    #     "vision": {"rule": "yes/no question about the pixels"},
    #     "sheets": [ROOT / "path/to/turnaround-front.png"],   # model sheets for the vision judge
    #     "sheet_vision": {"rule": "compare the scene to the sheet; yes if ... differs"},
    #     "white_patch": True,                                   # warn on warm colour cast
    # },
}
# cut: one edit point. `image_notes` = what is visible on the last frames of the outgoing shot and the
# first frames of the incoming one; `shot` = both shots' captions + the board's edit notes. "yes" = defect.
CUT_RULES = {
    "costume_prop": (noul("The `image_notes` show a character's outfit, hair, held prop or instrument changing across the cut when it should be the same (same scene, or the same signature item), e.g. a jacket becoming a shirt or a guitar changing colour."), "no", STRICT),
    "causality": (noul("Given the `shot` context, the incoming shot shows the result or aftermath of something that has not happened yet in the edit (an event's consequence before the event), or the order breaks the story's cause and effect."), "no", CUT_LOOSE),
    "space_time": (noul("Within the same scene the `image_notes` show the location, light direction, time of day or weather jumping across the cut without a story reason."), "no", CUT_LOOSE),
    "direction": (noul("The `image_notes` show screen direction or eyeline flipping across the cut (a character walking left-to-right then right-to-left, or looking at something that is on the wrong side)."), "no", LOOSE),
    "jump_cut": (noul("The `image_notes` show the same subject at nearly the same framing and angle on both sides of the cut, so it reads as a jump cut."), "no", CUT_LOOSE),
    "super_text": (noul("The `image_notes` show an on-screen caption or super covering a key element (logo, title, a face, the story prop) or held across a shot the `shot` notes say it must not be held across."), "no", STRICT),
    "beat_read": (noul("Given the `shot` context, the incoming shot does not clearly read as the next story beat after the outgoing one (a viewer would be confused about what happened between them)."), "no", CUT_LOOSE),
}
# pair: the FIRST and LAST frames of one image-to-video clip (start + end keyframes). Single-frame rules
# never compare the two, so a hand drawn 1.6x smaller or a lid with a different surface passed on 2026-10-02.
# `image_notes` = what differs between the frames (sizes measured, not guessed). "yes" = defect.
PAIR_RULES = {
    "char_scale": (noul("The `image_notes` show a character, or the visible hand/arm, drawn at a clearly different size, thickness or proportion in the first frame than in the last, with no camera move to explain it."), "no", STRICT),
    "char_design": (noul("The `image_notes` show a character's design (fur, cuff, hooves/fingers, colours, outfit) differing between the first and last frames."), "no", STRICT),
    "prop_size": (noul("The `image_notes` show the same prop (a case, lid, instrument, furniture) with a clearly different size, depth, length or shape between the first and last frames, beyond what its own movement explains."), "no", STRICT),
    "prop_surface": (noul("The `image_notes` show the same prop's surface pattern, texture, colour or wear differing between the first and last frames."), "no", LOOSE),
}
PAIR_VISION = {
    "char_scale": "This is two frames side by side: LEFT = first frame, RIGHT = last frame of one continuous shot, same camera. Is any character, hand or arm drawn noticeably bigger, smaller, thinner or thicker in one frame than the other?",
    "char_design": "LEFT = first frame, RIGHT = last frame, same shot. Does any character's design (fur, cuff, hooves or fingers, colours, clothing) differ between the two frames?",
    "prop_size": "LEFT = first frame, RIGHT = last frame, same shot. Is the same object (e.g. a case and its lid) a noticeably different size, depth, length or shape in one frame than the other, beyond what its own opening or closing explains?",
    "prop_surface": "LEFT = first frame, RIGHT = last frame, same shot. Does the same object's surface pattern, texture, colour or wear differ between the two frames?",
}


def side_by_side(first, last):
    from PIL import Image
    a, b = Image.open(first).convert("RGB"), Image.open(last).convert("RGB")
    h = 540; a = a.resize((round(a.width * h / a.height), h)); b = b.resize((round(b.width * h / b.height), h))
    s = Image.new("RGB", (a.width + b.width + 12, h), (255, 0, 0)); s.paste(a, (0, 0)); s.paste(b, (a.width + 12, 0))
    out = LOG.parent / f"pair-{Path(first).stem}--{Path(last).stem}.png"; out.parent.mkdir(parents=True, exist_ok=True); s.save(out)
    return str(out)


def with_sheets(png, sheets):
    """Sheet fronts in a row on top, the frame underneath, for an outfit-vs-sheet vision check."""
    from PIL import Image
    f = Image.open(png).convert("RGB"); f = f.resize((1600, round(f.height * 1600 / f.width)))
    t = 1600 // len(sheets) - 10  # tile size so any number of sheet views fits one row
    row = []
    for x in sheets:  # keep each sheet's aspect: a squashed sheet misstates the proportions being judged
        im = Image.open(x).convert("RGB"); im.thumbnail((t, 700)); row.append(im)
    th = max(im.height for im in row)
    s = Image.new("RGB", (1600, th + 12 + f.height), (255, 255, 255))
    for i, im in enumerate(row): s.paste(im, (i * (t + 10), 0))
    s.paste(f, (0, th + 12))
    out = LOG.parent / f"sheets-{Path(png).stem}.png"; out.parent.mkdir(parents=True, exist_ok=True); s.save(out)
    return str(out)


MATCH = {"type": "score",
         "instructions": "How well the picture described in `prompt` (or `image_notes`) visually expresses the idea of `shot` (its caption and voice-over line). Judge meaning, not shared words.",
         "criteria": ["The picture is unrelated to the shot's idea",
                      "The picture is loosely related but misses the shot's main idea",
                      "The picture clearly shows the shot's main idea"]}


# Vision judge: headless Claude looks at the pixels and answers a fixed checklist. Most
# questions are phrased so "yes" = defect, so a yes-to-everything judge fails loudly;
# "unclear" goes to review.
VISION_QS = {
    "text_visible": "Is any text, lettering, caption, watermark, logo or garbled pseudo-text visible anywhere that the shot does not call for?",
}
# Video: the vision judge reads a contact sheet of frames in time order (left-to-right, top-to-bottom).
VIDEO_QS = {
    "identity_drift": "This is a contact sheet of frames from one video clip, in time order (left-to-right, top-to-bottom). Does any character's (person or cartoon animal) face, fur or hair, outfit, markings or build change between frames, as if they turned into someone else?",
    "morph_glitch": "Across these frames, is there melting or morphing, warped hands or limbs, extra fingers, or objects popping in, vanishing or merging?",
    "scene_jump": "Across these frames, does the background, lighting or colour jump abruptly in a way a single continuous shot would not?",
    "physics": "Across these frames, does any movement break real-world physics or space: the camera passing through solid objects, an interior turning into an exterior, characters or objects floating, sliding without stepping, jumping unnaturally high, passing through each other, or the scale or layout of the place changing?",
    "context": "Is the setting or staging logically wrong for what the shot describes in the real world, e.g. an airplane door opening straight onto the ground with no stairs or jet bridge, a room layout that contradicts the shot, or an action that makes no sense for the situation?",
}
SHEET_N = 6  # ponytail: 6 frames catch drift/morph; flicker between sampled frames is invisible, add ffmpeg freezedetect/ssim if that bites


def contact_sheet(video, used=None):
    """Tile SHEET_N evenly spaced frames (from the first `used` seconds if given) into one PNG; return (png, specs)."""
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height,r_frame_rate:format=duration", "-of", "json", video],
                                   capture_output=True, text=True, check=True).stdout)
    st, dur = pr["streams"][0], float(pr["format"]["duration"])
    if used:  # judge only the part the edit actually uses
        dur = min(dur, used)
    png = LOG.parent / f"{Path(video).stem}-frames.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", f"{dur}", "-i", video, "-vf",
                    f"fps={SHEET_N / dur},scale=480:-2,tile={SHEET_N // 2}x2", "-frames:v", "1", str(png)], check=True)
    return str(png), f"{st['width']}x{st['height']}, {st['r_frame_rate']} fps, {dur:.1f}s"


SHOT_Q = "Does the picture clearly show the main idea of this shot: {shot}"


def vision(png, shot, extra_qs, intro=""):
    qs = dict(VISION_QS, **extra_qs, **({"shows_shot": SHOT_Q.format(shot=shot)} if shot else {}))
    prompt = (f"Read the image {Path(png).resolve()} and look at it carefully. {intro}Answer each question with "
              '"yes", "no" or "unclear", plus one short sentence naming what you see that decides it. '
              "Questions about people answer \"no\" when there are no people. Reply with ONLY a JSON object "
              '{"<key>": {"answer": ..., "evidence": ...}} for these keys:\n'
              + "\n".join(f"{k}: {q}" for k, q in qs.items()))
    out = subprocess.run(["claude", "-p", "--model", "sonnet", "--allowedTools", "Read", "--output-format", "json", prompt],
                         capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300, check=True).stdout
    res = json.loads(out)["result"]
    return json.loads(res[res.find("{"):res.rfind("}") + 1])


def white_patch_rb(png):
    """R/B of the brightest 5% non-green pixels; ~1.0 in white daylight, 2.4 on a known amber frame."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(png).convert("RGB").resize((256, 256)), float).reshape(-1, 3)
    a = a[a.argmax(1) != 1]  # sunlit foliage would read as warm
    t = a[a.sum(1) >= np.percentile(a.sum(1), 95)].mean(0)
    return round(float(t[0] / max(t[2], 1)), 2)


TEXTURE_INTRO = ("It is a 2x2 sheet of full-resolution crops (top-left, top-right, bottom-left, bottom-right) taken from the "
                 "busiest areas of one AI-generated image. Real photos have irregular, varied micro-texture; judge the texture only. ")
TEXTURE_QS = {
    "tex_repeat": "In any crop, is the same micro-pattern stamped repeatedly, or does a surface look like a mesh, grid or tiled wallpaper instead of naturally varied material?",
    "tex_fur": "In any crop, are fur, hair, grass or fabric fibres over-dense and uniform, every strand the same length, direction and brightness?",
    "tex_highlight": "In any crop, do identical specular glints or highlights repeat across a surface, giving a glittery or sequin look?",
    "tex_particle": "In any crop, is speckle, dust, sparkle or grain sprinkled evenly everywhere rather than where it would physically be?",
    "tex_plastic": "In any crop, does skin or material look waxy, plastic or airbrushed: a uniform sheen with no pores, wear or unevenness?",
}
CROP = 384


def detail_crops(png):
    """Tile the 4 busiest non-overlapping CROP px cells at native resolution into a 2x2 sheet; return (png, boxes)."""
    import numpy as np
    from PIL import Image
    im = Image.open(png).convert("RGB")
    g = np.asarray(im.convert("L"), float)
    c = min(CROP, g.shape[0] // 2, g.shape[1] // 2)  # small images: still 4 cells
    lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    cells = [(lap[y:y + c, x:x + c].var(), x, y)
             for y in range(0, g.shape[0] - c + 1, c) for x in range(0, g.shape[1] - c + 1, c)]
    boxes = [(x, y, x + c, y + c) for _, x, y in sorted(cells, reverse=True)[:4]]
    sheet = Image.new("RGB", (2 * c, 2 * c), "white")
    for i, b in enumerate(boxes):
        sheet.paste(im.crop(b), ((i % 2) * c, (i // 2) * c))
    out = LOG.parent / f"{Path(png).stem}-texture.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return str(out), boxes


RB_WARN = 1.3  # ponytail: p90 of 1.5k outputs; dark low-key frames false-alarm (panel-45 = 1.46), so warn-only


def run(kind, state, rules, shot, extra=None):
    qs = {k: r[0] for k, r in rules.items()}
    if shot:
        qs["shot_match"] = MATCH
    ans = jev(state, qs)
    report = {}
    for k, (_, good, pass_below) in rules.items():
        p = ans[k]["noul"]
        bad = 1 - p if good == "yes" else p
        report[k] = {"p_yes": p, "verdict": "pass" if bad < pass_below else "fail" if bad >= FAIL_AT else "review"}
    if shot:
        a = ans["shot_match"]
        report["shot_match"] = {"score": a["score"], "confidence": a["confidence"],
                                "verdict": "fail" if a["score"] < MATCH_BAR else "review" if a["confidence"] < MATCH_CONF else "pass"}
    report.update(extra or {})
    verdicts = {v["verdict"] for v in report.values()}
    overall = "fail" if "fail" in verdicts else "review" if "review" in verdicts else "pass"
    ok = overall == "pass"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind, "state": state, "report": report, "pass": ok, "verdict": overall}, ensure_ascii=False) + "\n")
    for k, v in report.items():
        print(f"{v['verdict'].upper():6}  {k:15} {json.dumps({x: y for x, y in v.items() if x != 'verdict'})}")
    print("OVERALL:", overall.upper())
    return overall


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["prompt", "image", "video", "cut", "pair"])
    ap.add_argument("target")
    ap.add_argument("--shot", default="")
    ap.add_argument("--notes", default="")
    ap.add_argument("--sheet", action="store_true", help="character sheet: also measure and check proportions")
    ap.add_argument("--vision", action="store_true", help="headless Claude looks at the image and writes the notes")
    ap.add_argument("--used", type=float, help="video: only judge the first N seconds (the part the cut uses)")
    ap.add_argument("--profile", choices=sorted(PROFILES), help="add a project's house rules (confirm the project with the user first)")
    a = ap.parse_args()
    prof = PROFILES.get(a.profile, {})
    if a.kind == "prompt":
        state = {"prompt": Path(a.target).read_text(), "shot": a.shot}
        return run("prompt", state, {**DEFAULT_PROMPT, **prof.get("prompt", {})}, a.shot)
    if a.kind == "cut":  # judged from written notes on both sides of an edit point; no pixels, no shot_match
        state = {"cut": a.target, "shot": a.shot, "image_notes": a.notes}
        return run("cut", state, CUT_RULES, "")
    if a.kind == "pair":  # target "FIRST.png,LAST.png": vision compares the two side by side; my notes ride along
        first, last = a.target.split(",")
        sbs = side_by_side(first, last)
        v = vision(sbs, "", PAIR_VISION)
        v.pop("text_visible", None)
        state = {"pair": a.target, "shot": a.shot,
                 "image_notes": " ".join(filter(None, [a.notes] + [f"{k}: {x['answer']} - {x['evidence']}" for k, x in v.items()]))}
        extra = {f"vision_{k}": {"answer": x["answer"], "evidence": x["evidence"],
                                 "verdict": "review" if x["answer"] not in ("yes", "no") else "pass" if x["answer"] == "no" else "fail"} for k, x in v.items()}
        return run("pair", state, PAIR_RULES, "", extra)
    vqs = prof.get("vision", {})
    if a.kind == "video":
        a.target, specs = contact_sheet(a.target, a.used)
        a.vision, a.sheet, vqs = True, False, {**VIDEO_QS, **vqs}
        a.notes = " ".join(filter(None, [a.notes, f"Video clip {specs}, judged from {SHEET_N} sampled frames."]))
    state = {"image": a.target, "shot": a.shot, "image_notes": a.notes}
    rules = {**DEFAULT_IMAGE, **prof.get("image", {})}
    if a.sheet and prof.get("sheet"):  # measure_figure.py only reads plain full-body sheets, not scenes
        state["measurements"] = subprocess.run([sys.executable, str(ROOT / "scripts/measure_figure.py"), a.target],
                                               capture_output=True, text=True).stdout.strip()
        rules.update(prof["sheet"])
    extra = None
    if a.vision:  # a vision model writes the notes Jev judges, and its own verdicts gate too
        v = vision(a.target, a.shot, vqs)
        if prof.get("sheets") and not a.sheet:  # outfit vs the official model sheets (scene frames and clip contact sheets)
            sv = vision(with_sheets(a.target, prof["sheets"]), "", prof["sheet_vision"])
            sv.pop("text_visible", None)
            v.update(sv)
        if a.kind == "image":  # whole-frame vision can't see micro-texture; judge 1:1 crops (video sheets are too small)
            tpng, boxes = detail_crops(a.target)
            tv = vision(tpng, "", TEXTURE_QS, TEXTURE_INTRO)
            tv.pop("text_visible", None)
            for x in tv.values():
                x["evidence"] = f"{x['evidence']} [crops {boxes} in {tpng}]"
            v.update(tv)
        state["image_notes"] = " ".join(filter(None, [a.notes] + [f"{k}: {x['answer']} - {x['evidence']}" for k, x in v.items()]))
        extra = {f"vision_{k}": {"answer": x["answer"], "evidence": x["evidence"],
                                 "verdict": "review" if x["answer"] not in ("yes", "no") else
                                 "pass" if x["answer"] == ("yes" if k == "shows_shot" else "no") else
                                 "review" if k.startswith(("outfit_", "tex_", "prop_")) else "fail"} for k, x in v.items()}
        # ponytail: outfit-vs-sheet answers are REVIEW, not FAIL. The judge misreads small figures in a full frame
        # (it called A4's correct short sleeves "near the wrist" on 2026-10-02); crop the named character and look.
        # ponytail: tex_ answers are REVIEW too until the log has labelled hits; promote to FAIL once the judge proves reliable.
        if prof.get("white_patch"):
            rb = white_patch_rb(a.target)
            extra["white_patch_rb"] = {"r_over_b": rb, "verdict": "warn" if rb > RB_WARN else "pass"}
    return run(a.kind, state, rules, a.shot, extra)


if __name__ == "__main__":
    sys.exit({"pass": 0, "fail": 1, "review": 2}[main()])
