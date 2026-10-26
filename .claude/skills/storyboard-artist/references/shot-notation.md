# Shot notation glossary

Reference only — pull in when writing the shot list, not needed for every
invocation.

## Shot sizes (abbreviation → framing)

| Abbr | Name              | Framing                          |
| ---- | ----------------- | --------------------------------- |
| ECU  | Extreme close-up  | Eyes / single detail fill frame   |
| CU   | Close-up          | Head fills frame                  |
| MCU  | Medium close-up   | Head + shoulders                  |
| MS   | Medium shot       | Waist up                          |
| MLS  | Medium long shot  | Knees up                          |
| WS   | Wide/full shot     | Full body, some environment       |
| EWS  | Extreme wide shot | Subject small in environment      |

## Angles

`eye-level` (default, neutral) · `high-angle` (subject small/vulnerable) ·
`low-angle` (subject powerful) · `OTS` (over-the-shoulder) · `POV`.

## Camera movement → arrow (matches `scripts/annotate_panel.py --movement`)

| Movement values | Arrow drawn | Meaning |
| --- | --- | --- |
| `static` | none | locked-off camera |
| `pan-left` / `pan-right` | curved arrow, top edge | camera pivots horizontally |
| `tilt-up` / `tilt-down` | straight arrow, right edge | camera pivots vertically |
| `track-left` / `track-right` | straight arrow, top edge | camera physically moves sideways |
| `dolly-in` / `dolly-out` | 4-point in/out arrows, center | camera physically moves toward/away |
| `zoom-in` / `zoom-out` | 4-point in/out arrows, center | lens zooms (no physical move) |

Convention carried from real board practice: camera-movement arrows are
**solid, bold, near the frame edge**. Subject/object movement (if you ever
need it) is a thinner dashed arrow drawn near the subject itself — the
annotate script doesn't draw those; note subject movement in the shot list's
Action column in words instead, it's rarely worth a second arrow at draft
stage.

## Rule of economy

One panel per **camera angle change or significant new action** — not one
panel per line of dialogue or per beat of movement. If an arrow (camera pan)
or a word in the Action column ("she stands") can carry it, don't spend a
panel on it. Boards that over-panel are the #1 sign of a first-timer.

## Continuity checks worth a pass before finalizing

- **180° line**: for any scene with 2+ characters talking, pick one side of
  the imaginary line between them and keep the camera on that side for the
  whole scene unless a shot deliberately crosses it (e.g. a character walks
  through frame to justify the flip). Flag any panel that jumps sides.
- **Screen direction**: a character/vehicle moving right stays moving right
  across cuts unless the scene establishes a turn.
- **Eyeline match**: in shot/reverse-shot pairs, both characters should be
  looking into frame toward each other, not both looking the same way.
- For anything with more than ~3 setups in one location, a two-line text
  floor plan (camera positions numbered, roughly where each faces) catches
  line-crossing before art is spent on it — cheaper than redrawing panels.
