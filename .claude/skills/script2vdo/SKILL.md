---
name: script2vdo
description: Turn a film script, screenplay, or scene-by-scene story document into a full draft video — storyboard frames generated per scene through the ChatGPT web UI, each frame animated into a clip via a Magnific Video Generator (Kling 2.5 by default), clips downloaded and assembled into one draft cut with ffmpeg. Use this whenever the user has a script/screenplay/story outline (markdown, PDF, or pasted text) and wants any of: a storyboard, an animatic, a "draft video", "mock the video", scene images plus motion, "make my script into a video", or "visualize this script" — even if they only ask for one stage, since each stage of this pipeline can run standalone. Also use when the user wants to re-run one scene of an existing script2vdo storyboard or draft cut.
---

# script2vdo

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

Script → storyboard frames → animated clips → assembled draft cut. This skill
orchestrates three existing pipelines; it adds the scene-breakdown logic, the
style-consistency pattern, and the assembly step. The heavy mechanics live in
the sub-skills — follow them, don't reimplement:

- **Stage 2 (frames)**: `gpt-image-web-ui` — ChatGPT web UI via Playwright CDP
- **Stage 3 (clips)**: `magnific-image-to-video` — Magnific Spaces + Kling
- **Stage 4 (cut)**: ffmpeg concat, documented fully below

Each stage's output is a valid stopping point. If the user only wants a
storyboard, stop after stage 2. If they arrive with existing frames, start at
stage 3.

## Stage 1 — Break the script into scene beats

Read the script file. Convert it into an ordered list of **8–14 visual beats**
— one per storyboard frame. For an act-structured script, roughly one beat per
scene block/timecode. For each beat write down:

1. **Visual description** — subject, setting, light, camera feel, one sentence.
   Lift the script's own visual direction verbatim where it exists (scripts
   written with shot descriptions are already prompts).
2. **Subtitle line** (optional) — the narration/V.O. line that explains the
   scene. Ask the user (or check their request) whether frames should carry a
   burned-in subtitle; presentation storyboards usually want them, clean
   plates for later editing don't.
3. **Motion prompt** — for stage 3. One or two sentences: subject motion +
   environment motion + camera move. No style words (the image carries style).

Keep the first and last beats as visual bookends if the script has them
(recurring image, closing echo of the opening) — repeat the anchor's key
subjects verbatim in the last beat's prompt so the model reuses them.

**Aspect ratio**: film scripts are 16:9; social/vertical scripts are 9:16.
Read it off the script's format line if present, otherwise ask nothing and
default 16:9 for anything called a film/movie/presentation, 9:16 for anything
called a reel/short/TikTok.

## Stage 2 — Generate the storyboard frames (ChatGPT web UI)

Follow `gpt-image-web-ui` for browser attach, login profile, polling and
download. Deltas that this pipeline adds on top:

### Style anchor pattern — this is what makes it a storyboard, not 12 random images

Generate **frame 1 from text only**, with the full style block in the prompt
(e.g. `cinematic film still, 35mm anamorphic, <director/grade reference>,
photorealistic, 16:9 widescreen landscape`). Then for **every later frame**,
attach frame 1's PNG and open the prompt with:

> The attached image is frame 1 of a film storyboard — match its color grade,
> film grain and cinematic photographic style exactly. Now generate frame N: ...

One anchor for the whole board keeps the grade uniform. Don't chain
frame-to-frame (N-1 as anchor for N) — drift compounds.

### Subtitle burn-in

When the user wants scene-explaining text, append to the prompt:

> At the bottom of the frame add a clean white cinematic subtitle caption
> reading exactly: "<the beat's subtitle line>"

Keep captions ≤ 20 words; ChatGPT renders short captions reliably and mangles
long ones. When subtitles are on, drop the "no text in the image" clause.

### Per-frame cycle, scripted

After the first frame, run the whole per-frame cycle in **one**
`browser_run_code_unsafe` call (navigate → upload anchor → fill prompt → send
→ poll), then download via `browser_evaluate` with `filename:`, then decode.
Two important mechanics:

- The composer's "Add photos & files" menu item may not open a Playwright
  file-chooser. Skip the menu entirely: set the file straight on the hidden
  input — `page.locator('input[type="file"][accept="image/*"]').first()
  .setInputFiles(path)` — then wait ~4s for the thumbnail before filling the
  prompt.
- Poll inside the same call: wait 25s, then check every 10s for stop-button
  gone AND `alt` starting `"Generated image:"` (with colon). A cycle that
  exceeds the 120s tool timeout continues in the background — wait for the
  task notification instead of resubmitting.

Save frames as `output/storyboard-<NN>.png` (zero-padded, scene order).
Spot-check one or two subtitled frames with Read before moving on — garbled
caption text means regenerate that frame, and it's much cheaper to catch here
than after animation.

## Stage 3 — Animate each frame (Magnific + Kling)

Follow `magnific-image-to-video` end to end: create a fresh Space (don't ask,
just make one), upload all frames in one batch, then per frame add a Video
Generator, set the beat's **motion prompt**, connect `output → first-frame`,
and run. Set the model (default **Kling 2.5**) and aspect ratio on node #1
only — both are sticky.

Notes specific to storyboard input:

- Burned-in subtitles ride along as static text over the motion — correct for
  a draft/animatic, so don't try to remove them.
- The image already carries character + style, so motion prompts stay short;
  restate only what moves (the skill's character-anchor rule is for loose
  character refs, not needed when the first frame IS the scene).
- Verify every edge landed and every node shows queued/generating before
  reporting; ~12 clips finish in 10–15 minutes.

## Stage 4 — Download clips and assemble the draft cut

**Never blind-sleep for a generation.** A `sleep 420` that finishes 6 minutes
after the work did is 6 minutes of the user's time thrown away, and a sleep
that is too short just means another sleep. Poll instead: the status check is
one cheap `browser_evaluate`, so check early and often and stop the moment it
flips.

Cadence that matches how Kling actually behaves (first clips land ~2-3 min,
the batch completes ~8-15 min): first check at ~90s, then every ~45s. Read
completion from the Vue state rather than the DOM, because off-screen nodes
are virtualized away and look unfinished:

```js
const st = document.querySelector('#app').__vue_app__.config.globalProperties.$vueFlowStorage;
const arr = [...st.flows.values()][0].nodes.value;
const vgs = arr.filter(n => /Video Generator/.test(n?.data?.boardElement?.name || ''));
// done === has a currentCreationIdentifier
vgs.filter(n => n.data.boardElement.data?.currentCreationIdentifier).length + '/' + vgs.length
```

Report the count each poll so the user can see progress, and go straight to
download on the first poll that reads N/N.

**Download**: read each node's `video.src` — they are public pre-signed CDN
URLs (`pikaso.cdnpk.net/...token=exp=...`). The auto-download side effect
described in `magnific-image-to-video` is unreliable; don't depend on it.
Collect the URLs to a JSON file (browser_evaluate `filename:`) and **curl
each one directly** to `output/<name>-clips/scene-<NN>.mp4`. Download
promptly — the token expires.

**Verify** with ffprobe (duration + resolution per clip), then **concat**:

```bash
for i in $(seq -w 1 <N>); do echo "file 'scene-$i.mp4'"; done > output/<name>-clips/concat.txt
ffmpeg -y -f concat -safe 0 -i output/<name>-clips/concat.txt -c copy output/<name>-draft-cut.mp4
```

`-c copy` works because all clips come from the same generator at identical
settings; no re-encode, no quality loss.

## Stage 5 (optional) — Voice-over (Magnific Voiceover node)

The `+` menu item is **"Voiceover"** (not "Voice Generator"), under Audio. It is
plain text-to-speech via **ElevenLabs v3** — handles `text`/`output`, no input
connection needed. Mechanics that differ from Video Generators, all learned the
hard way:

- **Voice is NOT sticky.** Every node needs its own "Add Voice" → picker. The
  picker has use-case filters ("Narrative Story" fits film narration); click
  the voice card (e.g. Ben Watson, warm British narrator). Do the full
  create → voice → text → run sequence **one node at a time, immediately after
  creating it** — a freshly created node lands centered and fully mounted.
  Batch-creating nodes first and fixing them up later fails: Vue Flow
  virtualizes nodes into empty placeholders at low zoom, and zoom-to-fit on a
  big graph lands at ~5% where nothing is interactable.
- **Submit** = last enabled button in the node, then a **"Credits will be
  used" dialog** appears (ElevenLabs is not in Unlimited mode, ~16 credits/run)
  — click "Use credits". No dialog handled = silent non-submit.
- **Done-detection must include the duration stamp** (`\d{2}:\d{2}`), not just
  /Generating|queue/ — a completed Voiceover node shows `00:06` but no audio
  element, and re-clicking its last button REGENERATES it (double credits).
- **Download**: completed nodes carry no `<audio>` in the DOM. Get URLs from
  the Vue app state instead: `$vueFlowStorage` → node
  `data.boardElement.data.currentCreationIdentifier`, then list
  `/app/api/creations?page=N&per_page=100` (same-origin fetch) and match
  `identifier` → `metadata.url` (pre-signed CDN mp3). Curl each promptly.

**Mux recipe** — narration length varies per line, so never `atempo`-squeeze:
per scene, freeze-extend the video to the audio (`tpad=stop_mode=clone`), pad
short audio with `apad`, cut at `max(vdur, adur) + 0.15s`, re-encode uniform
(libx264 crf18 + aac, fixed fps), then concat demuxer with `-c copy`. Keep the
no-VO cut untouched; write a separate `<name>-draft-cut-vo.mp4`.

## Stage 6 (optional) — Background music (Magnific Music Generator)

`+` menu → **Music Generator** (under Audio). Same node pattern as Voiceover
minus the voice picker: duration button offers **10″ / 30″ / 1′ / 5′** (set via
the same seq + clickMenu dance), prompt in the contenteditable, submit = last
enabled button, then the "Use credits" dialog. Same non-sticky, same
done-detection and creations-API download as Stage 5.

Translate the script's music cues into one generation per movement (pick the
smallest duration ≥ the segment it covers). Prompt with instrumentation + mood
+ "cinematic film score", and say what to exclude ("no drums", "no electronic
sounds") — music models pad with defaults otherwise.

**Mix recipe**: place each movement at its act's start time with `adelay`
(rather than crossfading them end-to-end) so the score follows the edit, trim
to length, fade in/out, then `volume` = the bed; duck it under the narration
with `sidechaincompress` (bed as input, VO as sidechain) and `amix` VO +
ducked bed with `normalize=0`, finishing with `alimiter=limit=0.95`. Video
stream copies straight through (`-c:v copy`).

Two things that decide whether the bed is actually audible:

- **Measure every cue's RMS and gain-match before the bed fader.** Music
  models return wildly different levels for the same nominal request - a
  sparse "solo cello with long silences" cue came back 14 dB below the
  ensemble cues and vanished completely under the opening. Normalize each cue
  toward a common RMS (`volume=<n>dB` per input), then set one bed level.
- **Ducking strength is a dial, not a constant**: ratio≈7 buries the music
  (correct when narration is dense), ratio≈2 with threshold≈0.12 keeps it
  clearly present under speech. Pick from how loud the user wants the score.

Verify by measuring `volumedetect` mean level at a few story timestamps, not
just the whole file - a full-file average hides whether the quiet act is
actually quiet and the swell actually swells.

## Reporting to the user

State plainly that the result is an **animatic**, not the scripted runtime:
N clips × 5s ≈ N×5 seconds, while the script's timecodes usually want far
more. Offer the honest paths to full length — slow/extend shots in an editor,
generate 2–3 variations per scene to intercut, or a model tier with longer
clips. Also tell them the Space URL stays live for per-scene re-rolls: to
redo one scene, regenerate that frame (stage 2, same anchor), and re-run just
that node per `magnific-image-to-video`'s rerun reference.

## Outputs

- `output/storyboard-<NN>.png` — one frame per beat
- `output/<name>-storyboard.html` — optional contact-sheet page (frames in
  order with act/timecode captions); offer it, don't assume
- `output/<name>-clips/scene-<NN>.mp4` — one clip per beat
- `output/<name>-draft-cut.mp4` — the assembled animatic
