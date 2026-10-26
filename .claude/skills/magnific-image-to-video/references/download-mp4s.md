# Downloading the generated MP4s

**Own-tab first.** Run this in the tab you opened for the run (SKILL.md step 1).
A shared tab gets navigated away by other agents between calls and every node
then reads back `not mounted`.

**A completed node has NO `<video>` until you hover it** (confirmed 2026-09-13),
so the "no hover needed" note below is wrong on the current build. Dispatch
synthetic `pointerover/pointerenter/mouseover/mouseenter/mousemove` on the
node's poster `img`, wait ~2s, *then* read `video.src`.

**Auto-download did not fire** on Chrome 153 / 2026-09: reading `video.src`
produced no files in `.playwright-mcp/`. The reliable path is to collect the
URLs and `curl` them — they are public pre-signed CDN links, no cookies needed:

```bash
curl -sS -L -o output/<topic>-clips/<name>.mp4 '<video.src>'
```

Do the hover + collect in ONE `browser_evaluate` (loop the node ids, hover each,
await, read src) and write it out with `filename:` so the long tokens don't land
in context. Then curl each URL. Verify with
`ffprobe -v error -select_streams v:0 -show_entries stream=width,height,duration -of csv=p=0 <file>`.

The legacy auto-download description follows; keep it only for older builds.

There's a much simpler path than fetch+base64 — **just reading each `<video>.src` via `browser_evaluate` triggers Playwright's auto-download.** The clips render in the DOM with public, pre-signed CDN URLs (`https://pikaso.cdnpk.net/private/production/<id>/video.mp4?token=exp=...~hmac=...`), so there's no auth-gated cookie fetch and no base64 round-trip. The act of the page accessing those `<video>` elements causes Playwright MCP to download them to the project's `.playwright-mcp/` folder. You then just move + rename.

This is a *separate* user request; don't auto-trigger it after the submit step. The user usually wants to eyeball the clips in the Magnific tab first.

## Steps

1. **Enumerate every completed Video Generator and collect its `video.src` in one `browser_evaluate`.** Completed nodes already have a `<video>` child — no hover needed. The same call that reads `srcs` is what kicks off the downloads:

   ```js
   Array.from(document.querySelectorAll('.vue-flow__node'))
     .filter(n => /Video Generator #\d/.test(n.textContent) && !/queue|Generating/.test(n.textContent))
     .map(n => {
       const v = n.querySelector('video');
       return { id: n.dataset.id, label: n.textContent.match(/Video Generator #\d+/)?.[0], src: v?.src || v?.querySelector('source')?.src };
     });
   ```

2. **Wait a few seconds**, then list `.playwright-mcp/*.mp4` sorted by mtime. The files arrive in the **same order** as the array above, so you can map filename→scene by download order:

   ```bash
   ls -lt <project>/.playwright-mcp/*.mp4
   ```

3. **Move + rename** into the destination folder (create it first):

   ```bash
   mkdir -p <project>/output/<topic>-clips
   mv <project>/.playwright-mcp/magnific-...-<id1>.mp4 <project>/output/<topic>-clips/scene-1-<action>.mp4
   # ...one mv per clip
   ```

## Gotchas specific to download

- **Vue Flow virtualizes off-screen nodes.** A Video Generator scrolled outside the viewport is removed from the DOM entirely, so `querySelector('[data-id=...]')` returns `null` and its clip won't download. If you're missing a node, Zoom-to-fit (SKILL.md step 4d) first so every node is mounted, then re-run the enumerate call.
- **Map by download order, not by guessing.** The auto-download filenames are random slugs (`magnific-spark-small-pink-owllike--Xt9UkiMBfo.mp4`). The only reliable mapping is the order they were emitted, which matches the array order from step 1. Capture both and pair them positionally.
- **Skip superseded nodes.** If a scene was re-uploaded (new image → new Video Generator) or reimagined, an older obsolete Video Generator may still exist on the canvas. Confirm with the user which node is the keeper before mapping it to a scene filename.
- **Reimagined nodes download the *currently-selected* carousel version.** If you want a specific older version, scrub the node's `#cdn-next-small`/prev arrows to select it first, then read `video.src`.
- **Reading `video.src` auto-downloads the clip.** Don't re-run the enumerate call repeatedly or you'll get duplicate downloads.
- **Video URLs are public pre-signed CDN links, not auth-gated.** The token has an expiry (`exp=`), so download promptly rather than stashing the URL for later.
