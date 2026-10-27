---
name: magnific-image-to-video
description: Bulk-animate a folder of local images by uploading them into a Magnific Space and wiring each one into a Kling (or other) Video Generator node with a per-image prompt, then kicking off generation in parallel. Trigger this skill whenever the user supplies a Magnific Space URL (`magnific.com/app/spaces/<uuid>`) together with images and any of: "animate these", "make videos from these images", "image to video", "run through Kling / Veo / Sora / Hailuo", "generate motion", "wire these to a video gen node", "create video clips from this folder", "i2v" — even if they don't name Kling or Magnific explicitly. Also use this when the user has just uploaded images to a Magnific Space (perhaps via the magnific-bulk-upload skill) and now wants every image pushed through a video model with a matching prompt. Default model is Kling 2.5 but any model in the Magnific picker (Veo 2/3/3.1, Sora 2, Hailuo, Wan, Seedance, PixVerse, Runway, etc.) works the same way. Also use it when the image should be the END frame rather than the start — "draw it on", "build up to this", "use the image as last frame", "reveal", or any request naming Kling 2.6. Use this skill instead of magnific-bulk-upload whenever the request goes beyond "just put the images on the canvas".
---

# magnific-image-to-video

Drives the Magnific Spaces canvas (Vue Flow at `magnific.com/app/spaces/<id>`) to:

1. Upload a batch of local images as Creation nodes.
2. For each image: add a Video Generator node, set a per-scene prompt, connect the image's output to the video gen's `first-frame` input, and start generation.

`magnific-bulk-upload` is the lower-level sibling — use it only when the user wants images on the canvas with **no** animation step. If the request mentions video, motion, animation, Kling, Veo, etc., use this skill instead.

**Conditional paths live in `references/` — read the file only when that path is hit:**

- User asks for a **new/fresh Space** → [references/create-space.md](references/create-space.md)
- The artwork should be the **last** frame — a draw-on, build-up or reveal that lands on the image, or the user names **Kling 2.6** → [references/kling-26-tail.md](references/kling-26-tail.md)
- **Re-running a completed** Video Generator with a new prompt → [references/rerun-node.md](references/rerun-node.md)
- **Downloading the finished MP4s** to disk → [references/download-mp4s.md](references/download-mp4s.md)
- `browser_drag` errors **"subtree intercepts pointer events"** (stacked nodes) → [references/de-overlap.md](references/de-overlap.md)

## Prerequisites

Same Chrome-via-CDP attach as the rest of this project (see project `CLAUDE.md` and `magnific-bulk-upload`). The clean Chrome at `$CDP_USER_DATA_DIR` (from `config.env`) must already be logged into Magnific. Verify by `curl -s http://127.0.0.1:${CDP_PORT:-9222}/json/version` — if Chrome isn't on CDP, ask the user to run `bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh` first.

> **HARD RULE: MAGNIFIC = `$MAGNIFIC_PROFILE` from `config.env`. NEVER the ChatGPT profile
> or any other.** Before the first Magnific action, open your tab on
> `chrome://version/` and read `#profile_path`. It must end in `/$MAGNIFIC_PROFILE`. If it doesn't,
> close that tab and do not touch magnific.com. Ask the user to click once in a window of that
> profile, or open one (step 1b.2 of background-tab.md), then retry.

Work in your own **background tab**, not a new window (user, 2026-10-02). See
"1b. Get the right profile" and the profile gate in
[../gpt-image-web-ui/references/background-tab.md](../gpt-image-web-ui/references/background-tab.md).
**Never quit Chrome or `Browser.close`** to switch profiles — that closes every
profile's windows, the user's included. Close only the tabs you opened.

If `magnific.com/app` bounces to the marketing home page, you are on the wrong
profile — switch to `$MAGNIFIC_PROFILE` rather than assuming the session expired.


Image files **must live inside the project directory**. Playwright MCP rejects uploads from `/tmp` or other paths outside its allowed roots.

**If a previous Playwright MCP session went stale**, your first `mcp__playwright__browser_navigate` after a gap may error with `Target page, context or browser has been closed`. Just retry the same call once — the second attempt re-attaches and works. Don't escalate this to the user as a Chrome-down problem unless the second attempt also fails.

## What you need from the user before starting

- Magnific Space URL — *or* an instruction to create a new one ([references/create-space.md](references/create-space.md); don't ask, just make one).
- Ordered list of local image paths (or a folder).
- A prompt per image, **or** enough context to author one (see "Authoring prompts" below).
- The model, if anything other than Kling 2.5.
- The aspect ratio, if anything other than the model's default (Kling 2.5 defaults to 16:9 on a fresh space; 9:16 portrait is a very common ask for social-media memes).

## Authoring prompts when the user didn't supply them

### Source order — try these in order, stop at the first that works

1. **The user's brief, if they gave one** — pasted text, a Google Doc/Slide link, a CSV. If the brief is a *Google Slides/Docs* URL, the deck may be huge: use `mcp__claude_ai_Google_Drive__read_file_content` and if the result exceeds context, spawn a subagent with `jq`/python to extract just the relevant slide/section. (Don't try to inline-read a 50k-char dump.)
2. **The project's canonical character bible**, if one exists. Before authoring a fresh anchor from the image, check the project landing page (`magnific.com/app/projects/<uuid>`) — existing Assets often have a verbatim character description in their prompts (e.g. `(Spark, small pink owl-like OOTN mascot, two red feather tufts on head, big black eyes, fluffy round pink body, tiny yellow beak and feet)`). Lifting that verbatim keeps the character continuous with the rest of the user's pipeline.
3. **Filename keywords** — if filenames encode scene actions (`scene1-lookup`, `scene2-meteor`, `scene3-flee`, `scene4-wakeup`), peek at **one** image with `Read` to lock down the character description, then author short motion prompts for the rest from the filename keyword. Don't read every image — one is enough to learn the character.
4. **All five images blind** — last resort if filenames are opaque.

### How to shape the prompt

**Restate the character in every single prompt.** Kling, Veo, and similar i2v models re-roll character details per generation if you don't anchor them. A good per-prompt character anchor is one parenthetical clause: model + color + 2–3 distinguishing features + clothing.

Good anchor: `"(little blue baby chick, fluffy round body, red curly hair tuft, big eyes, small orange beak, yellow striped shirt)"`

Then the action half of the prompt is one sentence: subject motion, environment motion, camera move.

Aim for 1–3 sentences total per prompt. Long prompts hurt motion coherence on most i2v models.

## Fast path for big batches (verified 2026-10-01, 41 clips)

- **Drive the loop with `browser_run_code_unsafe`, ~7 clips per call.** Inside it: real
  `locator.click()` on the `+`, an evaluate that adds the Video Generator / clicks its
  `p` placeholder to mount the tiptap editor / inserts the prompt / zoom-to-fit, then
  `locator.dragTo()` image `output` → `first-frame`, then an evaluate that verifies the
  edge and clicks `[data-cy="workflow-run-icon-button"]`. One call replaces ~5 per clip.
  Don't `bringToFront()` — it steals the user's focus (run in the background tab from step 1).
- **Never open a file chooser inside `run_code`.** The MCP layer captures it as modal
  state, the call returns early, but the script **keeps running in the background** and
  races your next script — duplicate uploads, two loops adding nodes at once. Open the
  chooser at the end of one run_code without awaiting it, fill it with
  `browser_file_upload`, then start the loop in a fresh run_code.
- **Past ~20 nodes zoom-to-fit drops into LOD and handles get `.spaces-handle-lod`
  (visibility:hidden)**, so drags time out. The step-4d-bis CSS loses to it; this wins:
  `html body .vue-flow .vue-flow__node .vue-flow__handle, html body .vue-flow .vue-flow__handle.spaces-handle-lod { visibility: visible !important; opacity: 1 !important; pointer-events: all !important; }`
- **Status + harvest from the API, not the canvas.** `GET /app/api/spaces/<space-id>/creations`
  (paginated: `links.next`), fetched in-page with credentials. Each video creation has
  `status`, `metadata.prompt`, `metadata.keyframes.start.url` (contains the source file
  name → which panel), and `metadata.url` (the mp4, public pre-signed — curl it). No
  hovering, no LOD, no virtualised nodes. A canvas node that says "in queue" but never
  shows up here did not really submit — re-run it.
- **Check every harvested clip for doubled-frame stutter.** Some Kling 2.5 outputs repeat
  every other frame (a ~12 fps look inside a 24 fps file) — users call it "laggy". Frame-diff
  alternates big/small; a frame-diff ratio check flags it (ratio > 2;
  smooth clips ≈ 1.0). 4 of 42 had it (2026-10-01). Fix without regenerating: keep one frame
  of each pair, then `minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1`;
  look at the synthesized frames for warping before swapping it in.
- **Keep Kling prompts under ~1000 characters.** A 1027-char prompt left the node with no
  run button and no error — the click silently did nothing (2026-10-01). 897 chars ran.
- New page per ~14 clips keeps the canvas responsive; the injected `window.__mag` helpers
  survive page switches (SPA).

## The flow

Optional: for multi-scene runs, inject [scripts/magnific-helpers.js](scripts/magnific-helpers.js) once via `browser_evaluate` (Read the file, paste its contents). It defines `window.__mag.{openPlus, clickMenu, setPrompt, zoomFit, run, newestVgId}` so each later evaluate is a one-liner. DOM-mutation calls still need separate evaluate ticks for React to re-render.

### 1. Open the space — in YOUR OWN BACKGROUND TAB (Magnific profile gate first)

**Run fully in the background.** Follow
[../gpt-image-web-ui/references/background-tab.md](../gpt-image-web-ui/references/background-tab.md)
with start URL `chrome://version/`. Pass the `$MAGNIFIC_PROFILE` gate, then `goto` `<space url>?page=<page id>`.
It opens a CDP background tab (no new window), keeps it rendering with focus emulation,
no-ops `bringToFront` on that page, then does one `browser_tabs select`. **Never
`browser_tabs new`, and never `select` any other tab.** Both run `bringToFront`,
which pulls Chrome to the front and switches the user's tab (verified 2026-10-02).

Other agents and the user share this Chrome. A second session driving the same
tab silently navigates it back to *its* page between your calls, and you then
read `not mounted` for every node, re-run work on the wrong page, or click a
control belonging to someone else's node (confirmed 2026-09-13). Own tab =
your page id stays put. If a later call reports a different URL as `(current)`,
your tab was closed and MCP fell back to the user's tab. Stop and redo
step 1. Don't re-navigate the tab you're now on, because it isn't yours.

**Clicks time out? Check visibility, then bail to a new Space.**

`browser_click` timing out with *"waiting for element to be visible, enabled
and stable"* has two causes:

1. **Your page is hidden.** A background tab stops rendering unless focus
   emulation is on. Check `document.visibilityState`. If it reports `hidden`, re-run
   `Emulation.setFocusEmulationEnabled {enabled:true}` + `Page.setWebLifecycleState
   {state:"active"}` on your page (background-tab.md step 1). Never re-front a tab:
   re-fronting is what stole the user's focus.

2. **The page itself is wedged.** If re-fronting doesn't help — clicks still
   time out, the add palette refuses to open, or console errors are piling up —
   **stop retrying and create a fresh Space**
   ([references/create-space.md](references/create-space.md)), then do the run
   there. A new Space is seconds of work and always clean; a wedged board can
   eat ten failed calls in a row. Don't try a new *page* in the same Space
   first — that shares the wedged app state. Go straight to a new Space.

   Remember a fresh Space resets the model to `Auto` and the ratio to `16:9`, so
   step 4b applies again on its first Video Generator.

Don't worry about the empty-state overlay — you'll bypass it entirely by going through the toolbar `+`, not the empty-state buttons. The empty-state "Media" tile opens the History/Uploads panel which then needs an extra "Add" click; the toolbar `+` → Media → Upload opens the OS file chooser directly.

### 2. Upload every image in one batch

Open the toolbar `+` menu with a **real Playwright click**, not JS:

```
mcp__playwright__browser_click → [data-cy="board-main-toolbar-add-button"]
```

Newer builds replaced the old menu with a searchable palette (ACTIONS, then
NODES: Image Generator, Video Generator, Assistant, Text, …), with **Upload** at
the top. Either way the item is one click away, but the palette **only opens on
a real click** — `.click()` from `browser_evaluate` does nothing, and each extra
click toggles it shut again, so click once and query once.

Then click the "Upload" row. `text=Upload` usually resolves; when it doesn't
(rows render as spans inside non-clickable wrappers), tag the clickable ancestor
first and click that id:

```js
const el = [...document.querySelectorAll('*')].find(e =>
  e.children.length === 0 && e.getBoundingClientRect().width > 0 &&
  e.getBoundingClientRect().x < 420 && e.textContent?.trim() === 'Upload');
let c = el;
for (let i = 0; i < 6; i++) { c = c.parentElement; if (getComputedStyle(c).cursor === 'pointer' || c.tagName === 'BUTTON') break; }
c.id = 'mag-item';   // then: browser_click → #mag-item
```

That opens the OS file chooser. Pass all paths in **one** `mcp__playwright__browser_file_upload` call — Magnific accepts multi-select and creates one node per file. Then wait 6–10 seconds for Magnific to finish ingesting and place the nodes on the canvas.

### 3. Discover the new image-node IDs

After the upload, each new image becomes a Vue Flow node with a `data-id` (UUID) and text containing the original filename (e.g. `scene1-lookup-cleanReplace941...`). Capture them once — you'll plug these into the connection drags later.

```js
const nodes = Array.from(document.querySelectorAll('.vue-flow__node'));
const newOnes = nodes
  .filter(n => /scene\d-(lookup|meteor|flee|wakeup)/.test(n.textContent))  // or your own filename pattern
  .map(n => ({id: n.dataset.id, label: n.textContent.match(/scene\d-[\w-]+/)?.[0]}));
```

Note: if the same files were uploaded earlier in the space, Magnific re-uses the original Creation IDs and labels them `Creation #N` instead of by filename. Match either way.

### 4. For each image, add a Video Generator → prompt → connect → run

The Video Generator node, up front:

- **Model AND aspect ratio are both sticky per Magnific tab.** Whatever you select on the first Video Generator becomes the default for every subsequent one in the same browser session. On a *fresh* space the defaults are `Auto` model + `16:9` aspect. Override both on node #1 only; verify the strings (e.g. `Kling 2.5` and `9:16`) on node #2's settings panel before assuming inheritance worked.
- **Handle IDs** (the `data-handleid` attribute on each port): inputs on the left are `prompt`, `first-frame`; outputs on the right are `start-frame`, `end-frame`, `output`, `audio-output`. You want image `output` → video gen `first-frame`. Kling 2.6 adds a `last-frame` input for tail-driven motion — [references/kling-26-tail.md](references/kling-26-tail.md).
- **Handles may be CSS-hidden until hover** on some builds — `browser_drag` then times out with "not visible and stable". The CSS override in step 4d-bis is idempotent and cheap; inject it once at the top of your loop.
- **Prompt area** is a `contenteditable="true"` div. `document.execCommand('insertText', ...)` works after a `selectAll`.
- **Run / submit / regenerate identification.** First submission: the **last enabled** `<button>` in the node. After the node has produced at least one clip, the rerun button is the `#cdn-reimagine` SVG, hover-gated — see [references/rerun-node.md](references/rerun-node.md).

#### 4a. Add the Video Generator node

Open the `+` menu (same rail-button JS as step 2), then click the "Video Generator" menu item (the one under Basics — there are duplicates further down the menu, but the first one is fine):

```js
const items = Array.from(document.querySelectorAll('div'))
  .filter(d => d.textContent?.trim() === 'Video Generator' && d.children.length === 0);
items[0].closest('[class*="cursor-pointer"]')?.click();
```

Then capture the newest Video Generator's UUID:

```js
const vidGens = Array.from(document.querySelectorAll('.vue-flow__node'))
  .filter(n => /Video Generator #\d/.test(n.textContent));
const newest = vidGens[vidGens.length - 1];
// newest.dataset.id is the id you'll need for the drag and the submit
```

#### 4b. (First node only) set the model and the aspect ratio

Both are sticky for the rest of the session — set on Video Generator #1, everything after inherits. Skip 4b entirely on nodes #2 onwards.

**Model:** click the model button (text "Auto" on a fresh space, or the previously-used model name) inside the node; the picker dialog opens; click "Kling 2.5" (or whatever the user asked for). **Aspect ratio:** click the `16:9` button, then the desired option (`9:16`, `1:1`, …). Magnific's dropdowns ignore a bare `.click()` — use the 5-event mouse sequence for both the button and the menu item:

```js
// Reusable helper for both model and aspect ratio. Pass any button reference.
const fireMouseSeq = (el) => {
  const r = el.getBoundingClientRect();
  const opts = {bubbles: true, cancelable: true, clientX: r.x + r.width/2, clientY: r.y + r.height/2, view: window, button: 0};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => el.dispatchEvent(new MouseEvent(t, opts)));
};
// Open the dropdown (Auto button or 16:9 button) — call inside the target node:
const node = document.querySelector('[data-id="<vg-id>"]');
fireMouseSeq(Array.from(node.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Auto'));
// Then in a second evaluate, click the option:
const target = [...document.querySelectorAll('*')].find(el => el.children.length === 0 && el.textContent?.trim() === 'Kling 2.5');
let clickable = target;
for (let i = 0; i < 5; i++) { clickable = clickable.parentElement; if (getComputedStyle(clickable).cursor === 'pointer' || clickable.tagName === 'BUTTON') break; }
fireMouseSeq(clickable);
```

After this, every subsequent Video Generator's panel shows e.g. `Kling 2.5 9:16 5s 720p` without touching the picker.

#### 4c. Set the prompt

```js
const editable = newest.querySelector('[contenteditable="true"]');
editable.focus();
document.execCommand('selectAll', false);
document.execCommand('insertText', false, '<your prompt>');
```

#### 4d. Make BOTH endpoints visible before dragging

The single most failure-prone step. `browser_drag` errors with **"element is outside of the viewport"** if either the image-node output handle or the video-gen `first-frame` input handle is off-screen. Newly added Video Generators always land at canvas center, but existing image nodes drift further out as the graph grows.

The fix is **Zoom to fit** via the bottom-right zoom-% dropdown. Approaches to skip: ❌ pressing `D` (swallowed while a contenteditable is focused), ❌ synthetic `WheelEvent`s (ignored), ❌ synthetic pointer-drags to pan (unpredictable).

Blur the active editable, click the canvas pane once, then synthesise a full mouse-event sequence on the zoom-% button — a bare `.click()` **doesn't open the dropdown** (Magnific listens for `pointerdown`/`mousedown`):

```js
// Defocus + open zoom % dropdown
document.activeElement?.blur();
const pane = document.querySelector('.vue-flow__pane');
const pr = pane.getBoundingClientRect();
pane.dispatchEvent(new MouseEvent('click', {bubbles: true, clientX: pr.x + 200, clientY: pr.y + pr.height - 100}));

const zoomBtn = Array.from(document.querySelectorAll('button')).find(b => /^\d+%$/.test(b.textContent?.trim() || ''));
const br = zoomBtn.getBoundingClientRect();
const opts = {bubbles: true, cancelable: true, clientX: br.x + br.width/2, clientY: br.y + br.height/2, view: window, button: 0};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => zoomBtn.dispatchEvent(new MouseEvent(t, opts)));
```

Then click the "Zoom to fit" item with the same mouse-event sequence (a separate `browser_evaluate` — the menu animates in):

```js
const target = [...document.querySelectorAll('*')]
  .find(el => el.children.length === 0 && el.textContent?.trim() === 'Zoom to fit');
let clickable = target;
for (let i = 0; i < 5; i++) {
  clickable = clickable.parentElement;
  const cs = getComputedStyle(clickable);
  if (cs.cursor === 'pointer' || clickable.tagName === 'BUTTON') break;
}
const r = clickable.getBoundingClientRect();
const opts = {bubbles: true, cancelable: true, clientX: r.x + r.width/2, clientY: r.y + r.height/2, view: window, button: 0};
['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => clickable.dispatchEvent(new MouseEvent(t, opts)));
```

After this, every node in the graph is visible at the new scale, including both ports you're about to drag.

#### 4d-bis. CSS handle-visibility override — cheap safety net, inject once

On builds where handles are CSS-hidden until hover, `browser_drag` times out with `element is not visible and stable`. The override is idempotent and has no downside on builds that don't need it:

```js
if (!document.getElementById('force-handles-visible')) {
  const s = document.createElement('style');
  s.id = 'force-handles-visible';
  s.textContent = `.vue-flow__handle { visibility: visible !important; pointer-events: all !important; opacity: 1 !important; }`;
  document.head.appendChild(s);
}
```

(The other conditional fix — de-overlapping stacked nodes — is only needed if the drag errors with "subtree intercepts pointer events"; see [references/de-overlap.md](references/de-overlap.md). Don't pre-shuffle.)

#### 4e. Drag the connection

```
mcp__playwright__browser_drag
  startTarget: [data-id="<image-node-id>"] [data-handleid="output"]
  endTarget:   [data-id="<video-gen-id>"] [data-handleid="first-frame"]
```

After a successful drag, verify an edge appeared (Vue Flow doesn't error on a no-op drop — you have to check):

```js
const edges = Array.from(document.querySelectorAll('.vue-flow__edge'))
  .map(e => e.getAttribute('aria-label') || '')
  .filter(l => l.includes('<image-node-id-short>') && l.includes('<video-gen-id-short>'));
// edges.length === 1 means the connection landed
```

Common failure modes:
- **"outside the viewport"** → you skipped Zoom-to-fit (step 4d).
- **"element is not visible and stable"** → you skipped the CSS handle-show injection (step 4d-bis).
- **"subtree intercepts pointer events"** → stacked nodes; [references/de-overlap.md](references/de-overlap.md).
- **Drag completes silently, no edge appears** → synthetic-only events sometimes don't trigger Vue Flow's connection state machine. Re-run `mcp__playwright__browser_drag` (it uses Playwright's real pointer dispatch) rather than JS evaluate.

#### 4f. Click the run button and verify the submit actually fired

**Run within ~1 second of setting the prompt.** The `insertText` call lands the
whole prompt at once, so the node is ready straight away. Don't pad the gap
between setting the prompt and clicking run with snapshots, status reads or
waits — go straight from the prompt evaluate to the run click.

For a **first** submission on a freshly created Video Generator the run button is the last enabled `<button>` in the node:

```js
const node = document.querySelector('[data-id="<video-gen-id>"]');
const buttons = Array.from(node.querySelectorAll('button')).filter(b => !b.disabled);
buttons[buttons.length - 1].click();
```

The node should switch to "Your generation is in queue, it will start soon..." with a colour-cycling border. **Verify before moving on** — if you query the node text immediately after `.click()` you'll still see the raw prompt because React hasn't re-rendered yet. Either:

- Wait ~2 seconds, then check the node's text contains `queue` or `Generating` or `\\d+ × \\d+`. If it still shows the prompt text, the submit silently failed — usually the connection didn't take. Inspect, re-connect, re-click.
- Or just proceed and do the sanity check (step 5) for all nodes at the end.

Don't poll continuously — Magnific runs submissions in parallel and you've already submitted them. Move straight on to the next image.

### 5. Sanity check at the end

Enumerate every Video Generator and confirm each shows either a queue/duration string or a `WxH 00:0N` completion stamp:

```js
Array.from(document.querySelectorAll('.vue-flow__node'))
  .filter(n => /Video Generator #\d/.test(n.textContent))
  .map(n => ({label: n.textContent.match(/Video Generator #\d+/)?.[0], status: n.textContent.slice(20, 80)}));
```

If any node still shows the default settings panel (`x1 Kling 2.5 16:9 5s 720p`) with no status string, the submit silently failed — usually because the connection didn't take or the prompt is empty. Re-check that node and re-click submit.

Save a verification screenshot to `mcp-screenshots/magnific-<topic>-final.png` per the project's screenshot convention.

## Stopping condition

Stop after every Video Generator is queued or completed. Tell the user:
- How many clips were submitted.
- Roughly when the last one finishes (Kling 2.5 takes ~3–4 min per 5-second clip; submissions queue serially even though the API submission is parallel, so for N clips estimate `N × ~75s` worst case before the last one starts).
- That they can come back to the Magnific tab to grab the .mp4 outputs once each clip's status flips to its duration stamp.

Do NOT block waiting for all generations to finish — they're async and the user can monitor in the browser tab. If the user later asks to pull the clips to disk, read [references/download-mp4s.md](references/download-mp4s.md).

## Known gotchas

- **"Credits will be used" confirm dialog (seen 2026-10-02).** For models outside Unlimited mode (e.g. MiniMax H3 Max Turbo), Run opens a modal *"Credits will be used … will cost N credits"* with **Cancel / Use credits**. Until **Use credits** is clicked nothing is submitted: no API POST, no error, the node just keeps its prompt. A Run click on a tiny zoomed-out node can also land without opening it. After clicking Run, check for `getByRole('button',{name:'Use credits'})` and click it (the user has asked for the run, so the spend is authorised). Leave "Don't show again" unticked. Then confirm the job in `/creations`.

- **Empty-state path is a trap.** On a fresh space, the "Start from scratch" overlay's "Media" tile opens the History/Uploads panel which requires an extra "Add" click. Always go via the toolbar `+` → Upload.
- **The add palette ignores scripted clicks and toggles on every real one.** Open it with one `browser_click` on `[data-cy="board-main-toolbar-add-button"]`, then read it once. A second click closes it, which reads as "the menu never opened".
- **A crowded canvas hides node text.** Past ~40 nodes, or below ~15% zoom, Magnific renders a level-of-detail version and `node.textContent` comes back empty, so status checks and filename matching silently fail. Identify nodes by their `img` src filename instead, or zoom in first. When a board gets this full, start a **new page** (`[data-cy="pages-selector-toggle"]` → `[data-cy="pages-create-btn"]`) and work there; it is one click and far cheaper than fighting the viewport.
- **A node's `<video>` only mounts on hover.** Completed nodes show a poster (`start_frame.jpg`) and no `<video>` until a pointerover lands on the node's `img`. Dispatch `pointerover/pointerenter/mouseover/mouseenter/mousemove`, wait ~1.5 s, then read `video.src`. Zoom to fit first or the node is still in level-of-detail and never mounts.
- **Prefer `[data-cy]` selectors over positional guesses.** This build labels the useful controls: `workflow-run-icon-button`, `dismiss-error`, `control-settings-button`, `model-spotlight-video-trigger`, `node-control-selector-aspectRatio`, `result-card`, `input-handle-*`, `output-handle-*`.
- **`D` keyboard shortcut doesn't fire** while the prompt's contenteditable has focus. Blur first; better still, use the zoom-% dropdown — it's idempotent and predictable.
- **Bare `.click()` on dropdown buttons doesn't open the menu.** Magnific listens for `pointerdown`/`mousedown` (not `click`) to open the zoom-%, model picker, aspect-ratio picker, and project Create popover. Use the 5-event sequence for all of them.
- **Wheel events from `dispatchEvent` are ignored.** Don't try synthetic zoom via wheels.
- **`browser_drag` outside-viewport error means you skipped Zoom to fit.** Don't try to "just retry" — fix the viewport first.
- **Model AND aspect ratio are both sticky per session.** New Video Generators inherit whatever you last set. On a *fresh* space the defaults are `Auto` + `16:9`, so don't assume Kling 2.5 / 9:16 — explicitly verify the badge.
- **A shared tab gets yanked out from under you.** If node lookups suddenly return `not mounted`, or the `(current)` URL in a tool result is not your page id, your background window is gone and MCP fell back to someone else's tab. Redo step 1 (new background window). Don't re-navigate or `select` the tab you landed on.
- **Every click times out with "visible, enabled and stable".** Your page is hidden (a background tab, or the user minimised your window). Check `document.visibilityState`. If it reports `hidden`, open a new background window (step 1); never re-front with `select`/`bringToFront`. If it is `visible` and clicks still time out, the board is wedged: make a fresh Space and continue there rather than retrying.
- **Stale Playwright session.** After a gap, the first `browser_navigate` may error with `Target page, context or browser has been closed`. Retry the same call once before assuming Chrome died.
- **Submit "fired" but text still shows the prompt** — React hasn't re-rendered yet. Wait ~2 seconds, re-query. If the queue/Generating string still hasn't appeared, the click missed (often because the connection didn't take). Re-check edges, re-click submit.
- **Re-uploaded duplicate filenames get a new Creation ID, not the old one.** Always re-discover IDs after every upload — don't trust IDs from a previous run.
- **The run button is the *last enabled* button in the node**, not a specific aria-label or index. **Only valid for the first submission** — after the node has a result, use the `#cdn-reimagine` match ([references/rerun-node.md](references/rerun-node.md)).
- **"subtree intercepts pointer events" = stacked nodes** — [references/de-overlap.md](references/de-overlap.md).
- **Vue Flow node dragging needs synthetic pointer + mouse events on `document.elementFromPoint(start)`** — Playwright's `dragTo` on the node body alone won't move the node, only nudges the canvas pan.
- **Reading a completed node's `video.src` auto-downloads the clip** into `.playwright-mcp/` — a feature for the download flow ([references/download-mp4s.md](references/download-mp4s.md)), a surprise otherwise.
- **"Newest video generator" via positional lookup is fragile.** If anything else creates a node mid-loop (autosave, another agent, the user clicking), `vidGens[length-1]` may point at the wrong node. For long-running batches, snapshot the set of `data-id`s before adding and diff after.

## When NOT to use this skill

- User just wants images on the canvas with no animation → `magnific-bulk-upload`.
- User wants to restyle, retexture, or run image-to-image edits on Magnific → `magnific-image-to-image` (Image Generator node; same canvas mechanics, documented deltas).
- User *only* wants to download already-generated videos → [references/download-mp4s.md](references/download-mp4s.md) directly.
