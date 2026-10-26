#!/usr/bin/env python3
"""Ask Jev ONE question (choice / noul / box) and save state + question + answer together.

usage: jev_ask.py STATE.json QUESTION.json OUT.json [--image NAME=PATH ...] [--model M]
QUESTION.json: {"type":"choice","instructions":"...","criteria":{"option":"what it means", ..., "unknown":"Insufficient evidence."}}
               {"type":"noul","instructions":"The eye in `panel` matches `sheet`: ..."}
               {"type":"box","instructions":"the main character in `panel`"}
--image panel=out.png puts the image into state as `panel` (refer to it in backticks). With any image or a
box question, the call sends `TypeSafe-Danger-Zone-Images: true` (via scripts/jev_qc.py) and defaults to
model jev-1.14.0; text-only calls stay on jev-latest. Images are fitted to Jev's 280-1568 px per side.
Box edges come back as 0-1 fractions; this script also prints them in pixels of the ORIGINAL image.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from jev_qc import img_asset, jev  # noqa: E402

ap = argparse.ArgumentParser(usage=__doc__)
ap.add_argument("state")
ap.add_argument("question")
ap.add_argument("out")
ap.add_argument("--image", action="append", default=[], metavar="NAME=PATH")
ap.add_argument("--model")
a = ap.parse_args()

state = json.load(open(a.state))
question = json.load(open(a.question))
assets, paths = {}, {}
for spec in a.image:
    name, _, path = spec.partition("=")
    ref = f"{name}-img-ref"  # an exact-match string in state becomes the image
    assets[ref], _ = img_asset(path)
    state[name] = ref
    paths[name] = path
model = a.model or ("jev-1.14.0" if assets or question.get("type") == "box" else "jev-latest")
answer = jev(state, {"q": question}, assets or None, model)["q"]

if answer.get("type") == "box":
    from PIL import Image
    target = next((n for n in paths if f"`{n}`" in question["instructions"]), next(iter(paths), None))
    if target:
        W, H = Image.open(paths[target]).size
        b = answer["box"]
        answer["box_px"] = [round(b["left"] * W), round(b["top"] * H), round(b["right"] * W), round(b["bottom"] * H)]

state_saved = {k: (f"<image {paths[k]}>" if k in paths else v) for k, v in state.items()}
Path(a.out).write_text(json.dumps({"model": model, "state": state_saved, "question": question, "answer": answer}, indent=2))
kind = answer.get("type")
if kind == "noul":
    print("noul", answer["noul"])
elif kind == "box":
    print("box", answer["box"], answer.get("box_px"), "confidence", answer.get("confidence"))
else:
    print(answer.get("choice"), answer.get("confidence"), json.dumps(answer.get("probabilities", {})))
