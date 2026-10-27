---
name: gpt-image-web-ui
description: Drive the ChatGPT web UI via Playwright MCP to generate images, text-to-image (T2I) or image-to-image (I2I) from reference images in the project's asset/ folder. If the ask is blank, ask T2I or I2I, then where the reference is (copied to asset/<project>/), then the context for the prompt. Send a block-brief prompt, wait for the generated image, save it to output/. Use this skill whenever the user wants images made through the ChatGPT website (not the OpenAI API) — "make an image", "make a version of this picture waving", "upload this image and ask ChatGPT for a variation", "t2i", "i2i" — or references the poor-man-studio project, even if they don't explicitly name this skill. Images are made in the ChatGPT web UI only; the one fallback is Magnific (magnific-image-to-image), never an API or another service.
---

# gpt-image-web-ui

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

Bulk image generation through the ChatGPT web UI, text-to-image or from reference images in `asset/` (or a scene list). Upload reference (I2I only) → send block-brief prompt → poll for completion → save the resulting PNG to disk. This file documents only the flow that has been verified working in this project. Older trial paths are gone — don't reintroduce them.

## When this fits

Use when:
- The user wants images from ChatGPT: from a text brief (T2I) or from reference images (I2I).
- The user wants the ChatGPT **web UI** specifically (Plus account, not the OpenAI API).

## One-time setup — verify before the first image

0. **Account config — ask the user on first use.** If `config.env` is missing from the
   project root, copy [config.example.env](../../../config.example.env) to `config.env` and ask the
   user, one question at a time, for: the Chrome data dir to use for automation
   (`CDP_USER_DATA_DIR`, default `~/chrome-cdp-data`), the profile folder logged into ChatGPT
   (`CHATGPT_PROFILE`), an optional fallback ChatGPT profile, and — only if they'll use those
   skills — the Magnific and Tripo profiles. Write the answers into `config.env`, then
   `source config.env` before every step below. Never hardcode a profile or email in a skill,
   script or reply; read it from `config.env`.
1. **Playwright MCP** attaches to Chrome via CDP at `localhost:9222`.
2. **A logged-in ChatGPT session** in the clean CDP Chrome — see below.

### NEVER clone the user's main Chrome profile

On 2026-05-20, cloning the main Chrome profile + launching a second Chrome rotated Google's OAuth tokens and signed the user out of every Google-tied account. `--disable-sync` does NOT prevent it. Use a fresh empty profile instead.

```bash
bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh   # reads config.env
```

The script is idempotent and **never quits Chrome** — not the user's, not another
agent's. If CDP is already live on :9222 it reuses that instance; otherwise it
launches one more Chrome process alongside everything already open. Fresh
profile at `$CDP_USER_DATA_DIR`; one-time manual ChatGPT login.

### Work in parallel — open a tab, never close a browser

The user and other agents are working in the same Chrome. So:

- **Never** `osascript -e 'quit app "Google Chrome"'`, never `browser_close`,
  never close a tab you didn't open.
- **Don't close your tab when the run finishes. The user reviews it.** Leave the last chat open
  and close it only right before you open your next tab (see "Done with the run" in
  references/background-tab.md).
- **Run fully in the background: open your own background TAB, never a new window** (user, 2026-10-02). Gate the profile first: the tab must report `chrome://version` profile path ending in `/$CHATGPT_PROFILE` for ChatGPT.
  Follow [references/background-tab.md](references/background-tab.md) once at the
  start of the run. It covers a CDP background tab kept rendering with focus emulation, a no-op `bringToFront` on
  that page, and one `browser_tabs select`. **Never `browser_tabs new`, and never
  `select` any other tab.** Both run `bringToFront`, which pulls Chrome to the
  front and switches the user's tab (verified 2026-10-02). After the select,
  every `browser_*` call below drives your tab, with no re-select per action.
- **One tab for the whole run — reuse it, never open a new one per image.** Each
  ChatGPT tab is a heavy React app; a tab per image balloons RAM until the machine
  crawls (user flagged this 2026-09-23). To start a fresh chat, `browser_navigate`
  the tab you already have to `https://chatgpt.com/`; to unwedge one, navigate it
  to the same `/c/<id>`. Both are refreshes of the existing tab, not new tabs.
  If your tab disappears mid-run (closed by the user or the browser), MCP
  falls back to one of the **user's** tabs. Stop and redo the background-tab
  step 1 before any further `browser_*` call. Don't accumulate tabs.
- **Switch profiles without closing anything.** ChatGPT = `$CHATGPT_PROFILE` only;
  Magnific = `$MAGNIFIC_PROFILE` only. Open the needed profile inside the
  running CDP Chrome and open your background tab in it — see
  "1b. Get the right profile" in references/background-tab.md. Never quit Chrome,
  never CDP `Browser.close` (it closes every profile's windows, the user's too);
  close only the tabs you opened.

**Profile order in `$CDP_USER_DATA_DIR`:** prefer `$CHATGPT_PROFILE`; use
`$CHATGPT_FALLBACK_PROFILE` (if set) when the first is logged out or
rate-limited. Map any profile to its account via `$CDP_USER_DATA_DIR/Local State`
→ `profile.info_cache`. Confirm which account your tab is on before generating:
`await (await fetch('/api/auth/session',{credentials:'include'})).json()` →
`user.email` (must match `$CHATGPT_EMAIL` when set).

Verify:

```bash
curl -s http://127.0.0.1:${CDP_PORT:-9222}/json/version | grep Browser
```

Then `browser_navigate` to `https://chatgpt.com/` and snapshot — the user's name should appear in the sidebar. If "Log in" still shows, the one-time sign-in isn't done yet.

## Per-image pipeline (the only flow that works)

Intake → place the reference → new chat → upload (I2I) → prompt → send → poll → download → repeat.

### 1. Intake: T2I or I2I

If the ask already says what to make (and from which image, for I2I), skip the questions it
answers. If the skill was called blank, or the ask leaves these open, ask **one question at a
time**, in this order:

1. **"1. T2I (text-to-image) or 2. I2I (image-to-image)?"**
2. **I2I only: "Where is the reference image?"** Take a path, several paths or a folder.
3. **"What's the context?"** Subject, what happens, style, mood, where it's used. This becomes
   the block-brief prompt in step 5. Anything not given falls back to the project defaults
   (9:16, white daylight). Ask only what's missing for the subject itself; don't quiz the user
   on every block.

### 2. I2I: put the reference in `asset/<project-name>/`

Copy each reference to `asset/<project-name>/<original-filename>` (`mkdir -p` first; don't move
or rename the user's original). `<project-name>` is the project the user named, else a short
kebab-case name from the context; say which one you used. If the file is already under
`asset/`, use it where it is.

The reference **must live inside the project directory**. Playwright MCP rejects uploads from
outside its allowed roots (including `/tmp`). `ls` the copies before uploading. T2I skips this
step and step 4.

### 3. New chat

`browser_navigate` to `https://chatgpt.com/` **in your own background tab** (selected once at run start; see references/background-tab.md). This gives a clean composer with no prior context. (Clicking the sidebar "New chat" link also works but navigation is one call instead of two.)

> **UI changed 2026-10-01** (the "Chat / Work" composer-mode build). The old ids are gone:
> no `#upload-*` ids, no `#prompt-textarea`, no `data-testid="send-button"`. Use the
> selectors below — they key on stable attributes, not React-generated ids:
>
> | What | Selector |
> |---|---|
> | image file input | `input[type=file][accept="image/*"]` |
> | composer | `[contenteditable="true"]` (the ProseMirror) |
> | send button | `main button[aria-label="Send"]` |
>
> | finished image | `main img` with alt matching `/^Generated image/` — alt is now `"Generated image 1"`, **no colon**; done = image loaded (`naturalWidth > 500`) and the turn shows an "Edit" button |
>
> The colon-gated poller in step 7 never fires on this build: it waited out its whole
> budget on an image that had already finished (2026-10-01). Poll with the regex, then
> fetch+base64 **in the same evaluate** (`filename:` param) so wait + download is one call.
>
> If those break too, list them in one call:
> `[...document.querySelectorAll('input[type=file]')].map(i=>i.accept)` and
> `[...document.querySelectorAll('main button')].map(b=>b.getAttribute('aria-label'))`.

### Speed: run in the background, queue every send, then harvest

Playwright drives your own background tab (references/background-tab.md), so the user
keeps working while it runs. Never `bringToFront`, never `browser_tabs new`/`select` another
tab, never take screenshots you don't need.
Per panel the minimum is **4 calls**: `navigate` → `evaluate` (wait for the input,
dismiss "Got it", open the chooser) → `file_upload` → `browser_type` → `evaluate`
(poll until Send is enabled, click, wait for the real `/c/<uuid>`, return it).
Fold the waits into those evaluates; never add a separate snapshot or sleep.

**Send every panel first, harvest after.** Generation takes 1–10 min server-side and
keeps going when you navigate away, so the fastest batch is: send panel 1 → log URL →
navigate → send panel 2 → … → then visit each `/c/<uuid>` and poll/download. Waiting
on each image before sending the next wastes all of that time.

**Don't type with `document.execCommand('insertText')` inside the send evaluate** to save
a call — ProseMirror hasn't committed the text when Send is clicked, so only the
images go out and ChatGPT replies "what would you like me to generate?" (2026-10-01).
`browser_type` (`fill()`) is the reliable path. If it happens anyway, the text is still
in the composer: click Send again in the same chat.

### 4. Attach the reference

1. Open the file chooser with `browser_evaluate` (wait for the input to mount first):
   ```js
   async () => { for (let i=0;i<20;i++){ if (document.querySelector('input[type=file][accept="image/*"]')) break; await new Promise(r=>setTimeout(r,500)); }
     Array.from(document.querySelectorAll('button')).find(x => /got it/i.test(x.innerText||''))?.click();
     document.querySelector('input[type=file][accept="image/*"]').click(); }
   ```
   The result reports `Modal state: [File chooser]`.
2. `mcp__playwright__browser_file_upload` with the absolute path inside the project dir.

Do NOT go through `[data-testid="composer-plus-btn"]` + the menu item — the menu
renders in a portal that the snapshot misses, and a second click toggles it shut.
Same story for real clicks on `#prompt-textarea` and `[data-testid="send-button"]`
when the page is hidden (e.g. a background *tab* without focus emulation, or a minimised window): Playwright
waits forever for "stable". Your focus-emulated background *tab* stays visible, but the evaluate
route below works in both cases, so keep using it.
Use `browser_type` (it uses `fill()`) and click send via `browser_evaluate`
(`document.querySelector('[data-testid="send-button"]').click()`).

### 4b. Several references: one chooser per file, strictly in sequence (verified 2026-10-16)

The image input is **not `multiple`** on the current build: passing two paths to one
`browser_file_upload` fails with *"Non-multiple file input can only accept single file"*.
Attach references **one at a time, each as its own open-chooser → upload pair**:

1. **Start from an empty composer.** Attachments and text are a per-profile *draft* that
   survives navigation to `chatgpt.com/`. Before the first upload, list the chips and remove
   any leftovers:
   `[...document.querySelectorAll('form button')].filter(b=>/^Remove /.test(b.getAttribute('aria-label')||'')).forEach(b=>b.click())`
2. For each file in Image-1, Image-2… order: `browser_evaluate` (wait ~1.5 s, then click the
   input) → **check the result says `Modal state: [File chooser]`** → `browser_file_upload` with
   ONE path. If no chooser modal appeared, do not call upload; re-run the evaluate.
3. **Never fire the chooser/upload calls in parallel in one message.** On 2026-10-16 a batched
   set raced: the first chooser never opened, its upload errored ("no related modal state"),
   and the rest attached as Image 1/2 in the wrong order.
4. Before typing, verify the order by name. The chips read `Remove <filename>`:
   `[...document.querySelectorAll('form button')].map(b=>b.getAttribute('aria-label')).filter(l=>/^Remove /.test(l||''))`
   It must list exactly your files in Image order. ChatGPT may add `(1)` / `(8)` suffixes; that's fine.
5. In the send evaluate, also return the composer's text length and compare it with the prompt.
   A length far above the prompt means another tab's draft leaked in (see Errors). Don't send it.

### 5. Type the prompt

Target the ProseMirror composer directly (`#prompt-textarea` on pre-2026-10-01 builds):

```js
browser_type({ target: '[contenteditable="true"]', text: '<prompt>' })
```

DO NOT use `role=textbox, name="Chat with ChatGPT"` — it resolves to two elements (the hidden `<textarea>` fallback + the visible ProseMirror contenteditable) and Playwright strict mode fails the call.

Prompt structure (GPT Image 2.5). Source of truth:
<https://developers.openai.com/api/docs/guides/image-prompting?model=gpt-image-2.5>
— read that page, not a blog summary, when in doubt. The label vocabulary
below is lifted from OpenAI's own worked examples on it.

The old one-sentence template (`A {subject} in {style} with a {mood} mood.
Notes: ...`) underperforms on 2.5 because it is thin, not because of any one
word: 2.5 rewards a labeled brief where every block carries concrete,
*visible* detail. Same fields, far more said about each.

Write labeled blocks, one per line:

```
<Intended use / medium, one clause>.
Scene: <environment, time of day, what is around the subject>.
Subject: <subject>, <visible identity: wardrobe, colors, materials, proportions>.
Action: <what they are doing, gaze, contact with objects — never "dynamic pose">.
Composition: <shot size + camera angle>, 9:16 vertical, <what sits where in frame>.
Light: bright white daylight ~6000K, no warm/amber cast, <direction + hardness>.
Style: <style field verbatim>.
Mood: <mood field>, expressed as <the visible cues that carry it>.
Constraints: no text or captions baked into the image, no watermarks, no logos, <rest of notes>.
```

Blocks are optional and reorderable — OpenAI's examples also use `Theme:`,
`Concept:`, `Typography:`, `Character Consistency:`. Drop the ones an image
doesn't need. The format is not magic; the density of concrete nouns is.

Rules that carry the accuracy gain:

- **Name the intended use / medium.** "A children's book illustration",
  "a realistic mobile app UI mockup", "premium toy photography" — the use case
  sets the model's mode, and every OpenAI example opens with one.
- **Keep the `mood` word, then cash it out in visible cues.** OpenAI's own
  examples do exactly this (`Mood: Warm, nostalgic, gentle, emotional` sitting
  next to a paragraph of concrete staging). A mood word alone is what fails —
  not the word itself. Earlier versions of this file claimed 2.5 ignores mood
  adjectives; the official guide does not say that and its examples contradict it.
- **Concrete over evocative everywhere.** "full body visible, feet included,
  looking down at the open book" beats "confident dynamic pose".
- **Say "photorealistic" / "real photograph" explicitly** when that's the goal,
  and add anti-polish language — OpenAI's realism example ends "honest and
  unposed... No glamorization, no heavy retouching." For this project's
  stylized work the opposite applies (`feedback_stylized_not_realistic`).
- **Exact text goes in quotes**, position and typography spelled out, with the
  guide's phrasing: `Include ONLY this text (verbatim): "..."` and
  `no extra characters`. Spell unusual names letter-by-letter. Most images here
  want no text at all — keep the `no text baked in` constraint.
- `{style}` still goes in **verbatim** — no trailing "style" word, the user's
  wording often already ends in one (`3d cartoon style`).
- Aspect ratio lives on the Composition line, not in a trailing note. This
  project defaults to **9:16 vertical** (`feedback_gpt_image_aspect_ratio`).
  In the API, edges must be multiples of 16 and the long:short ratio ≤ 3:1 —
  9:16 is fine, anything more extreme is not.

### Reference images: assign a role to every input

2.5 is materially better at reference fidelity, but only when each image is
numbered and given a job. Unlabelled attachments get averaged together.

```
Image 1 is the character reference — copy identity, face, proportions and
wardrobe colors exactly. Image 2 is the style anchor — match its palette,
line weight and room layout. Now generate: <the brief above>.
```

### Edits: state the change AND the preserve list

Every edit prompt has two halves. Omitting the second half is why edits drift.

```
Change only <X>. Keep everything else pixel-identical: identity, facial
features, proportions, camera angle, composition, lighting, palette,
background, and any text already in the image.
```

**Restate the preserve list on every follow-up in the chat.** It does not
carry over; drift is cumulative across iterations. One change per turn — a
follow-up asking for three edits reliably loses one of them.

OpenAI's own caveat, worth taking literally: repeated edits change details you
meant to preserve no matter how you word it. **If a region must come back
pixel-identical, composite the approved edit back over the original in an image
editor instead of trusting the prompt.**

### Proportions: never put a number on the body

Matching figures to each other is an edit like any other — say what to **keep**,
never what to cut. Two phrasings reliably produce stubby figures (verified
2026-09-22 on a 3-up character sheet):

- **A head count.** "about 8 heads tall", "so all three read as 7.6 heads" —
  the model builds to the number, and the number is always shorter than the
  sheet you already have. Asked for 8, got 8.28 / 8.20 / **7.63**.
- **The word "shorten"**, and its twin "scale the head up". "Shorten the legs
  and torso to match" reads as an absolute instruction to remove length from
  everyone; a bigger head is a shorter body said backwards.

Say instead: *"Keep every figure's full standing height and leg length exactly
as in the reference. Change only <X>. All three must share the same eye-line,
shoulder, hip and knee heights."* Dropping the numbers on the retry took the
same sheet from 7.63 to 8.12–8.74 heads with the faces intact.

**Verify by measuring, not by prompting** — `scripts/measure_figure.py <png>`
(in this project) prints heads-tall and W:H per figure and auto-splits a sheet.
Read the measurement; never trust a head count you asked for.

### Relative size between characters (scene edits)

Verified 2026-10-02 on a five-character band frame:

- **Give sizes as landmarks between characters**, never percentages or "N× taller":
  "the sheep's wool reaches the tiger's chin", "the fox's ear tips at the tiger's mouth",
  "the tiger's ear tips level with the moose's eyes". Name one or two characters as the
  **size anchor** ("keep exactly as is") so there's a fixed ruler.
- **Attach the approved scale frame as its own Image N** with the role "use it ONLY for how
  tall each character is relative to the others. Do not copy its framing, setting or poses".
  Otherwise the edit snaps the camera to it.
- **Size edits are all-or-nothing.** Pass 1 overshot (asked ~13% smaller, got ~24%), and
  the "halfway back" follow-up returned **exactly the original sizes**. Don't chase it
  with more prompts. Keep the pass that overshot in the right direction and nudge it
  locally with Pillow: **enlarge** each figure around its feet with a feathered crop.
  Enlarging covers the old figure, so it leaves no ghost; shrinking would. That landed
  every character within ±10% of the reference. Report it as composited, not rendered.
- **"Slim the body to match the sheet" overshoots to skinny.** Chest went 0.29 → 0.19
  of height against a sheet at 0.25. Name the fullness in the same prompt: "slim but not
  skinny, jacket filled out as on the sheet". A one-line follow-up ("change only the width
  of his body…") fixed it.
- **"Head too big" is often "torso too short/wide".** Measure head share of height AND chest
  width ÷ height against the sheet before choosing. Rebuilding the body with ear tips and
  soles pinned ("keep the tips of his ears and the soles of his feet exactly where they
  are") shrinks the head share without any head-size wording, so it passes the no-numbers
  rule.
- Measure on a percent grid normalised to standing height (crop from ear tip to sole and
  draw 5% lines), the same way for the sheet, the approved frame and the result.

### Failure → fix

| Symptom | Fix |
|---|---|
| Character redesigned between scenes | Number the references and re-attach the style anchor; restate the preserve list |
| Background changed when you asked for a subject edit | Add "preserve the background" explicitly; drop any re-interpretation verbs ("reimagine", "elevate") |
| Warm/amber cast | The Light line is missing or buried — put `~6000K, no warm cast` on its own line |
| Wrong aspect ratio | Ratio belongs on the Composition line; follow up "regenerate at 9:16" in the same chat |
| Garbled text | Quote the copy verbatim, give position + typeface, add "no extra characters" |
| Prompt got long and results got worse | Start clean and refine with single-change follow-ups instead of one giant prompt |
| Figures came back short / stubby | You put a number on the body ("8 heads tall") or said "shorten" / "scale the head up". Drop both: "keep the full standing height and leg length, change only X". See "Proportions" above |
| Poller says `generating: true` forever, or the send button never comes back | The page's client state wedged; the chat itself is fine. **Reload `/c/<id>`** — it clears both in seconds. Don't extend the timeout, and harvest already-rendered images by index from the reloaded page |
| Size edit overshot, then "halfway back" snapped to the original | Size edits are all-or-nothing. Keep the overshoot, then enlarge the figures with Pillow around their feet. See "Relative size between characters" |
| Body came back skinny after "match the sheet's build" | Follow up in the same chat: "change only the width of his body… slim but not skinny, filled out as in Image N" |
| "the image we created may violate our content policies" on a body edit | Slimming/reshaping language ("narrower waist and hips", "slimmer thighs") on a photoreal person trips the filter. Drop the before/after framing and the word photoreal: brief it as `Original character design for an animated film, not based on any real person` + `stylized 3D animated character with a slender, athletic build and elegant long proportions`. Passed first retry, 2026-09-22 |

### 6. Send

**Send within ~1 second of typing.** `browser_type` fills the composer in one
shot; the composer is ready immediately. Do not insert waits, extra snapshots or
verification calls between the type and the send — that dead gap adds up over a
batch. Type, then click send as the very next tool call.

One `browser_evaluate` does the whole send — waits for Send to enable (uploads still
settling), clicks, and returns the real chat URL to log:

```js
async () => { for (let i=0;i<40;i++){ const b=document.querySelector('main button[aria-label="Send"]'); if (b && !b.disabled){ b.click(); break; } await new Promise(r=>setTimeout(r,500)); }
  for (let i=0;i<30;i++){ await new Promise(r=>setTimeout(r,1000)); if (/\/c\/[0-9a-f]/.test(location.pathname)) break; }
  return location.href; }
```

(Pre-2026-10-01 builds used `[data-testid="send-button"]`.) If the URL didn't change, click again once; don't loop.

URL change means "send succeeded", not "image ready".

### 7. Wait for completion — inside the page, not in the shell

**Do not wait with shell sleeps.** Foreground `sleep` is blocked in this harness, and
`run_in_background` timers are worse: they don't gate anything (the next tool call
fires immediately), they finish long after the image landed, and every one of them
comes back later as a task notification you have to answer. A 3-image run that way
costs ~20 dead notifications and still polls blind.

Wait **in the page instead**: one `browser_evaluate` that polls the DOM and, once the new
image is done, downloads it **in the same call** (pass `filename: "<name>.json"`, then
decode with step 8's script). Verified 2026-10-02 on the current build:

```js
async () => {
  const CHAT = '<uuid from the send step>';    // guard: never harvest from someone else's tab
  const baseline = <number of generated images before this send: 0 for a new chat, N on follow-ups>;
  const deadline = Date.now() + 110000;        // stay under the MCP call timeout
  while (Date.now() < deadline) {
    if (!location.pathname.includes(CHAT)) return { done: false, wrongTab: location.href };
    const tail = (document.querySelector('main')?.innerText || '').slice(-400);
    const imgs = [...document.querySelectorAll('main img')]
      .filter(i => /^Generated image/.test(i.alt || '') && i.naturalWidth > 500);
    const img = imgs.at(-1);
    if (imgs.length > baseline && img.complete && !/One last tweak|\d+%\n|is responding/.test(tail)) {
      const r = await fetch(img.src, { credentials: 'include' });
      const buf = new Uint8Array(await r.arrayBuffer());
      let bin = ''; for (let i = 0; i < buf.length; i++) bin += String.fromCharCode(buf[i]);
      return { done: true, n: imgs.length, w: img.naturalWidth, h: img.naturalHeight, b64: btoa(bin) };
    }
    await new Promise(r => setTimeout(r, 3000));
  }
  return { done: false, tail: (document.querySelector('main')?.innerText || '').slice(-200) };
}
```

`done: false` → just call it again (≈2 min of real waiting per call, zero notifications).
Check the JSON's `done` before decoding (`jq -r .done x.json`). A not-done result is
also written to the file, and decoding it gives you an empty PNG.

Budget: 60–75 s per image on the default model, but **2–10 minutes when the composer's
thinking level is High**. Expect 2–5 of these calls per image.

**Done means a new image that has finished rendering**, nothing else:
- `alt` is `"Generated image 1"` (**no colon**) on the 2026-10 builds. The old
  `"Generated image:"` colon gate never fires and waits out its whole budget.
- The tail reads **"One last tweak… 99%"** for a while with a full-size image already in
  the DOM. That frame isn't final yet; decoding it gets a pre-final image.
- "ChatGPT is responding" on a follow-up turn: same, keep polling.
- `baseline` matters on follow-ups in the same chat. Without it the poller "finds" the
  previous turn's image instantly.
- Don't gate on `stop-button` or an "Edit" button. Both are unreliable (see below).

### When the page wedges: reload it, don't wait it out

The page's client state gets stuck while the conversation itself is fine. Two
signatures, both verified 2026-09-23:

- `stop-button` never clears, so the poller reports `generating: true` forever — even
  though the new `Generated image:` node is already sitting in the DOM.
- `send-button` never comes back after a turn, so the next prompt can't be sent.

**Reload the chat — `/c/<id>` — and both clear immediately** (composer was back in
under 4 s). Waiting does not: a 12-minute poll budget expired on a chat whose image had
landed minutes earlier. So:

- **Don't gate "done" on the stop-button.** A new, loaded `Generated image` node with no
  "One last tweak / NN% / is responding" in the tail is the reliable signal; the
  stop-button is the unreliable half.
- **On any stall, reload before retrying** — navigate to the same `/c/<id>`, give it
  ~6 s, dismiss the rate-limit modal, then re-check for `send-button`. Make that the
  recovery path rather than a longer timeout.
- **Harvest what already rendered by index** from the reloaded page
  (`imgs[n]` over all `Generated image` nodes) instead of regenerating it. The images
  are server-side; a reload gets them all back.

`size` lets you verify the aspect ratio shipped (e.g. 941×1672 ≈ 9:16). If it came back
wrong, send a follow-up "regenerate at 9:16" in the same chat rather than starting a
new one — cheaper than a fresh attach + prompt cycle.

If you genuinely need a shell-side wait (rare — e.g. pacing sends against the rate
limit), use `Bash(run_in_background)` with an `until` loop that exits on a real
condition, never a fixed `sleep` you then ignore.

### 8. Download the generated image

The image URL on `chatgpt.com/backend-api/estuary/content?...` is auth-gated, so `curl` from a clean shell returns 401. Fetch from inside the page via `browser_evaluate` with `credentials: 'include'`, and use the `filename:` parameter so the large base64 lands in a JSON file instead of dumped into your context.

```js
async () => {
  const img = Array.from(document.querySelectorAll('main img'))
    .filter(i => i.alt?.startsWith('Generated image')).at(-1);
  if (!img) return { error: 'no generated image' };
  const r = await fetch(img.src, { credentials: 'include' });
  const buf = new Uint8Array(await r.arrayBuffer());
  let bin = '';
  for (let i = 0; i < buf.length; i++) bin += String.fromCharCode(buf[i]);
  return { alt: img.alt, contentType: r.headers.get('content-type'), size: buf.length, b64: btoa(bin) };
}
```

**Where the JSON lands:** Playwright MCP writes `filename:` outputs to the **project root** (`<project-dir>/<filename>.json`), NOT into `.playwright-mcp/`. Don't waste a `find` searching the wrong directory.

Decode with the bundled script (it `mkdir -p`s, decodes, sanity-checks with `file`, and removes the JSON):

```bash
bash .claude/skills/gpt-image-web-ui/scripts/decode-generated.sh \
  <project-dir>/<filename>.json \
  <project-dir>/output/<final-name>.png
```

### 8b. Hand the user the PNG path, every time

After **every** image that lands on disk (a new image, a retake, an edit, a follow-up), `ls` the file,
then make its bare absolute path the **first line of your reply**, on its own line, before any
explanation:

```
/absolute/path/to/project/output/scene-01.png
```

- No backticks, quotes, `file://` or markdown link; VS Code's Cmd+click only fires on a plain path.
- Never hand back a relative path, a bare filename, or a folder name followed by bare filenames.
  With several images, give one full path per line.
- The ChatGPT `/c/<id>` chat link is extra. It never replaces the file path.
- Why this is here: on 2026-10-02 the path was buried under an intro sentence and the user had to
  ask "why you dont send me the png path?". The rule was only in CLAUDE.md, not in this skill.

### 9. Next image

`browser_navigate` back to `https://chatgpt.com/` and start at step 4 (step 5 for T2I).

## Consistency across a series (multi-scene videos, character bibles)

When generating multiple scenes that need to share a character or a room, upload **two** files in step 4: the character reference AND the first generated scene from the series. Prompt explicitly:

> "First image is the character reference. Second image is scene 1 of the series — match its art style, color palette and room layout exactly. Now generate scene N: ..."

Without the second image, ChatGPT silently redesigns the character and the room each scene. With it, character + setting stay locked across the batch. This is how scenes 2–5 of the `page-65` OOTN run achieved continuity.

## Never stop with the job unfinished

A blocked image is a prompt problem, not a stopping point. **Do not report back with a panel
missing because a generation was refused, throttled or slow.** Work the ladder below until the
file is on disk, and only escalate to the user when every rung has failed.

The three blocks that actually occur, and what each one means:

| What you see | What it is | What you do |
|---|---|---|
| "…may violate our guardrails concerning similarity to third-party content" | Content refusal — the *staging* resembles known IP | Rephrase and retry **in the same chat**. See the ladder below. |
| A "Too many requests" modal blocking clicks | Throttle on conversation history, **not** a quota | Dismiss it and carry on. Not a stop condition. |
| `generating` false and `generatedCount` 0 | Silent error | Read the assistant message in the page; it names the cause |

### ChatGPT web UI only — Magnific is the one fallback

Generate in the ChatGPT web UI. Don't switch to the OpenAI API, another site or a local model.
Switch to Magnific only when ChatGPT can't produce the image:
- every ChatGPT profile (`$CHATGPT_PROFILE`, then `$CHATGPT_FALLBACK_PROFILE`) is logged out or
  rate-limited, or
- the rephrase ladder below has failed on that image.

Then hand the same prompt and references to **magnific-image-to-image** with the `GPT 2` model
(GPT Image 2), on `$MAGNIFIC_PROFILE`. Magnific spends credits, so in the report name which images
came from Magnific and why.

### Guardrail refusals — the rephrase ladder

Verified working on this project (2026-09-15). Climb one rung at a time, retrying in the same
chat so the references stay attached:

1. **Strip the proper nouns.** Describe every character by species and wardrobe instead of by
   name — "an orange tiger in a blue open shirt", not "Rex". Named casts read as known IP.
2. **Add the disclaimer sentence**, verbatim:
   *"Original character designs, not based on any existing film or franchise."*
3. **Restage.** The refusal usually fires on *composition*, not subject. A row of five animal
   musicians facing camera on black reads as a band poster; the same five staggered across a
   lit stage does not. Break the lineup, change the eye-line, add depth.
4. **Reduce the cast in frame.** Two or three figures pass where five refuse.
5. **Change the setting words.** "Concert stage" and "arena" trip more often than "small
   live-music venue" or "rehearsal room".
6. **Last resort — composite locally.** Cut the approved model-sheet figures out with Pillow and
   lay them on the background yourself. Flag it in the report as built-not-rendered, because it
   will read flatter than a rendered frame.

Rungs 1–3 fixed every refusal on a recent project except one (a five-on-black band card), which
needed rung 6.

### The rate-limit modal is not a failure

`[data-testid="modal-conversation-history-rate-limit"]` intercepts pointer events, so clicks time
out with a Playwright error that looks fatal. It is not. Dismiss it before each cycle:

```js
Array.from(document.querySelectorAll('button')).find(x => /got it/i.test(x.innerText || ''))?.click()
```

It reappears after navigation — dismiss and continue. It is **per-IP, not per-account**: switching
to another ChatGPT profile does not escape it (verified — a fresh account inherited the modal
instantly). The only real remedy is pacing: roughly one send per 20–30 s.

### Harvest everything you send

Every send must end with its file on disk before you move on.

- Send in waves of no more than 5, and harvest the wave before starting the next.
- **The URL shown right after sending is a dead link.** `https://chatgpt.com/c/WEB:<uuid>` is a
  client-side temp id that redirects to the root. Wait for it to settle to a real `/c/<uuid>`, or
  find the chat afterwards by its auto-title in the sidebar:
  ```js
  Array.from(document.querySelectorAll('a[href^="/c/"]')).map(a => ({href: a.getAttribute('href'), title: a.textContent.trim()}))
  ```
- Log each panel's real `/c/<uuid>` as you go. If the session dies, the images are still in those
  chats and are recoverable — the URL is the only thing that makes that true.
- Before reporting, sweep the sidebar and confirm every chat you created has its file on disk.
- Never switch Chrome profiles with sends still in flight: those chats belong to the old account
  and become unreachable until you switch back.

## Errors and recovery

- **Playwright MCP calls hang (>120 s, even `browser_tabs list`) but Chrome is fine** (`curl -s :${CDP_PORT:-9222}/json/list` answers). Seen 2026-10-02. `TaskStop` the hung MCP tasks, then drive **your own** tab over raw CDP with node's built-in WebSocket. Find your targetId in `/json/list` and connect to its `webSocketDebuggerUrl`. `Runtime.evaluate {awaitPromise:true, returnByValue:true}` runs the step-7 poller (write the base64 out yourself). To type, focus `[contenteditable="true"]`, then `Input.insertText {text}`, then click `main button[aria-label="Send"]` in an evaluate. `Input.insertText` commits in ProseMirror; `execCommand('insertText')` doesn't. Check the composer's text length before you click Send.
- **Your tab vanished mid-run** (the user closed it, or the browser did). MCP silently falls back to one of the user's tabs, and the next `browser_navigate` drives *their* page; on 2026-10-02 that was an Outlook OAuth redirect. Re-adopt with references/background-tab.md step 1. **Tab indexes shift while the user works** (selecting "index 7" failed seconds after it was listed), so list again right before `select`. Make every evaluate check `location.pathname` / `location.hash` for your own chat id or `#tag` and bail out if it doesn't match.
- **Composer shows "Log in" buttons.** The clean Chrome profile hasn't been signed into ChatGPT, or the session expired. Re-run `launch_clean_chrome.sh` and complete the manual sign-in. NEVER clone the user's main Chrome profile.
- **Composer holds someone else's text** (another agent on the same profile left an unsent draft). On
  2026-10-16 a 2,163-char prompt went out as 7,297 chars with another project's prompt appended,
  and that agent lost its draft. Prevent: empty the composer (and chips) before typing, compare the length
  before Send. If it went out: stop the generation, resend clean, tell the user whose draft leaked.
- **Raw-CDP `DOM.setFileInputFiles` with several files attaches only the first** (verified 2026-10-16). The input is
  non-multiple; extra files are dropped with no error, so character sheets silently never reach the model. Call it once
  per file, re-query the input each time, and wait for that file's composer thumbnail (`form img` with a `blob:`/`data:`
  src) before adding the next. Then count the images in the sent message.
- **Raw-CDP fallback uploads report 0 attachments.** `DOM.setFileInputFiles` ran before the input
  mounted, or on a stale `nodeId`. Wait until `input[type=file][accept="image/*"]` exists, re-run
  `DOM.getDocument {depth:-1}` before each file, and check the chip count. Use raw CDP only when the
  Playwright MCP is genuinely hung (per the item above), never as a shortcut. The user asked on
  2026-10-16 for this skill's Playwright flow to be used.
- **A tab stops answering even `Page.reload` over CDP** (seen twice on 2026-10-16 after long
  generations). Don't wait it out: close that tab (only if it's yours), open a fresh background tab
  on the same `/c/<id>`, and harvest by index. The image is server-side.
- **`browser_file_upload` says "outside allowed roots".** The file is in `/tmp` or another non-project path. Move it into the project dir first.
- **URL didn't change after clicking send.** Click `[data-testid="send-button"]` once more. If still no change after the second click, snapshot the page — the composer likely shows a validation error.
- **Generated image fetch returns 401/403.** The fetch ran outside the page context (don't use `curl`), or the session was lost.
- **`generating` is false but `generatedCount` is 0 after 2+ minutes.** ChatGPT errored silently — rate limit, safety refusal, wrong model picker. Snapshot the page and read the assistant message; it usually explains why, then work the ladder in "Never stop with the job unfinished" above.
- **A click times out with "subtree intercepts pointer events".** The rate-limit modal is covering the composer. Dismiss it (see above) and retry — this is not a failure.
- **Aspect ratio came back wrong.** Send a follow-up "regenerate at 9:16 vertical aspect ratio (portrait), keep everything else the same" in the same chat. Don't start a fresh chat for this.
- **`browser_evaluate` complains the result is too large to inline.** Add `filename: "name.json"` to write to a file.

## Conventions

- Reference images (input): `<project>/asset/<project-name>/<reference-file>`.
- Generated images (output): `<project>/output/<project-name>/<name>.png`.
- Intermediate JSON from `browser_evaluate filename:` lands in the **project root**, NOT `.playwright-mcp/`.
- Chrome user-data-dir: `$CDP_USER_DATA_DIR` from `config.env` (fresh empty profile, never a clone).
- CDP endpoint: `http://127.0.0.1:${CDP_PORT:-9222}` (`CDP_PORT` from `config.env`, default 9222).
- MCP debug screenshots: `<project>/mcp-screenshots/<topic>-<state>.png`.

Defer to the project's CLAUDE.md for project-specific overrides (output dir, default aspect ratio, same-chat vs new-chat policy).
