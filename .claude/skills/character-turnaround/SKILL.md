---
name: character-turnaround
description: >-
  Generate an animation-production character turnaround as 8 SEPARATE single-figure
  frames rotated 45 degrees each (0/45/90/135/180/225/270/315) through the ChatGPT
  web UI, keeping one character on-model across every angle. Use this whenever the
  user has a character reference (a design, a 3D render, an existing front view) and
  wants a turnaround, rotation sheet, model sheet, "spin around" reference, or
  "the character from every angle / all sides / front-side-back" — even if they say
  "character sheet" or "45 degree turn" without the word "turnaround", and even if
  they first ask for a single grid image (this skill's per-frame approach gives far
  more usable resolution than one crowded grid). Works for humanoids, creatures, and
  quadrupeds. Builds on the gpt-image-web-ui browser pipeline.
---

# Character turnaround (8 separate frames)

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

Produce a clean animation turnaround of ONE character as **eight individual
images**, each a single full-body figure rotated 45° from the last, covering a
full 360°. This is a specialization of the **gpt-image-web-ui** skill: reuse its
browser pipeline (logged-in Chrome on CDP :9222, attach reference, send prompt,
poll, download) and its launch/troubleshooting guidance in the project CLAUDE.md.
This file adds the turnaround-specific method.

*Validated across three character types: a humanoid (leaf-fairy), a long aquatic
creature (whale), and a quadruped (elephant). The method below is what survived
those runs — including the parts that failed first.*

## Why 8 separate frames, not one grid

A single "turnaround sheet" image crams 8 tiny figures into one frame, so each
view is ~1/8 resolution and detail smears. Eight separate frames give each angle
the model's full pixel budget — the difference between a thumbnail and a usable
asset. If the user asks for a grid, still deliver frames (assemble a contact sheet
at the end for review — step 5). Only make a true single grid if they insist after
you've explained the tradeoff.

## Step 0 — pick orientation and pose from the SILHOUETTE (do this first)

The biggest early mistake is defaulting to portrait + "A-pose"; that only fits
upright bipeds. Look at the reference and choose:

- **Orientation** by the character's bounding box:
  - Upright / bipedal (humanoid, standing creature) → **9:16 portrait**.
  - Long / horizontal (whale, snake, car, quadruped) → **16:9 landscape**.
  - Roughly square, or tall feature on a wide body (elephant with a tree on its
    back) → **landscape or 1:1**, whichever wastes less white space.
  - Whatever you pick, **use it for all 8 frames** — a turnaround with mixed
    aspect ratios won't line up.
- **Neutral pose**, held identical every frame:
  - Humanoid → relaxed **A-pose** (arms slightly away from the body).
  - Quadruped → **standing squarely**, all legs visible, head level.
  - Swimming/flying creature → **body level and straight**, fins/wings in a
    neutral spread.

State the chosen orientation and pose explicitly in every prompt.

## The 8 angles

Rotate the character one consistent direction (below: turning so the face points
to the **viewer's right** at 90°, continuing around the back, then the left). Keep
that direction fixed for the whole set or the rotation won't read as continuous.

| Frame | Degrees | Humanoid / upright | Long creature or quadruped |
|------:|:-------:|--------------------|-----------------------------|
| 1 | 0   | front | **head-on** (face toward camera) |
| 2 | 45  | front three-quarter (right) | front three-quarter (right) |
| 3 | 90  | right side profile | right side profile |
| 4 | 135 | back three-quarter (right) | rear three-quarter (right) |
| 5 | 180 | back | **tail-on / rear** |
| 6 | 225 | back three-quarter (left) | rear three-quarter (left) |
| 7 | 270 | left side profile | left side profile |
| 8 | 315 | front three-quarter (left) | front three-quarter (left) |

**Heads-up for long creatures:** the 0° head-on and 180° tail-on *poles* are the
hardest views — the body is heavily foreshortened and the model tends to produce an
odd "spread" pose. They're legitimate, but if the user's goal is animation
reference, the profiles (90/270) and three-quarters are the useful hero views. If a
pole comes out weird, either accept it, calibrate, or ask whether a front-3/4 /
rear-3/4 would serve them better than a true head-on / tail-on.

## The one technique that makes or breaks this

**Give each frame a strong ABSOLUTE angle description. Do NOT prompt "same as the
previous/front frame, now rotate 45°."** That phrasing pins the model to the last
image and it barely turns — you get eight near-identical fronts. This was the single
biggest failure mode; it cost several wasted regenerations before switching approach.

For every frame:
- State the **absolute target** ("a true full side profile at 90°", "the full
  back / tail-on", "halfway between the 90° right profile and the full back").
- Say what we should and should NOT see ("we see only the profile — one eye, the
  nose pointing right"; "NOT a front view, NOT a three-quarter view").
- Paste the **identity lock** into every prompt AND **re-attach the reference
  images on every frame** (next section explains why once is not enough).

## The identity lock — paste it into EVERY prompt

### Why the character drifts (root cause — read this before blaming the prompt)

**The image tool never sees your reference image. It renders from a text prompt
that ChatGPT writes for it that turn.** Everything you uploaded in message 1 has
to survive a round-trip through prose before it reaches the renderer, and anything
you did not restate *in this turn's words* is re-invented from scratch.

Three consequences, all observed in real runs:

1. **Uploading the reference once is not enough.** Frames 3–8 inherit only whatever
   description ChatGPT happens to re-summarise. Crest height, body width and pose
   wander frame to frame — 180° came back with a stubby crest and a fat body from
   the same chat that produced a perfect 90°.
2. **Adjectives are the only channel, so vague adjectives = drift.** "Compact",
   "about one third", "slim" get re-interpreted every turn. Absolute, countable,
   measurable wording survives; subjective wording does not.
3. **Frames are rendered independently, so scale does not inherit either.** Framing
   must be restated numerically every frame or the figure grows and shrinks.

The fixes below all follow from that: **re-attach the images every frame, describe
in measurables, restate framing every frame.**

### Re-attach the references on EVERY frame (not once)

Attach, in this order, and name them in the prompt:

- **IMAGE A** — the official front design (character authority).
- **IMAGE B** — any official side/other approved view the user supplied.
- **IMAGE C** — the last frame of this turnaround you already approved
  (scale + style authority: *"match IMAGE C for size and framing"*).

Re-uploading costs one extra tool call per frame and kills the dominant failure
mode. Do not skip it to save time — a redo costs 90 s, the upload costs 2 s.

### Write the inventory in measurables, not adjectives

Replace every subjective word with something countable or proportional:

| Instead of | Write |
|---|---|
| "a compact crest" | "crest spikes rise ~40% of the head height above the skull" |
| "slim body" | "body width ≈ 0.8 × head width at its widest" |
| "big eyes" | "eyes ≈ 1/3 of face width each, separated by half an eye-width" |
| "a few tail feathers" | "exactly THREE tail feathers, on the character's left only" |

**Don't estimate the measurables — measure them.** Eyeballed percentages drift
just like adjectives (an eyeballed "hem at 93%" once described a dress a third
longer than the real one). Get the real numbers with the bundled script before
writing the lock — see workflow step 1.

Lead with the positive spec, then the "do NOT" — a bare negation still puts the
unwanted word in the prompt ("do not make it fluffy" can render fluff).

Before frame 0°, write a **feature inventory** — a one-line description per part,
read off the reference, each with its own "do NOT" where the model tends to drift:

```
STRICT IDENTITY LOCK — copy from the uploaded reference, do not invent, do not
restyle, do not "improve". This is a turnaround of an EXISTING character: only the
camera angle changes. Reproduce the reference's design 100%.
- <hair/crest>: <exact shape, size relative to head>. Do NOT make it bigger/fluffier.
- <head + body>: <exact proportions>. Do NOT make it fatter, rounder or wider.
- <eyes>: <size, spacing, pupils, brows>, exactly as the reference.
- <mouth/beak/nose>: <shape and colour>.
- <arms/limbs>: <how they hang>. Do NOT restage the pose.
- <asymmetric parts — tail, props, markings>: <which side, how many>. Do NOT mirror
  or duplicate them to make the design symmetric.
- <feet/base>: <shape, colour, toe count>.
- <colours>: <named palette>.
Any detail not visible at this angle stays exactly as the reference — do not invent
a new version of it.
```

Keep that block verbatim in every subsequent frame prompt — never shorten it to
"keep it on-model", and never assume an earlier frame's description carries over.

Add the **framing contract** to every frame too, since scale does not inherit:

```
Match IMAGE C for size and framing: the character occupies the same height in
frame — <topmost feature> just below the top edge, feet just above the bottom
edge, same camera distance.
```

**Check identity before angle on every frame.** A frame at the perfect angle with a
redesigned character is a reject. Reject out loud and name the measurable that
broke: *"Reject — the crest is a stub; it must rise ~40% of the head height above
the skull as in IMAGE C."* Do not accept a near-miss and move on: every accepted
frame becomes IMAGE C for the next one, so one sloppy pass corrupts the rest.

Cardinals (0/90/180/270) are easy and unambiguous — they came out clean on the
first try for every character. Diagonals (45/135/225/315) are where the model
drifts; describe each as **"exactly halfway between"** its two neighboring
cardinals, which you can now point at because they already exist in the chat.

**Label prompts by absolute degrees, not sequential frame numbers.** You generate
out of numeric order (cardinals first), so "the 90-degree view" is clearer to the
model than "frame 3" and avoids it trying to lay out a numbered sheet.

## Per-frame spec (every prompt includes these)

- Exactly ONE full-body figure, whole subject with a little margin, centered.
- The neutral pose chosen in Step 0, **identical every frame**.
- **Pure white background**, flat even lighting, **no drop shadow**.
- **Identical scale and identical camera distance** — the subject should occupy the
  same height/footprint in every frame. (Scale drift is the most common
  cross-frame flaw, especially on foreshortened poles; you can't fully eliminate it,
  so check it on the contact sheet and regenerate the worst offender if needed.)
- Identical costume, colors, flora, and markings across all 8.
- The full **identity lock** block (see above) — never a summarised "keep it
  on-model", which the model ignores.
- **No text, labels, grids, or captions.**
- The orientation chosen in Step 0 (portrait or landscape), stated as e.g.
  "9:16 vertical" or "16:9 landscape".

## Workflow

### 0. Session + reference + Step-0 decision

Confirm the logged-in ChatGPT session (project CLAUDE.md "Browser launch — the
working path"; quick check: `curl -s http://127.0.0.1:${CDP_PORT:-9222}/json/version`, then
navigate to chatgpt.com and confirm `#prompt-textarea` exists). Work in one fresh
chat for all 8 frames, but **re-attach the reference images with every single frame
prompt** (gpt-image-web-ui step 4) — see "Why the character drifts". Make the
Step-0 orientation/pose decision before the first prompt.

### 1. Measure the reference, then set the 0° template (verify by numbers, not eyes)

**1a. Pixel-box pass on the reference — BEFORE the first prompt:**

```bash
python3 .claude/skills/character-turnaround/scripts/measure_proportions.py \
  "<reference.png>"
```

It prints the figure's W:H ratio, widest row, and the vertical color bands down
the central strip as % of figure height (e.g. flower 0–18%, head mass to chin
at 69%, dress 69–93%, shorts 89–94%, legs+feet 94–100%). **Write the identity
lock's proportion lines from this table** — state each element as its measured
band ("the chin sits at 69% of total height; the dress occupies ONLY 69–93%;
legs+feet are the bottom 6%"), and state the overall W:H ratio. Numbers survive
the prompt round-trip; eyeballed fractions don't.

**1b. Generate the primary view** (front, or head-on for a long creature) with
the full identity lock, saying this frame **locks the framing, scale, pose,
costume and colors** that later frames reuse.

**1c. Verify the anchor with the SAME script**, not by eye:

```bash
python3 .claude/skills/character-turnaround/scripts/measure_proportions.py \
  "<reference.png>" "<turnaround-dir>/<name>_turn_000.png"
```

Accept only if every band boundary matches the reference within **~2–3%**.
Regenerate until it does — everything anchors to this frame, so a drifted 0°
poisons all eight.

**Watch for compensation cheats: the model will "fix" one element by distorting
its neighbor.** Told "the legs are too long", it stretched the dress longer to
cover them instead of shortening the legs — the silhouette looked plausible but
two bands were now wrong. The band diff catches this because each element is
checked independently; a visual glance does not. When rejecting, name the band
("the dress must END at 93%, the chin stays at 69%"), never just the symptom
("legs too long"), or the fix will land in the wrong element.

### 2. Cardinals: 90°, 180°, 270°

Generate the three remaining cardinals with strong absolute descriptions (profile /
back / opposite profile). These are the easy wins and become reference points for
the diagonals.

### 3. Diagonals: 45°, 135°, 225°, 315°

Describe each as the midpoint between its neighboring cardinals. 315° mirrors 45°;
225° mirrors 135°. **225° is the flakiest of the four** — in practice it drifts
(under-rotates toward the back, or overshoots into the side profile) more than the
others. Pin it explicitly against BOTH neighbors ("halfway between the 180° back and
the 270° left profile — more back than side, NOT a full profile") and expect a
calibration pass.

### 4. Verify each frame and calibrate

After each download, **look at the image** (Read the PNG). Two failure modes, fixed
by a follow-up in the same chat:
- **Under-rotated** (looks like the previous view / barely moved): *"That barely
  rotated — I need a CLEAR, obvious turn. Turn the whole body AND head so [what we
  should now see]. Clearly rotated, NOT near-[previous]."*
- **Overshot** (a 3/4 came out as a full profile, or two frames look identical):
  *"That overshot — sit EXACTLY halfway between [cardinal A] and [cardinal B]. More
  [X] than [Y]; do NOT show a full profile."*

Also re-check identity (costume/flora/markings/colors/proportions) and scale. If a
frame drifts off-model, regenerate naming the specific features that changed.

For the 0°/180° poles and side profiles, `measure_proportions.py` (step 1) works
on generated frames too — run it whenever proportions look off and diff the bands
against the reference instead of arguing with the model in adjectives.

### 5. Save + contact sheet

Save each frame as `<name>_turn_000.png … _315.png` in a `turnaround-<name>/` folder
next to the source asset (decode via gpt-image-web-ui step 8). Then assemble a
horizontal contact sheet to eyeball the whole rotation and spot scale/consistency
issues:

```bash
python3 .claude/skills/character-turnaround/scripts/contact_sheet.py \
  "<turnaround-dir>" "<turnaround-dir>/<name>_turnaround_contactsheet.png"
```

The script tiles all `*_turn_*.png` frames left-to-right at a common height on white
(works for any frame count and either orientation). Present the contact sheet and
offer to nudge any single angle.

## Operational recovery — the ChatGPT image tool is flaky under load

Generating 8 images back-to-back reliably trips these; handle them, don't abort:

- **"The image-generation tool encountered an error."** Transient. Just resend the
  same prompt. It usually succeeds on the 2nd try. (Sometimes takes two resends.)
- **Stuck "generating" state** — the image is fully rendered (full natural size,
  titled alt) but the stop-button never clears, which **blocks the send button** for
  the next frame. Fix: **reload the chat** (`browser_navigate` to the same
  `/c/<id>` URL). This resets the UI without losing any generated images, then
  continue. Don't keep clicking stop — it doesn't clear it.
- **Done-detection when the UI hangs:** treat a frame as done when its image is at
  **full natural size and stable across one extra poll**, even if the stop indicator
  lingers or the colon-title hasn't appeared. You can download it regardless.
- Poll per gpt-image-web-ui step 7: wait ~40s, then check every ~15s.

## Pacing

Each frame is ~60–90 s; a full 8-frame set with verification and a calibration pass
or two runs **~15–20 minutes** (longer if the tool errors). Tell the user it's a
long run up front. For a quick generalization check on a new character, a
representative subset — front, one 3/4, one profile, and the back (4 frames) — is
enough to confirm it'll work before committing to all 8.

## Adapting the count

Finer turnarounds (12 frames / 30°) or coarser (4 cardinals only) use the same
method — cardinals first, then interpolate in-betweens as "halfway between" existing
neighbors, always with absolute descriptions. Landscape single-grid variants exist
but sacrifice per-view resolution; prefer separate frames.
