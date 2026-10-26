---
name: magnific-bulk-upload
description: Upload one or many local images into a specific Magnific.com Space (the node-based canvas at magnific.com/app/spaces/...) via the Playwright MCP browser. Use whenever the user gives a magnific.com/app/spaces/<id> URL and asks to "upload", "paste", "drop", "add", "import", or "put these images on" that space — even if they don't explicitly name Magnific or say "Space". Also use when the user wants to push a folder of generated images (e.g. from ChatGPT or a previous step in the same session) into Magnific for upscaling, relighting, or further editing.
---

# magnific-bulk-upload

Uploads local image files into a Magnific Space (the infinite-canvas editor at `magnific.com/app/spaces/<space-id>`). The images become new nodes on the canvas, ready for the user to wire into upscalers, relighters, image editors, etc.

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

## When to use

Trigger when the user supplies a Magnific Space URL **and** a list of local image paths (or a folder). Typical phrasings:

- "use the images in `output/foo` and paste them in this space https://www.magnific.com/app/spaces/..."
- "upload these to my Magnific space: ..."
- "drop scene1.png through scene4.png into magnific"

If only one of (URL, files) is present, ask for the missing piece before continuing.

## Required setup

Same Chrome-via-CDP setup as the rest of this project (see project CLAUDE.md). The fresh-profile Chrome at `$CDP_USER_DATA_DIR` (from `config.env`) already used for ChatGPT must also be logged into Magnific. If not, snapshot Magnific in Playwright and ask the user to sign in once inside that browser window — the login persists.

**Chrome profile: Magnific uses `$MAGNIFIC_PROFILE` from `config.env`** (ask the user
for it if `config.env` doesn't set it — see step 0 of gpt-image-web-ui). If CDP Chrome isn't
running, launch it on that profile (never quits an existing Chrome):

```bash
source config.env
CHROME_PROFILE="$MAGNIFIC_PROFILE" \
  bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh https://www.magnific.com/app
```

If CDP is already live, open the profile inside it instead (step 1b of
../gpt-image-web-ui/references/background-tab.md).

If `magnific.com/app` bounces to the marketing home page, you are on the wrong
profile — switch to `$MAGNIFIC_PROFILE` rather than assuming the session expired.


## The flow

For one upload session (any number of images, single batch):

1. **Navigate** to the exact Space URL the user provided.
   `browser_navigate` → `https://www.magnific.com/app/spaces/<id>?page=<n>`.
2. **Open the Add panel.** Click the `+` button at the top of the left toolbar. A side panel opens with sections "Basics", "Media", "References", etc.
   - Selector approach that worked: the toolbar lives at the bottom of the left rail; the `+` is the first button. If a structural selector is unstable, click by role/order — `page.getByRole('button').filter({ hasText: /^$/ }).nth(5).click()` was the position when we last did it, but **count from the DOM, not from this number** since Magnific's layout shifts.
3. **Click "Upload"** under the "Media" section of the panel. This opens the OS file chooser.
4. **Pick the files.** `mcp__playwright__browser_file_upload` with the **full list of absolute paths in a single call** — Magnific accepts multi-select, so one call per batch is far faster than one per file. Files must live somewhere Playwright MCP can read (inside the project dir, not `/tmp`).
5. **Wait and verify.** Give it ~5–10 s, then screenshot the canvas to confirm new thumbnails appeared as a cluster. Save the screenshot to `mcp-screenshots/magnific-after-upload.png` per the project's screenshot convention.

## Known specifics about Magnific Spaces

- The canvas is React Flow-style — nodes are draggable, connected by edges. Newly uploaded images appear as a selected cluster near the top-left of the current viewport. The user usually wants them visible at the next manual interaction, not auto-arranged.
- File inputs in the DOM are **created on demand** when "Upload" is clicked — querying `input[type="file"]` before that returns nothing. Don't pre-attach; let the file chooser modal open, then call `browser_file_upload`.
- The "+" menu also has paths to ImageGenerator / Upscaler / etc. — don't click those by accident. The target is specifically the "Upload" item under "Media".
- Don't auto-trigger an upscale or any other action after uploading. Stop after the files are on the canvas and let the user decide what to do with them. They may want to inspect, rename, or wire nodes manually.

## Failure modes

- **File chooser doesn't open after clicking Upload.** The panel may have lost focus. Click the `+` button again to reopen, then immediately click "Upload".
- **Upload appears to succeed but no nodes on canvas.** Magnific's processing may be queued; wait 10–15 s and re-screenshot. If still nothing, check the page console for auth/quota errors.
- **`File access denied: outside allowed roots`.** The files are outside the project directory. Move/copy them inside first.

## Output

Stop after confirming new image nodes appear. Tell the user how many uploaded and where the verification screenshot is. Do not start any Magnific-side processing without being asked.
