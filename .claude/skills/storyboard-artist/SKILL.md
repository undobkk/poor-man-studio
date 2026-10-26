---
name: storyboard-artist
description: Turn a script (or a set of scenes you've already worked out) into a proper film/animation storyboard — a numbered shot list with shot size, angle, camera-movement arrows and duration, plus rendered panel images carrying those annotations. Use this whenever the user wants a "storyboard", "shot list", "boarding pass", wants panels numbered and annotated with camera moves, mentions the 180-degree line / continuity / screen direction, or has a script/scene outline they want developed into boards before it becomes a video — even if they only ask for the text shot list and no images yet, or already have scene images and just want them boarded properly. If the goal is straight to an animated draft cut, this skill's output feeds directly into script2vdo's animation stage — mention that handoff, don't duplicate it.
---

# storyboard-artist

> **Character consistency = character image references, always** (user rule, 2026-10-16).
> Whenever the user asks for character consistency (or a named character must stay on-model),
> attach that character's sheet images as references: the **turnaround first**, then the hero/model
> image (and a detail close-up for any element that keeps drifting). Give every image a numbered role
> in the prompt. Words never replace the sheet; they only name the details to check.
> - Attach a sheet for **every** character mentioned in the shot or scene, not just the lead.
> - **Verify the references arrived:** wait for every thumbnail to finish uploading before Send, then
>   count the images in the sent message. ChatGPT silently drops files still uploading when Send is
>   clicked; on 2026-10-16 the character sheets never reached the model and the user had to ask four
>   times. Passing a path is not proof the model saw it.
> - Then check the result against the turnaround (Jev `--profile` sheet check, or a full-size crop
>   beside the sheet) before calling it consistent.

Script (or existing scenes) → disciplined shot list → annotated panel images.
This is the craft layer that a professional boarding pass adds on top of
"generate some pretty frames": shot economy, composition, camera notation,
continuity. It stops before animation — for turning boards into moving clips,
hand off to `script2vdo` stage 3 (see Handoff below), don't reimplement it.

## The flow

```
  script / deck ─┬─► [1] shot list ──────────────► shotlist-<name>.md
                 │      economy · notation · continuity pass
                 │
                 └─► [0] inventory existing art ──► ASK: reuse or generate?
                        shoot_deck_pages.py

  [2] style bible ──► panel_prompts.py ──► gen_frame.py ──► board-art/panel-NN.png
        from the                per scene        failover      (todo cards fill
        approved art                            across accounts  the gaps)

  [3] annotate_panel.py --no-bar   (arrows on frame, nothing else)

  [4] shotlist_to_spec.py ──► boarding_sheet.py ──► <name>-board.pdf
        the shot list is the source of truth, not retyped
```

Each stage is a valid stopping point, and every stage after [1] is
**re-runnable**: the prompt builder skips panels that already have art, and
the spec builder replaces a TO BE DRAWN card the moment real art appears. That
is what makes a half-finished board printable rather than a thing you can only
see once it is complete.

**The order that matters most:** inventory before generating, bible before
prompts, one scene before eighty, and look at the frames before building the
PDF. Every one of those exists because skipping it cost a batch.

### Scripts

| Script | Does |
|---|---|
| `shoot_deck_pages.py` | screenshots every page of a Canva deck |
| `panel_prompts.py` | shot list + style bible → per-panel prompts |
| `gen_frame.py` | one frame via the ChatGPT web UI, multi-account failover |
| `annotate_panel.py` | camera-movement arrow on the frame |
| `shotlist_to_spec.py` | shot list → sheet spec, auto TO BE DRAWN cards |
| `boarding_sheet.py` | spec → boarding sheet PDF (2-up or 8-up) |
| `cdp.py` | dependency-free CDP client, pins targets by id |

## Stage 1 — Shot list

Two entry points, both land here:

- **Raw script/scene outline**: read it and break it into shots yourself.
- **Already-broken-down scenes** (e.g. from a prior script2vdo pass, or the
  user's own outline): skip straight to filling in the notation columns below
  — the beats are already decided, your job is boarding discipline, not
  rewriting their scene breakdown.

Apply the **rule of economy** while breaking shots: a new panel only when the
camera angle changes or something significant happens, not one per line of
dialogue. Vary shot size across a sequence — a run of same-size shots reads
flat. Full notation glossary (shot-size abbreviations, angles, movement→arrow
mapping, 180°-line and continuity checks) is in
`references/shot-notation.md` — read it before filling the table below.

Write the shot list as a markdown table, one row per panel:

| # | Shot | Angle | Movement | Duration | Action / Dialogue | Continuity note |
|---|------|-------|----------|----------|--------------------|------------------|
| 1 | WS | eye-level | static | 3s | Establish the kitchen, Dad enters frame right | — |
| 2 | MCU | eye-level | pan-right | 2.5s | Dad turns to camera, "So here's the thing—" | left of 180° line vs. panel 4 |

`Movement` must be one of `annotate_panel.py`'s values (static, pan-left/
right, tilt-up/down, track-left/right, dolly-in/out, zoom-in/out) — pick the
closest real-world equivalent rather than inventing new terms, since it drives
the arrow drawn in stage 3.

Before moving on, do the **continuity pass**: for any scene with 2+ people or
a directional action (someone walking, a vehicle), check the 180° line and
screen direction per the reference doc and note violations in the Continuity
column, or fix the shot order.

Save as `output/shotlist-<name>.md`. If the user only wanted the shot list,
stop here — it's a complete, useful deliverable on its own.

## Stage 2 — Panel art

Only if the user wants rendered panels (not just the text list).

### First: check whether the source already has art — and ask

Scripts that arrive as a deck (Canva, Keynote, PDF, Figma) usually already
carry approved board images, and those images are the house style far more
reliably than anything you can describe from scratch. **Before generating
anything, inventory the art in the source and ask the user which way to go.**
Generating first and asking later wastes a batch and, worse, quietly
substitutes your interpretation of the style for one the client already
signed off.

Inventory by **looking at rendered pages**, not by scraping text — an
image-only page scrapes as empty and gets reported as a blank when it is
actually holding artwork. `scripts/shoot_deck_pages.py` walks a Canva deck and
screenshots every page; view the renders before saying anything about coverage.
Map boards to scenes by the scene heading on the page, never by the asset
filename (see `references/extract-canva-art.md` for why the tags lie).

Inventory first so the question is concrete: list what art exists, which shot
list panels it covers, and which panels have no art. Then ask:

> The deck already has N board images covering panels X, Y, Z. Use the
> existing art, or generate new frames?

**If they choose existing art**: use it, and mark the uncovered panels
`ART NEEDED` in the deliverable rather than silently filling the gap.

**If they choose to generate**: do not guess the look — ask for the visual
brief before writing a single prompt, because a style mismatch is the single
most common reason a batch gets thrown away:

1. **Art style** — the render family (stylized 3D feature animation,
   photoreal cinematic, 2D graphic novel, gouache concept art…). Ask for a
   named touchstone if they have one; "like *Frozen*" carries more than three
   adjectives.
2. **Positive** — what must be in every frame: grade, lighting temperature,
   lens feel, palette, wardrobe/character rules, aspect ratio.
3. **Negative** — what must never appear: text, logos, watermarks, specific
   eras or costume registers, colour casts.

Record the answers once and reuse them verbatim across the batch — drifting
prompts are what makes a set of frames fail to read as one film.

For pulling art out of a Canva deck specifically, see
`references/extract-canva-art.md`.

### The style bible — write it once, reuse it verbatim

A batch drifts when each prompt is composed on its own: the light shifts, the
character's clothes change, the environment becomes a different place. Fix the
answers once in a bible JSON and let `scripts/panel_prompts.py` assemble every
prompt from it:

```json
{
  "style": "render family, in one sentence",
  "light": "grade and colour temperature",
  "palette": "the film's colours",
  "characters": {
    "b": {"match": ["mr b", " b "], "desc": "exact wardrobe, hair, props"}
  },
  "environment": "the place, described the same way every time",
  "environment_cues": ["forest", "boardwalk", "canopy"],
  "negatives": "no text, captions, logos, watermarks"
}
```

**Never name a studio or franchise in the style field.** "Pixar-style",
"Ghibli-like", "Disney render" trip the image model's third-party-similarity
guardrail — and unreliably, so a batch generates happily for twenty frames and
then starts refusing, which reads as a quota problem rather than a prompt
problem. Describe the render qualities instead: soft rounded forms, subsurface
skin, large expressive eyes with catchlights, rim light, woven cloth texture,
shallow depth of field. Those carry the look, and they never refuse.

When a deck already has approved art, **derive the bible from that art**, not
from the script — open the boards and write down what the characters actually
wear and what the place actually looks like. That is what "match the existing
style" means in practice, and it is the difference between frames that
intercut with the approved boards and frames that merely look similar.

```bash
python3 scripts/panel_prompts.py \
  output/shotlist-<name>.md output/style-bible.json output/board-art \
  output/prompts-scene01.json --scene 01
```

It skips panels that already have art (safe to re-run as frames land), routes
BLACK panels to a solid card instead of spending a generation, and turns each
row's shot size, angle and camera move into plain framing language.

Two traps it exists to avoid, both learned the hard way:

- **An environment description reads as content to depict.** Prose about
  residences and paths makes a model populate an empty establishing shot with
  people. Any panel whose action names no one gets an explicit "no people in
  the frame", and the WS/EWS phrasing stays people-neutral so it does not
  fight that negative.
- **Board shorthand gets drawn literally.** `MATCH CUT`, `SUPER:`, `VO:` and
  board tags are stripped before the action reaches the prompt — supers and
  narration are added in post, not rendered into the frame.

### Multiple accounts — fail over, don't stop

Web-UI image generation is rate-limited per account, and a long board will hit
the cap. `gen_frame.py --tab` takes a comma-separated list of CDP target ids
and moves to the next one when an account is blocked, so the batch rolls on
instead of ending at the cap.

Pass **target ids, not URL substrings**, once more than one profile has a
ChatGPT tab open — a URL match picks whichever target comes back first, which
is how a job silently drives the wrong account.

```bash
python3 gen_frame.py prompts.json 12 out.png --tab <id-acct-A>,<id-acct-B>
```

**Quota blocks and unresponsive tabs fail over; content refusals do not.**
A capped account and a hung renderer are both "this target cannot serve the
request", and another account can. A refusal follows the *prompt*, so retrying
it elsewhere just burns a second account for the same refusal — that one stops
the run so the prompt can be fixed.

A hung tab is worth calling out because it does not announce itself: CDP simply
stops answering, which is indistinguishable from a slow render until the whole
timeout expires. Four consecutive dead polls is the signal. A `Page.navigate`
back to `chatgpt.com/` revives the tab without restarting Chrome.

To add an account, open its Chrome profile against the same `--user-data-dir`
so it joins the existing CDP endpoint, then read its target id from
`/json/list`. Opening a second profile in one Chrome is safe; running the same
Google account in two separate Chromes at once is what rotates OAuth tokens.

### Matching an established character: attach the approved art

Words reliably lose one job to a reference image — an established character's
face. A prompt can describe hair and wardrobe well enough, but "her eyes" has
no verbal handle precise enough to reproduce, and image models default to large
round eyes regardless of what the design does. If a character already has
approved art, attach it:

```bash
python3 scripts/gen_frame.py prompts.json 15 out.png \
  --ref /abs/path/to/approved-character-board.png --tab <ids>
```

**`--ref` takes approved art only.** Two kinds qualify:

1. **Source art** — a client's character sheet, a signed-off board, a
   photograph for likeness.
2. **The previous accepted shot, for every continuing-context shot — required,
   not optional** (user rule, 2026-10-16). A shot continues context when it
   stays in the same place and moment as the shot before it: same location,
   same characters, same props, the action moving on. Every such shot **must**
   attach the previous accepted panel as a reference. Words alone give you a
   similar room, not the same one: the desk, the window and the props get
   rebuilt each frame, and the jump shows on the cut. See "Continuing-context
   shots" below for how.

**Never a frame that was rejected, and never a frame chained as a general style
anchor.** Anchoring your own output as a style source drags the old direction
into every "fresh" frame, and a rejected frame keeps re-seeding the exact thing
you were asked to move away from. The distinction is *accepted and adjacent*
versus *superseded or merely previous*.

**Every character mentioned in the scene context is attached as a reference
on every panel of that scene** (user rules, 2026-10-16). Not just the lead,
and not just the characters the panel's own action names: if a character is
mentioned anywhere in the scene (any row's action or continuity note), their
sheet goes in on every panel of that scene. Characters in frame get their
description too; the rest of the scene cast are labelled "draw only if the shot
calls for them, and then near-identical to the sheet". A character without a
sheet gets redrawn from the model's default for that animal, and the drift is
obvious on the cut: a fawn came back spotted, a dark chocolate squirrel came
back ginger.

- **The turnaround is the source of truth, attached first**; the hero image is
  second. Hero images can mislead (one hero read as a mouse-deer while the
  turnaround was a fawn). Put the sheet paths in the bible:
  `"characters": {"mia": {"match": ["mia"], "name": "Mia", "desc": "...",
  "sheets": ["asset/<project>/characters/turnaround/kip-turnaround.png",
  "asset/<project>/characters/hero/kip-hero.png"]}}`.
- **Do it in code.** `panel_prompts.py` builds each scene's cast with
  whole-word name matching (so "Ann" never fires on "planning"), writes the role
  lines into the prompt, and writes `<prompts>.refs.json`. `gen_frame.py`
  attaches those sheets automatically, in the order the role lines number
  them. Pass the previous accepted shot with `--prev`; it goes last, with its
  own role line.
- **More than three characters in the scene: turnarounds only.** Two sheets
  per character pushes uploads past what the composer reliably accepts.
- If the shot list is too thin to name the cast ("everyone looks up"), name the
  characters in the action column. The cast comes from the words.

**The previous image carries the art style, and the place when it is the same
scene. It never carries the characters** (user rule, 2026-10-16: "art style of
the scene must continue using the image before it as reference"). Every panel
attaches the image before it (`--prev`, last image) and tells the model to
continue its render quality, shading, palette, lighting and grade, so the shots
cut together. If it is the same scene, the model also keeps the location, set
dressing and props. If it is a new place, the location is not copied.
Characters always come from their turnaround sheets, never from the previous
image: a wrong design in one frame would otherwise spread down the film. So fix
an off-model or off-grade frame before generating the next one.

**Check every character against its sheet and the scale chart before moving
on.** Build a strip of sheet beside panels for each character and look at it.
The bar is **at least a 98% match to the turnaround sheet** (user rule,
2026-10-16). Silhouette, proportions, colours, markings, outfit and small
details all count, and a small detail change is a fail, not a pass. Attach the
turnaround first, before the hero image, and grade strictly: crop each
character at full resolution beside its turnaround, never judge from a
thumbnail.
Fix a miss by editing the original frame with the sheet attached ("change only
<character> to match Image 2; keep everything else identical"), not with a
fresh generation.

Attach *and* describe. Name the specific features in words too, especially as
negatives, because the model will drift toward its defaults even with a
reference present: "small, calm, almond-shaped eyes with a lowered upper lid —
do NOT make the eyes large, round or wide."

### Figure/ground is a prompt problem, not a rendering problem

A frame can be correct in every detail and still fail to communicate, because
the subject and the background sit at the same value, the same hue and the same
focus. Green plant against green foliage is the classic case: everything is
there, nothing reads.

The model will not solve this on its own — "a seedling in the forest" gets you
a seedling *lost* in the forest. Separation has to be asked for, and asking for
"shallow depth of field" alone is not enough. State all four:

- **Value** — light the subject and put the background several stops darker
  (or the reverse), so they differ in brightness, not just in content.
- **Focus** — background thrown to unreadable creamy bokeh, not merely soft.
- **Edge** — a rim or backlight along the subject's silhouette.
- **Subtraction** — name what must *not* be in the background. Buildings,
  boardwalks, readable leaves and bright sky all compete; listing them as
  exclusions works better than describing what should be there.

Then say the separation is the point of the shot. Framing it as the subject
rather than a technical note is what makes it survive into the render.

### A panel next to approved art is a continuity job, not a style job

When the panel you are generating cuts directly against a frame that already
exists, matching the *style* is not enough — the two shots have to look like the
same moment. Open the neighbouring frame and write its concrete anchors into the
prompt, in this order of importance:

1. **Wardrobe visible in frame** — a cuff, a sleeve colour, a watch. This is
   usually the only thing telling the audience it is the same person, and it is
   the easiest to get wrong because the style bible describes the whole costume
   while the frame shows two centimetres of it.
2. **The subject's own texture and colour** — the specific bark, wall, fabric.
3. **What is in the background and where** — which side, how defocused.
4. **The grade** — key, warmth, contrast. A darker, warmer version of the right
   composition still will not cut.

Then state what *changes*: the action moves on. Continuity is everything else
holding still while one thing progresses.

A miss here is invisible in isolation and obvious in sequence, so check
neighbouring panels side by side rather than one at a time.

### Continuing-context shots: the previous shot is a required reference

User rule, 2026-10-16: **a shot that continues context must use the shot
before it as a reference.**

**Which shots qualify.** Every shot except the film's first. Same scene: the
previous panel is the location and art-style reference. A scene's first panel,
or a cutaway to a new place: the previous panel is still attached, for art
style only ("new place, do not copy its location"). The panel *after* a cutaway
goes back to the last panel in the main location for the place, and still
continues the art style.

**How to attach it.** Give every image a numbered role in the prompt:

```
Image 1 is the previous shot of this same scene. Keep the same location,
set dressing, props and where they sit, the same lighting and grade, and the
same character state (wardrobe, hair, flower). Do NOT copy its framing:
this shot has its own camera, described below.
Image 2+ are the character sheets: copy identity exactly.
```

```bash
python3 scripts/gen_frame.py prompts.json 3 out.png --tab <id> \
  --prev output/storyboard-raw-02.png    # scene-cast sheets come from prompts.refs.json
```

**It runs in order, not in parallel.** Panel N needs panel N-1 accepted and on
disk first, so a scene runs serially. Parallelise across scenes (one account
per scene) instead of within one.

**Only accepted frames.** If the previous panel was rejected or is being
redone, fix it first. Never reference a superseded frame: it brings back the
very thing the user asked to change.

**Change the shot, not the room.** The reference holds the place still; the
prompt still has to state the new shot size, angle and action. If a result
copies the previous framing, add "different camera position from Image 1" and
name the new shot size again.

### Run the batch across every account you have

One worker per account, in parallel — each frame is ~40-90s of waiting, so a
serial batch on one account is mostly idle time. Two accounts roughly halves it:

```bash
python3 scripts/gen_batch.py prompts.json output/board-art \
  --tabs <id-acct-A>,<id-acct-B> --only 24,40,41,67 --ref approved.png
```

Panels are dealt out **alternately, not in contiguous blocks**. If an account
caps out mid-run the holes then land scattered across the board rather than
wiping one whole scene, and a board with scattered holes is still reviewable.
Each lane keeps its own failover list, so a capped or hung tab rolls onto the
other account instead of ending the batch.

### Batch scene by scene, not panel by panel or all at once

Generate one scene, look at it beside the existing art, then continue. A scene
is the right batch size: big enough that fixing the bible pays off across
several frames, small enough that a wrong style costs a few frames rather than
eighty. It also means a run that hits an account quota stops at a scene
boundary, leaving a coherent partial reel rather than a scatter of frames.

### Generating frames

Don't reinvent the browser pipeline — follow `gpt-image-web-ui` (steps 3–8, including
**4b: several references, one chooser per file**) and `script2vdo`'s Stage 2 for the
mechanics: browser attach/profile per this project's `CLAUDE.md`, and the
scripted per-frame poll/download cycle.

**One deliberate departure from script2vdo: do not use its style-anchor
pattern.** Attaching one early frame to every panel of the film as a general
style anchor drags the old direction into every "fresh" frame and, once
something has been rejected, keeps re-seeding the thing the user asked you to
move away from. Carry the overall look in words instead, with the visual brief
above repeated verbatim in every prompt. Attach source material the user
supplied (a photograph for likeness, an approved character sheet), **plus the
previous accepted shot whenever a shot continues context** (see
"Continuing-context shots"). That is a scene-local continuity reference, not a
film-wide style anchor.

What this skill changes is what goes *into* each prompt:

- State shot size, angle and framing explicitly ("medium close-up, eye-level,
  waist up, subject right of frame") — the model composes differently when
  told the shot size vs. left to guess.
- Ask for depth: foreground/midground/background elements for any WS/EWS,
  even a single soft-focus foreground object — flat wides are the most common
  storyboard complaint.
- Carry this project's lighting default (bright white daylight ~6000K, no
  warm/amber cast) and aspect ratio default (9:16, unless the script states
  otherwise — 16:9 for anything explicitly called a film/presentation) into
  every prompt's notes, same as the rest of this project's image work.

Save raw generated frames as `output/storyboard-raw-<NN>.png`.

Generate **one frame first and look at it** before launching the batch. A style
mismatch is obvious in a single frame and expensive across twelve, and the fix
is usually one clause in the brief rather than a different pipeline.

## Stage 3 — Annotate panels

For each generated frame, burn on the panel number, shot/duration badge and
camera-movement arrow:

```bash
python3 scripts/annotate_panel.py \
  output/storyboard-raw-<NN>.png output/board-art/panel-<NN>.png \
  --number <NN> --shot "<size> / <angle>" --movement <movement> \
  --duration <seconds> --no-bar
```

`--no-bar` draws the camera arrow and nothing else. Use it whenever the panel
feeds a boarding sheet — the sheet prints the same metadata in its own column,
and a bar burned into the frame just covers the composition. Drop the flag only
when the PNGs are being handed over on their own.

Name the output `panel-<NN>.png` in one art directory: that is the filename
Stage 4 looks for, so the board assembles itself as frames land.

Run once per panel (loop the shot list rows). Spot-check one or two annotated
frames with Read before reporting done — a badge that overlaps busy image
content or an arrow drawn on the wrong edge is much cheaper to fix here than
after the user has reviewed the whole board.

### Burn the supers onto the frames

A board that only lists its titles in the caption leaves three questions open:
do the words fit, do they collide with the subject, and does the frame have
anywhere to put them. Compositing them answers all three at a glance — which is
the point of doing it before the edit rather than during.

```bash
python3 scripts/burn_supers.py output/board-art output/supers.json
```

The clean plate is copied to `board-art/plates/` on first run and every burn
composites from that copy, so re-running with different wording is lossless and
never degrades the art. Each line carries its own size multiplier so a headline
keeps its hierarchy over supporting stats, and `scrim` is per-panel because a
bright busy plate needs far more darkening behind white type than a dark one.

Two traps, both of which cost a pass here:

- **A logo screenshotted onto white has no alpha** and lands as a white box.
  Key the white out, and if the plate is bright, recolour the mark to white
  rather than fighting a green logo on green foliage.
- **Arrows are tofu again.** Futura has no U+2192, exactly as the sheet font
  didn't. Use `->` in super text. Any font swap re-opens this — check a burned
  frame, not just the JSON.

## Stage 4 — Boarding sheet PDF

The thing people circulate for review is a PDF laid out as a **boarding
sheet**, not a grid of pictures with captions. The difference is what a
reviewer or a crew can do with it: a boarding sheet carries the information
needed to shoot or animate the panel, in fixed positions they can scan down.

Anatomy, and why each part is there:

- **Title block on every page** — production, sequence, format, version, date,
  page N of M. Boards get printed, marked up and separated; a loose page with
  no version on it is a page someone will work from after it's been superseded.
- **Panel number and scene/shot slug in a fixed left gutter** — the reference
  everyone uses to talk about the shot, always in the same place.
- **The frame, clean, at the correct aspect ratio.** Camera-movement arrows go
  *on* the frame; nothing else does. Text burned across the image covers the
  composition the panel exists to communicate — so generate panels with
  `annotate_panel.py --no-bar` when they feed the sheet.
- **Metadata in labelled fields beside the frame**, not one prose blob:
  SHOT / CAMERA / DUR on one line, then ACTION, then DIALOGUE / VO, then
  CONTINUITY. A director scanning for camera moves reads one column.
- **A transition strip between panels** — CUT, MATCH CUT, DISSOLVE. The cut
  between two frames is a decision the board is making, so it has to be on the
  page; the reviewer is approving the transition as much as the frames.

### From shot list to PDF in two commands

The shot list is the source of truth for numbering, durations and continuity
notes, so the sheet is generated from it rather than retyped — retyping is
where panel numbers and durations drift apart, and a board that disagrees with
its own shot list is worse than no board.

```bash
python3 scripts/shotlist_to_spec.py \
  output/shotlist-<name>.md output/board-art output/spec.json \
  --production "FILM TITLE" --version v1 --date <YYYY-MM-DD>

python3 scripts/boarding_sheet.py output/spec.json output/<name>-board.pdf --per-page 8
```

`shotlist_to_spec.py` parses the Stage 1 tables, derives each panel's
scene/shot slug, reads transitions out of the action and continuity columns
(MATCH CUT, DISSOLVE, …, defaulting to CUT), and writes a hatched TO BE DRAWN
card for every panel with no art yet. That last part matters: it means the
board prints from the first frame onward, with its holes visible, instead of
existing only once every panel is finished.

### Iterate on HTML, deliver as PDF

Two outputs, different jobs — and neither costs model tokens, they are local
Pillow and string formatting:

```bash
python3 scripts/board_html.py spec.json output/board.html --open   # working
python3 scripts/boarding_sheet.py spec.json output/board.pdf --per-page 8 --landscape
```

`board_html.py` points at the PNGs on disk rather than embedding them, so it has
**no rebuild step**: regenerate a frame, hit refresh, see it. Leave it open in a
browser tab for the whole session. The PDF is the deliverable — rebuild it when
someone is going to read it, not on every frame.

**Where the cost actually is.** Neither build is expensive; a 78-panel PDF is
about 3 seconds of local CPU and the HTML is instant. The budget goes to
(1) generating frames, which is metered per account, and (2) *looking* at
frames, since every image a model views costs vision tokens. So:

- **Review in contact sheets, not one frame at a time.** Compose the panels you
  want to check into a single strip or grid with PIL and view that once. Eight
  separate looks become one.
- **Get the prompt right before the batch.** One frame, look, fix the bible,
  then run the scene. A wrong style caught on frame 1 costs one generation;
  caught on frame 40 costs forty.
- **Never re-render the board to check the board.** Look at the panel PNGs
  directly; the sheet layout is deterministic and does not need re-verifying
  once it is right.

### What each panel carries

A contact board is read for more than pictures, so the caption is a labelled
block rather than a paragraph — the reviewer scanning for one thing finds it in
the same place on every panel:

| Field | Source |
|---|---|
| number · slug · shot · camera · dur | shot list |
| VISUAL | the generation prompt, minus its framing sentence and style boilerplate |
| ACTION | the shot list's action column |
| KEY | the scene's key message, from `--scene-meta` |
| VO | inline `VO: "…"` from the action; otherwise the scene's narration on that scene's first panel, and `-` on every other panel |
| SFX | keyword pass over the action — a first draft for a supervisor to edit |
| AMB | the scene's ambience, from `--scene-meta` |
| CONT. | the continuity note, in red |
| >> | the transition into the next panel |

Two rules that keep this from becoming padding: **VISUAL never falls back to
ACTION** (the same sentence under two labels reads as filler, not detail), and
VISUAL drops its leading framing sentence because shot size, angle and move
already have their own columns.

`--scene-meta` is a small JSON keyed by scene number carrying `key_message`,
`ambient`, `voiceover` and `script`. `script` is the scene's text copied verbatim
from the script file, and it prints on **every** panel of that scene as the first
field (user, 2026-10-16: "fill every text to all panel"), with line breaks kept. Those are scene-level facts, so they belong in one
file rather than being retyped per panel.

**Voiceover appears on every panel, but the narration itself prints once per
scene.** A scene's narration is a paragraph; repeating it under all seven of its
panels is padding that pushes the per-panel fields off the page. So it lands on
the scene's first panel, any panel with an inline `VO: "…"` gets that line, and
every other panel prints `-`.

The dash matters: a blank row is ambiguous — no narration, or nobody filled it
in? An explicit `-` records that the shot plays without VO, which is a decision
the board should carry rather than leave to inference.

```bash
# detail sheet — 2 panels/page, metadata beside each frame (default)
python3 scripts/boarding_sheet.py spec.json output/<name>-storyboard.pdf

# contact board — 8 panels/page, portrait 2x4, caption under each frame
python3 scripts/boarding_sheet.py spec.json output/<name>-board.pdf --per-page 8
```

**Legibility beats density.** The caption block is a fixed cost per panel, so
packing more panels onto a page shrinks the type, not the pictures — and a board
whose notes cannot be read at arm's length is a board nobody reads. 6-up (3x2)
is the default landscape sheet for that reason; `--per-page 8` still exists for
a pure contact/rhythm pass where the pictures are the point and the captions are
reference only.

Pick by what the reader is doing. **2-up** is for approving or shooting a
handful of shots — every field is legible and there is room for continuity
notes. **8-up** is for reading a sequence's rhythm: shot sizes and cut pattern
across a whole scene at a glance, with the caption trimmed to number, slug,
shot/camera/duration, two lines of action and the transition.

The 8-up grid is portrait 2×4 rather than landscape 4×2 on purpose — four
16:9 frames across a landscape page caps each frame at roughly a third of the
height it could have, and leaves the bottom of the sheet empty.

The spec is JSON (the field list is in the script's docstring) — with this many
fields per panel, a JSON file is easier to build from the shot list and easier
to re-render than a long flag list.

Panels with no art yet belong in the sheet as explicit `ART NEEDED` cards
rather than being omitted — a reviewer needs to see the hole to approve
filling it.

**Non-Latin scripts**: the sheet defaults to a font covering Latin and Thai
because Arial silently renders Thai as empty boxes, which destroys a VO line
without erroring. If a board arrives in another script, check one rendered
page before sending it.

## Outputs

- `output/shotlist-<name>.md` — the shot list table (always)
- `output/storyboard-raw-<NN>.png` — un-annotated frames (if art was generated)
- `output/board-art/panel-<NN>.png` — annotated panels + auto TO BE DRAWN cards
- `output/spec.json` — the generated sheet spec
- `output/<name>-board.pdf` — the boarding sheet, the review deliverable

## Failure modes worth knowing before they cost you a batch

These are the ones that cost real time here. Each is cheap to avoid and
expensive to discover.

| Symptom | Cause | Do this |
|---|---|---|
| Deck pages "look empty" | text scraping; image-only pages scrape as blank | screenshot pages, look at them |
| Coverage report is confidently wrong | board filenames mapped to scene numbers | map by the scene heading on the page |
| Board prints "0 awaiting art" while mostly empty | placeholders written as real filenames | placeholders are `panel-NN.todo.png` |
| Generation hangs ~10 min | poller can't tell "blocked" from "slow" | `gen_frame.py` fails fast on quota/refusal |
| A batch stalls on one frame for the full timeout | the tab's renderer hung; dead polls look like a slow render | 4 dead polls = unresponsive target, fail over |
| A hung tab stalls for many minutes and never fails over | timeouts stack: socket timeout x ev() retries x the loop calling it | one wall-clock DEADLINE per tab attempt, short socket timeout |
| A panel is saved with a totally unrelated image | the shared tab was navigated mid-run; the poller downloaded whatever picture was on screen | pin the conversation URL **and** verify the prompt text is still on the page before downloading |
| A working account reports "quota exhausted" | page text read whole-page; the sidebar CTA matches forever | scope the check to `<main>` |
| Wrong account gets driven | tab matched by URL with several profiles open | pass CDP target ids |
| Empty establishing shot comes back full of people | environment prose reads as content to depict | "no people" negative; people-neutral WS/EWS |
| Frames drift across a batch | prompts composed one at a time | one style bible, repeated verbatim |
| Batch refuses partway through, looks like quota | a studio name in the style field trips the similarity guardrail | describe the render, never name a studio |
| Thai/CJK text prints as empty boxes | Arial has no glyphs and does not error | sheet uses a multi-script face |
| Arrows in the text print as empty boxes | even the multi-script face lacks U+2192 etc. | glyphs mapped to ASCII on every text path in |
| A label collides with its own value | label column width hardcoded | measure the widest label in use |
| Fields come out blank after a rebuild | spec regenerated without `--scene-meta` / `--prompts-dir` | keep the full command with the deliverable |
| PDF looks unfinished | metadata floating in white; last page stretched | ruled form fields; constant row height |
| References attach in the wrong order, or one is missing | several files passed to one upload (input isn't `multiple`), or chooser+upload calls fired in parallel and raced | one chooser→upload pair per file, in sequence; check the `Remove <filename>` chips before typing (gpt-image-web-ui step 4b) |
| Old attachments or another agent's text go out with your prompt | the composer draft is per-profile and survives navigation | clear chips and text first, compare the composer length with the prompt before Send |
| Sent frame shows a "Grandpa"/other-project prompt in your chat | an unsent draft from another agent's tab leaked in | stop it, resend clean, tell the user whose draft leaked |

The pattern behind most of them: **trusting metadata instead of looking at the
artifact.** Filenames, alt text, page text and exit codes all described the
work as fine while it was wrong. Open the render, open the frame, open the PDF.

## Handoff to animation

If the user wants these boards turned into a moving draft cut, that's
`script2vdo` stage 3 onward (Magnific + Kling, then ffmpeg assembly) — point
it at `output/storyboard-<NN>.png` (or the raw frames, its choice) instead of
having it regenerate frame 1 itself, since you've already done the boarding
work. Don't run that pipeline as part of this skill; hand off and stop.
