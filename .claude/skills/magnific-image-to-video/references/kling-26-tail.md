# Kling 2.6 with a video tail — draw-on / build-up motion

Use when the finished artwork should be the **last** frame, not the first: a
drawing that draws itself, a build-up, an assembly, a reveal that lands on a
known image. Kling 2.5 cannot do this — it exposes only `first-frame`. Kling 2.6
adds a `last-frame` input (labelled **End image** in the node).

For a true blank-to-artwork draw-on, feed both ends:

- **Start image** ← a flat plate matching the artwork's background (a solid
  colour PNG at the same size), so the clip opens on an empty page.
- **End image** ← the artwork.

Without a start plate the model invents an opening frame and the first second
looks like a different drawing.

## The sound trap — read this before your first run

Kling 2.6 rejects any run that has a tail while sound is on:

```
Your request failed
Sound and video tail cannot be used together. Disable sound or remove the video tail.
```

The node's Sound toggle **already reads off** when this happens, and once a tail
is connected that toggle is `pointer-events: none`, so it cannot be clicked. The
config simply never received an explicit `false`.

Fix, on a node that has **no tail connected yet**: flip the switch on and then
off through its `sr-only` checkbox. That writes the explicit value.

```js
const n = document.querySelector('[data-id="<vg-id>"]');
const sw = n.querySelector('[role="switch"]');           // the sr-only checkbox
const fire = (v) => {
  sw.checked = v;
  sw.dispatchEvent(new Event('input',  {bubbles: true}));
  sw.dispatchEvent(new Event('change', {bubbles: true}));
};
fire(true);  await wait(400);
fire(false); await wait(400);
```

Order matters: **toggle first, connect the tail second.** A node that already
failed cannot be repaired this way — its error overlay swallows clicks. Delete
it and build a fresh one.

## Per-shot loop

Do this once per image; do **not** wait for any generation between shots, the
submissions run in parallel server-side.

1. `browser_click` the toolbar add button `[data-cy="board-main-toolbar-add-button"]`.
2. Tag the palette's "Video Generator" row and `browser_click` it (see the
   palette note in SKILL.md — the row only responds to a real Playwright click).
3. One `browser_evaluate` that: finds the newest node with
   `[data-cy="input-handle-prompt"]`, runs the sound toggle above, types the
   prompt into its `contenteditable`, and force-shows the four handles it is
   about to drag (`visibility`, `opacity`, `pointer-events` inline, `!important`).
4. Zoom to fit — click the `%` button, then `Zoom to fit`. Each added node
   recentres the canvas, so the image nodes drift off-screen and the drag fails
   with "element is outside of the viewport". Cheaper to do it every shot than
   to recover.
5. `browser_drag` blank plate `output` → node `first-frame`.
6. `browser_drag` artwork `output` → node `last-frame`.
7. `browser_click` `[data-cy="workflow-run-icon-button"]` inside the node.

Roughly seven calls per shot. Sixteen shots ran clean this way.

## Prompt shape

Describe the drawing appearing, not a camera move, and forbid anything the final
frame does not contain:

> A child's crayon doodle draws itself onto a completely blank flat green page.
> Lines and letters appear progressively, stroke by stroke, as if an invisible
> child were drawing, until the finished doodle exactly matches the final frame.
> No hand, no pen, no paper texture, nothing drawn that is not in the final
> frame. The green background stays perfectly flat and unchanged. Static
> locked-off camera, no zoom, no pan.

Lettering survives this treatment. The model is copying toward a known target
frame rather than inventing glyphs, which is what garbles text in first-frame
runs.

## Node facts

- Selecting Kling 2.6 switches the node to `1080p` and adds both the **Sound**
  toggle and the **End image** input. Output lands at 1916x1080, 24 fps, 5.08 s.
- Inputs after the switch: `last-frame`, `first-frame`, `prompt`.
- `[data-cy="workflow-run-icon-button"]` is the reliable run target on this
  build. The "last enabled button" heuristic in SKILL.md predates it.
- An error state covers the node with a full-canvas overlay
  (`absolute inset-0 z-40`), which blocks every other click. Clear it with
  `[data-cy="dismiss-error"]` before touching anything else.
