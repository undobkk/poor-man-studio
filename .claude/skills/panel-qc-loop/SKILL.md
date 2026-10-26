---
name: panel-qc-loop
description: Run the measured QC loop on a storyboard panel whose characters are off-model. The loop first has Jev look at the panel and the sheets as images (image models, Box), then compares them with side-by-side crop strips and landmark ratios, has Jev choose the route (targeted edit vs fresh refs-only generation), gates the prompt with Jev, verifies the refs reached ChatGPT, re-checks the result, stops after 3 attempts and swaps the panel into the board only on approval. Use this whenever the user asks to fix, redo, QC, check or "run the flow" on a board panel. Also use it when a panel's character looks wrong or doesn't match the turnaround: wrong eye size, mouth, flower, garden or scale. It also covers "check the length of the eye and mouth", "is panel N on model", and redoing a panel on another ChatGPT profile, even when no flow or QC is named.
---

# Panel QC loop

This skill fixes one storyboard panel at a time so its characters match their sheets. It
sits on top of three skills. Don't duplicate what they cover:
- **character-consistency**: reference authority, anatomy rules, one-question reviews. Load
  it first; the project CLAUDE.md requires that for any image request.
- **gpt-image-web-ui**: browser, profile, upload, send, poll and download mechanics.
- **jev-qc**: `scripts/jev_qc.py prompt <file> --shot "..."` is the prompt gate.
- **typesafe-ai** (plugin): read it before changing how Jev is called. Jev now reads images. Any request
  with an image or a Box question needs the header `TypeSafe-Danger-Zone-Images: true` and a Jev 1.14
  model; `jev_ask.py --image` handles both. This is a preview feature, so the format may change.

The loop exists because two things happen silently when you just "regenerate it". Text
descriptions don't carry a design without the sheet images. And an edit of a bad frame keeps
the frame's bad anatomy. Every step below guards against one of those.

```
read shot + refs ─► Jev image gate (panel + sheets as images, one yes/no per feature)
      ▲                         │ pass / unsure           (clear fail ≤ 0.25 ─► straight to the route)
      │              output QC of current panel (crop strips + landmark ratios)
      │                         │ diff list
      │                 Jev: route? (one question)
      │        ┌────────────────┼──────────────────┐
      │   local fix        anatomy/identity      scale between characters
      │   edit original    fresh gen, char       fresh gen + scale sheet
      │   frame            refs ONLY             (height-only role)
      │        └────────────────┼──────────────────┘
      │          prompt ─► Jev prompt QC (fail → rewrite the prompt, not the refs)
      │                         │ pass
      │          attach refs one by one ─► verify in the SENT message ─► generate
      │                         │
      └── fail (attempt < 3) ── output QC again ── pass / attempt 3 / Jev unsure ─► human
                                                       approve ─► swap only that panel's img src
```

Helper scripts live in this skill: `SK=.claude/skills/panel-qc-loop/scripts` (relative to the project root).

## 1. Read the shot and the references

- Re-read the board HTML and the shot list from disk. Note the panel's shot size, angle,
  action, continuity note (eyeline, screen direction) and which characters are visible.
  Offscreen eyeline targets don't need to be in frame.
- For each visible character, find the turnaround, hero image, any detail close-up and the
  scale sheet/notes (e.g. `asset/<project>/characters/{turnaround,hero,detail,scale}`).
  Read the style bible if there is one; its style and light text goes into the prompt verbatim.
- **Look for reference conflicts before generating.** In panel 30, the turnaround put Chok
  Dee's tree mid-back while the hero image and scale sheet put moss on his head. Two
  generations followed the hero both times. Likewise, SCALE.md ("Mia ≈ his foot") and the
  style bible ("Mia's head below his knee") set different targets. A conflict like that
  can't be fixed by prompting. Name it and ask the user one question about which wins.
  Then generate.

## 2. Output QC of the current panel: evidence, not impressions

Work in `output/<project>/scene-<NN>-consistency/` and keep everything there.

0. **Jev image gate: a quick first look.** Send the panel and the character's sheets to Jev as images.
   Ask one yes/no question per feature at risk, one request at a time, each describing the sheet's look
   in visible terms:
   `python3 $SK/jev_ask.py state.json q-eye.json eye.json --image panel=panel.png --image sheet=turnaround.png --image hero=hero.png`
   with `{"type":"noul","instructions":"The whale eye in `panel` matches `sheet` and `hero`: a small eye ..., set far back from the snout, almost no white showing."}`.
   - Score ≤ 0.25 = a clear fail. Note it in the diff list and you may go straight to step 3. On panel 34
     the gate scored the bad original 0.09–0.16 and the bad v1 0.21, against 0.59–0.64 for the good render.
   - Anything above that is not a pass. Jev missed v2's mouth running past the eye (0.40 vs 0.57 good),
     and its overall "on model?" Choice called both bad edits on-model at confidence < 0.5. Small landmark
     faults still need steps 1–2.
   - **Box** (`{"type":"box","instructions":"the main character in `panel`"}`) finds a character or region and prints
     pixel coordinates. Pad it about 10% before cropping. Use it to place crop strips, never as a landmark:
     its eye box on panel 34 was loose and its mouth-corner box was wrong (confidence 0.11). Box always
     returns a box, so ignore any with confidence < 0.5.
1. **Crop strips.** Put each character's crop next to its sheet:
   `python3 $SK/strip.py out.png panel.png:x0,y0,x1,y1 sheet.png[:crop] ...`
   (alpha is flattened onto grey). Read the strip yourself and write a diff list. Each entry
   names the element, what the panel shows and what the sheet shows. Separate design errors
   from pose, expression, lighting and occlusion, which are allowed.
2. **Landmark ratios** for any size or proportion question ("eye too big", "check the
   length of the eye and mouth", "Mia too big"). Put a 50 px grid on the image with
   `python3 $SK/grid.py img.png out.png [--zoom x0,y0,x1,y1]`. Read the landmark pixels
   off the grid, then express distances in units of a local feature width:
   `python3 $SK/landmarks.py spec.json out.png`. Measure the sheets and the panel the
   same way. Panel 34 example, in eye-widths (snout→eye / snout→mouth corner):
   hero 7.3/6.7, turnaround 9.1/8.6, bad panel 3.7/—, fixed 9.5/9.3. Ratios survive
   different crops and resolutions, which raw pixels don't.
   - Landmarks placed by eye are estimates, so say so. Perspective shifts them a little.
     Treat a ±15% spread across the sheets as the target band.
   - Numbers are QC data only. Never put them in a prompt, because the generator builds to
     the number and gets the body wrong.
3. **Jev route: one Choice question.** Send the diff list, the gate scores and the measurements
   as `state`, with options that name concrete next steps:
   `python3 $SK/jev_ask.py state.json question.json out.json`. Include `unknown`. Keep this one
   text-only: the route depends on your measured findings, and adding the images makes Jev
   re-judge the pixels, which it does less reliably than the grid.

## 3. Pick the route

| Failure | Route | Why |
|---|---|---|
| Local: one prop, a colour, a texture swap, one detail | **Edit the original frame**: Image 1 = frame, then the sheets; "change only X" plus the full preserve list | Keeps the approved camera and staging |
| Anatomy or identity: eye size, mouth line, head shape, hair or flower construction, garden placement | **Fresh generation from character refs ONLY.** No scene or panel image; describe the shot in words | An edit inherits the bad anatomy. Panel 34 was edited twice: the eye stayed too big, then the mouth ran past the eye. The refs-only render got both right first time |
| Relative scale between characters | Fresh generation; add the scale sheet as its own Image N with the role "ONLY for how tall X is next to Y; don't copy its framing, other characters or text"; state the size as a landmark between the characters ("top of her flower level with the top of his foot") | Percentages and "N× taller" fail. Expect partial success. If still off after one try, offer a Pillow composite, labelled "composited, not rendered" |
| Continuing shot | Add the previous accepted shot as the continuity ref (camera and place only) | Per character-consistency |

## 4. Prompt, then the Jev prompt gate

- Use the GPT Image 2.5 block brief (Intended use → Scene → Subject → Action → Composition →
  Light → Style → Mood → Constraints). Number every image and give it a role. Use the board's
  aspect ratio and time of day.
- Put the corrected features in Constraints as *visible* descriptions taken from the sheet
  ("small whale eye … almost no white visible"; "lip line ends just below and slightly in
  front of the eye").
- Gate: `python3 scripts/jev_qc.py prompt <prompt.txt> --shot "<shot text>"` from the
  project root. Needs `shot_match ≥ 1.8/2` and `ref_roles` PASS.
  - A FAIL means rewrite the prompt with Jev's notes. Don't go back and re-describe the
    references; that makes the character text drift.
  - `body_number` REVIEW around 0.2 on a size landmark between two characters is a known
    soft flag; it stayed even with every number removed. Proceed when the prompt truly has no
    number, "shorten" or "scale the head", and log it.
  - Follow-ups in the same chat must restate the image roles and shot context. Panel 34's
    first follow-up failed on exactly that.

## 5. Generate (mechanics in gpt-image-web-ui)

- **Check the profile and account first.** ChatGPT image quota is per account. The reply
  "You're out of image creations … try again tomorrow" ends the attempt: it is not a
  failed image. Ask before switching profiles (`$CHATGPT_PROFILE` → `$CHATGPT_FALLBACK_PROFILE`),
  or report the reset time.
- Attach refs one per chooser, in Image order. Check the composer chips by filename. After
  Send, **count the attachments in the sent message and match their pixel widths** to the
  files. That is the only proof the refs reached the model.
- Clear the composer before typing and after any send you abandon. Unsent drafts sync to
  every tab on that profile.
- Log every `/c/<id>` to `chat-urls.txt`.
- Only drive your own background tab. If it moves to a chat you didn't open, someone took
  it. Leave it alone and open a fresh background tab for the harvest.

## 6. Output QC again, then the cap

Repeat step 2 on the new image: the same gate questions, strips and landmark spec, against the
same sheets. A gate score that is still ≤ 0.25 fails the attempt without measuring. Then ask Jev one question: ready for human review, or which single edit next?
Stop and hand off to the user when any of these is true:
- 3 generations have run for this panel;
- Jev's top choice has confidence < 0.5, or two options are close;
- the remaining failure traces back to a reference conflict (step 1);
- the quota has run out.

## 7. Hand-off and board swap

- The first line of the reply is the bare absolute PNG path. Follow it with the
  measurement table (sheets vs each version), what is fixed, what is still off, Jev's
  answer, and one question to decide.
- Put the full notes in `review-summary.md`: method, refs, Jev answers, attempts, chat URLs.
- **Swap only on approval, and make it survive rebuilds.** First check how the board is
  built. If a generator script writes the HTML (e.g. a `run_board.py` that rebuilds it from
  `storyboard-raw-NN.png` → `annotate_panel.py` → `board-art/panel-NN.png`), editing the
  `<img src>` gets wiped on the next rebuild. That happened to panel 34 within the hour.
  Instead:
  - copy the current raw and board-art files into `superseded/…-before-<tag>-<ts>.png`;
  - put the new image in as `storyboard-raw-NN.png`;
  - re-run the board's own annotate command for that panel, with the shot-list row values.
  For a hand-written board, replace only that panel's `<img src>`, asserting the old string
  occurred exactly once. Either way, keep the original on disk and `ls`/view the result
  before reporting.
- Mark your ChatGPT tab `[review]` and leave it open.
- When a run teaches something new (a new route, a new trap), save it to memory. Don't
  only mention it in the reply.
