# Pulling board art out of a Canva deck

Canva decks are the usual delivery format for an approved storyboard, and the
placed images in them are the house style. Getting them out is worth doing
properly — regenerating art that already exists is how a batch ends up
off-model.

## Route 1 — the Canva MCP tools

If `mcp__claude_ai_Canva__read-design` is connected, use it: pass the full
share URL and ask for `design_content` + `thumbnails`. Fastest path, no browser.

## Route 2 — CDP against the user's logged-in Chrome

When the MCP server is disconnected (common) the deck is still readable through
a Chrome that already has the user's Canva session. `scripts/cdp.py` is a
dependency-free CDP client for exactly this — it talks to a browser already
listening on `:9222` and never opens a tab or steals focus.

```bash
curl -s http://127.0.0.1:${CDP_PORT:-9222}/json/list   # is a CDP Chrome already up?
python3 scripts/cdp.py <url-substring> "document.title"
```

Three things about Canva that will otherwise waste your time:

- **Pages are virtualized.** Only the page near the viewport is in the DOM, so
  a single `innerText` grab returns one page, not the deck. Walk the deck with
  synthetic wheel events (`Input.dispatchMouseEvent`, `type: mouseWheel`) and
  scrape after each step. Read the current page from the `หน้า N / M` /
  `Page N / M` indicator to know where you are and when to stop.
- **Placed art carries its asset name in the `img` `alt`.** Filter for
  `src` containing `image-resize` — those are the real board images, and the
  alt (`s06a-air-made-visible-house-cutaway`) tells you which shot it serves.
  URLs containing `document-image` are the page-thumbnail rail, not the art.
- **The image URL's dimensions are signed.** `height:450/width:800` is baked
  into the `csig`/`osig`; rewriting them for a bigger render returns 403.
  Take what's served — 800×450 is fine for a review PDF — and ask the user for
  a native export only if print resolution is genuinely needed.

Playwright's CDP attach can time out on a browser with many open targets. That
is not a reason to relaunch Chrome and risk the user's session; the raw client
above works regardless of target count.

## Screenshot every page — do not infer content from text

Scraping text tells you what is *typed* on a page, not what is *on* it. A page
holding only images comes back empty and looks like a blank, which is how a
spec table and three artboard variants get reported to the user as "empty
pages". Walk the deck and capture each page with `Page.captureScreenshot`
(clip to the canvas element's bounds, `scale: 2`), then look at the renders.
It costs one pass and it is the only way to know what the deck actually holds.

## Never map boards to scenes by filename

Asset names and on-page labels drift from the scene numbering as a deck is
re-cut, and they drift *independently* — in one v12 deck the boards
on the scene-06 page are labelled `S07A`/`S07B` on the page while their image
files are named `s06a-…`/`s06b-…`, and the scene-09 page carries boards tagged
`s08a`/`s08b`. Trusting either tag produces a confidently wrong coverage
report.

**The scene heading printed on the page is the only reliable anchor.** Read it
off the render, map boards by the page they sit on, and state in the
deliverable that the tags were not trusted — the next person will otherwise
"fix" your mapping back to the filenames.

## After extraction

Report coverage as two separate facts, because they fail differently:
*which scenes have any board at all*, and *how many panels of the shot list
those boards actually cover*. Decks typically carry one or two key frames per
scene, so a shot list broken to proper economy will always have far more
panels than the deck has images — that gap is information the user needs, not
a gap to quietly fill.
