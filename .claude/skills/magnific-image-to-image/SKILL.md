---
name: magnific-image-to-image
description: Bulk image-to-image on the Magnific Spaces canvas — upload local images, wire each into an Image Generator node (GPT Image 2, Nano Banana, Seedream, Flux…) with a per-image prompt and one or more reference images, run them, and pull the full-res results to disk. Trigger whenever the user wants to restyle, polish, retexture, upres-by-regeneration, or otherwise re-render existing images through a model on Magnific: "polish these to 3D style", "run these through GPT Image 2", "i2i these", "restyle this folder", "use this photo as a texture reference", "regenerate with nano banana", "make these look like X" — with or without a magnific.com/app/spaces/<uuid> URL. Use this instead of magnific-image-to-video whenever the output is images, not clips.
---

# magnific-image-to-image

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

Sibling of [magnific-image-to-video](../magnific-image-to-video/SKILL.md). **All the shared
canvas mechanics live there** — read it for: CDP prerequisites, the toolbar `+`, batch upload, the **`$MAGNIFIC_PROFILE`** Chrome profile (from `config.env`) Magnific is logged in on,
node-ID discovery, Zoom-to-fit, the handle-visibility CSS override, de-overlapping stacked
nodes, and the `window.__mag` helpers. This file is only the image-to-image deltas.

## Work in your own tab

Open one dedicated tab for the run and stay on it:

```
mcp__playwright__browser_tabs  action: "new", url: "<space url>?page=<page id>"
```

Chrome is shared with the user and other agents. A peer session driving the same
tab navigates it back to its own page between your calls — nodes then read
`not mounted`, and clicks can land on someone else's node (confirmed
2026-09-13). If a tool result shows a URL that is not your page id, you are on
the wrong tab: `browser_tabs action: "select"` back to yours. One tab for the
whole run, never one per action.

## The deltas vs. the video flow

| | Video Generator | **Image Generator** |
|---|---|---|
| `+` menu item | `Video Generator` | `Image Generator` |
| Input handles | `prompt`, `first-frame` | `prompt`, **`reference`** |
| Output handles | `start-frame`, `end-frame`, `output`, `audio-output` | `output` |
| Settings row | model / ratio / duration / res | model / ratio / res / **quality** |
| Sticky per tab | model + ratio | model + ratio (**quality is not — re-set it**) |

**Multiple images can feed the same `reference` handle.** That's how you give one generation both
a character crop *and* a texture/style photo — just drag two edges into the same port. Reference
them positionally in the prompt ("the second reference photo").

## Flow

1. **Space** — existing URL, or make one (see the video skill's `references/create-space.md`).
2. **Upload all images in one batch** (video skill, step 2). Files must live inside the project dir.
3. **Per output image:** `+` → `Image Generator` → set model/quality → set prompt → move the node
   off the stack → drag every reference edge in → select the node → run.
4. **Download** the results (below).

### Adding the node and capturing its id

Snapshot ids before, diff after — positional `[length-1]` lookup is fragile:

```js
window.__mag._before = new Set([...document.querySelectorAll('.vue-flow__node')].map(n=>n.dataset.id));
window.__mag.openPlus();
// next evaluate:
[...document.querySelectorAll('div')]
  .filter(d => d.children.length===0 && d.textContent?.trim()==='Image Generator')[0]
  .closest('[class*="cursor-pointer"]')?.click();
// next evaluate:
const n = [...document.querySelectorAll('.vue-flow__node')].find(x=>!window.__mag._before.has(x.dataset.id));
```

### Model + settings

Click the model button (`Auto` on a fresh space) with the 5-event mouse sequence, then the option.
Model names as they appear in the picker: **`GPT 2`** (= GPT Image 2), `GPT 1.5`, `GPT 1.5 - High`,
`Google Nano Banana 2` / `Pro` / `2 Lite`, `Seedream 5 Pro` / `4.5` / `4 4K`, `Flux.2 Max` / `Pro` /
`Klein`, `Google Imagen 4 Ultra`, `MAI Image 2.5`.

**Aspect ratio: pick `Auto`.** It inherits the reference image's aspect, which is what you want for
i2i — it removes all per-node ratio fiddling when the sources have mixed shapes.

**Quality resets to `Medium` on new nodes even when model and ratio inherit.** Check the settings
row on every node and bump to `High` if you want it:

```js
[...node.querySelectorAll('button')].map(b => b.textContent.trim())  // → ['GPT 2','auto','1K','High']
```

**The ratio dropdown's items are not reachable by text query** (`Auto`, `1:1`, `2:3`… returned
nothing from `querySelectorAll` text matching). The quality menu (`Low`/`Medium`/`High`) *is*.
When a menu resists text lookup: screenshot, read the coordinates, then
`document.elementFromPoint(x, y)` + the 5-event sequence.

### Node placement — do this BEFORE the drags

Every new Image Generator lands at canvas centre, on top of whatever is already there, and a node
sitting over a handle makes `browser_drag` fail with *"subtree intercepts pointer events"*. Move the
new node into clear space first (synthetic pointer drag from near its top edge — see
`references/de-overlap.md` in the video skill).

Gotcha: `getBoundingClientRect()` read in the *same* evaluate as the drag returns the **pre-move**
rect. Vue hasn't re-rendered. Re-read the position in the next evaluate before concluding the move
failed.

### Running the node

`window.__mag.run(id)` throws `Cannot read properties of undefined` when the node's buttons haven't
rendered — **the control row only exists while the node is selected or hovered**. Click the node
centre first:

```js
const n = document.querySelector(`[data-id="${id}"]`), r = n.getBoundingClientRect();
const x = r.x + r.width/2, y = r.y + r.height/2;
const el = document.elementFromPoint(x, y);
const o = {bubbles:true, cancelable:true, clientX:x, clientY:y, view:window, button:0};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => el.dispatchEvent(new MouseEvent(t, o)));
// then, next evaluate:
window.__mag.run(id);
```

A running node reads `Generating image...` + a countdown; a finished one reads `932 × 1688`.
GPT Image 2 at 1K/High runs ~2 min per image, in parallel across nodes.

## Downloading the results

Grab the `<img>` src from each finished node and **strip `&preview=true`** — with the flag you get
an 800 px-longest-side proxy, without it the full render:

```js
[...document.querySelectorAll('.vue-flow__node')]
  .filter(n => /Image Generator #\d/.test(n.textContent))
  .map(n => ({label: n.textContent.match(/Image Generator #\d+/)[0],
              src: [...n.querySelectorAll('img')].map(i=>i.src).filter(s=>s.startsWith('http'))[0]}))
```

The first `img` is the result; any others are the reference thumbnails (`&w=128`). Then `curl -sL`
each token URL to `output/<topic>/`. Tokens are time-limited — download in the same session.

## Prompt shape

Unlike i2v, long prompts are fine here and detail helps. A working three-part shape:

1. **Preserve** — name every trait that must survive: silhouette, proportions, pose, expression,
   colour layout. i2i models drift on all of these.
2. **Transform** — the actual ask (render style, lighting, material).
3. **Reference the other inputs positionally** — "the microtexture from the second reference photo".

Close with the framing/background constraint (`clean plain white background, full body in frame, no text`).

## Known gotchas

- On the project page the new-item button is labelled **`Add`**, not `Create`.
- Edges land silently or not at all — always verify:
  `[...document.querySelectorAll('.vue-flow__edge')].map(e=>e.getAttribute('aria-label'))`.
  A missing edge just needs the same `browser_drag` re-run.
- A node that is still *generating* also intercepts pointer events for anything beneath it. Move it,
  don't wait it out.
- Everything else — stale Playwright sessions, `.click()` not opening dropdowns, wheel events being
  ignored — is identical to the video skill's gotcha list.
