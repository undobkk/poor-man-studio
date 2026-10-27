---
name: tripo-image-to-3d
description: Generate a 3D model (GLB/FBX/OBJ) from a single image on Tripo Studio (studio.tripo3d.ai) driven through Playwright MCP on CDP Chrome, using `$TRIPO_PROFILE` from config.env (the Chrome profile with the Tripo paid plan). Use whenever the user wants to turn an image, character render, or concept art into a 3D model or mesh — phrases like "gen 3d model", "image to 3d", "make this 3d", "tripo", "get me a GLB/FBX of this", or after approving a generated character image they want modeled — even if they don't name Tripo.
---

# Tripo Studio image-to-3D

Verified working flow (2026-08-18): launch Tripo-profile Chrome → upload image →
generate (v3.1) → export GLB → click the native macOS save sheet → collect from
Desktop. Total wall time ≈ 4–5 min, most of it model generation. Every step below
exists because a slower alternative already failed — don't reinvent.

## Preconditions

- The input image must be inside Playwright MCP's allowed roots (the project dir).
  Copy it in first if needed.
- Accessibility access for the Claude/terminal app must be enabled (System
  Settings → Privacy & Security → Accessibility). Without it the export's native
  save sheet cannot be clicked (osascript error -25211) — if you hit that, ask the
  user to enable it, then retry only the save-sheet step.
- Generation costs credits (55 for v3.1). Credits balance shows top-right next to
  "Upgrade". Only `$TRIPO_PROFILE` (from `config.env`; ask the user if unset) has the
  paid plan — other profiles will silently lack member features.

## Flow

### 1. Launch the right Chrome (one command, idempotent)

```bash
bash .claude/skills/tripo-image-to-3d/scripts/launch_undo_chrome.sh
```

Skips if a Tripo tab is already open on CDP `:${CDP_PORT:-9222}`. Otherwise it opens a
`$TRIPO_PROFILE` window in the running CDP Chrome (or launches one). It never quits Chrome.

### 2. Go straight to the workspace

`browser_navigate` → `https://studio.tripo3d.ai/workspace/generate`
(never the landing page — it's a detour). Logged-in check: the credits number
element exists near the "Upgrade" button. If a login page shows instead, stop and
ask the user to sign in manually once.

### 3. Upload the image

Click the "Choose File" button → Playwright reports a `[File chooser]` modal →
`browser_file_upload` with the absolute image path. Wait ~5 s; the composer shows
the image thumbnail when ready.

### 4. Generate

Click the "Generate Model" button (shows the credit cost, e.g. "55"). Within ~20 s
the URL becomes `/workspace/generate/<task-uuid>` — that's the task page. If the
URL didn't change, click once more, then snapshot to read any error.

### 5. Poll fast, not blind

First check at 60 s, then every 30 s:

```js
() => {
  const bar = document.querySelector('[role="progressbar"]');
  return { progress: bar?.getAttribute('aria-label') || null, done: !bar };
}
```

Done when the progressbar is gone (v3.1 typically 2–4 min). Cap at 8 min — past
that, snapshot the page; a failed task shows a "Free Retry (×3)" button you can
click once. Don't stack blind multi-minute waits; the poll is one cheap call.

### 6a. Headless fast path — no Export click, no save dialog (prefer this)

The viewer already loaded the finished model from a **signed CDN URL that needs no
cookies**. Grab it and curl it — done in seconds, fully headless:

```
browser_network_requests(static: false, filter: "meshopt\\.glb")
```

Take the `tripo_pbr_model_<uuid>_meshopt.glb` URL (full URL with Key-Pair-Id,
Policy, Signature params), write it to a file, then:

```bash
curl -s -o <dest>.glb "$(cat url.txt)"   # quote it — the URL contains & and ~
file <dest>.glb                          # must say: glTF binary model, version 2
```

Caveats that decide 6a vs 6b: this file is meshopt-compressed
(`EXT_meshopt_compression`, ~12 MB) — Blender, three.js, Unity glTFast, and most
modern DCCs open it fine. The official Export instead produces a ~58 MB GLB with
decompressed geometry and 4K textures, assembled **client-side in the page** —
there is no server URL for it, which is why it needs the save-dialog dance below.
Use 6a by default; use 6b only when the user needs the full-res 4K-texture export.

### 6b. Official Export (full-res, needs the save-dialog dance)

1. Click the toolbar "Export" button (bottom bar of the viewer) → an Export dialog
   opens (File Name / Format / Texture Resolution).
2. Set Format: click the Format combobox → click the "GLB" option (GLB is the
   right default — single file, textures embedded). Leave File Name alone; renaming
   there is unreliable across rerenders — you'll rename at collect time instead.
3. Click the dialog's "Export" button.

### 7. (6b only) Click the native save sheet — the step everything else stalls on

Tripo's export opens a NATIVE macOS save dialog. Playwright cannot see it: the
page snapshot still shows the Export dialog "open", no download event fires, and
nothing appears anywhere. This looks exactly like "the click didn't work" — it did.
Do NOT re-click Export in a loop. Immediately run:

```bash
bash .claude/skills/tripo-image-to-3d/scripts/click_save_sheet.sh
```

It polls up to 60 s for the sheet and clicks Save. Exit 0 = saved. Exit 2 =
missing Accessibility permission (ask the user, then rerun just this script —
the sheet stays open waiting).

### 8. (6b only) Collect and verify

The file lands where Chrome's save panel points — for this profile that is
**~/Desktop**, not ~/Downloads. One command finds the newest export in both,
copies it to your destination name, and verifies it:

```bash
bash .claude/skills/tripo-image-to-3d/scripts/collect_export.sh <project>/output/<name>.glb
```

`file` output must say `glTF binary model, version 2`. A ~50 MB file is normal
for a v3.1 HD model with 4K textures.

## Errors and recovery

- **Export dialog "won't close" / click "does nothing"** → that IS the native save
  sheet being open. Run `click_save_sheet.sh`. This mistake once cost 10 minutes
  of re-clicking; the export had worked on the first click.
- **osascript -25211** → Accessibility permission missing. The save sheet keeps
  waiting, so nothing is lost: get permission granted, rerun the script.
- **No fresh export found** → widen the window: `collect_export.sh <dest> 15`.
  Also check the Save panel didn't get pointed somewhere new (Chrome remembers the
  last-used folder in `savefile.default_directory` of the profile's Preferences).
- **Playwright `initializeServer` timeout on navigate** → a hung tab from a
  previous session. Re-run `launch_undo_chrome.sh`; a fresh Chrome fixes it.
- **Wrong profile / no member features** → credits missing or "Members Only"
  toggles locked. Re-run `launch_undo_chrome.sh`; it force-restarts onto `$TRIPO_PROFILE`.

## Follow-ups the task page offers (same task-uuid URLs)

Retopo (`/workspace/retopology/<uuid>`), Texture/PBR, Animate/rigging
(`/workspace/rigging/<uuid>`) — navigate directly when the user asks for a
low-poly, retextured, or rigged version instead of generating from scratch.
