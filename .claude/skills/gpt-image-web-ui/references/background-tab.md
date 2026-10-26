# Run in the background — your own background TAB, never a new window, never the user's tab or focus

Shared by **gpt-image-web-ui**, **magnific-image-to-video** and any skill that
drives the CDP Chrome on :9222. Verified 2026-10-02 (Chrome 154, @playwright/mcp 1.64).

## Why the old "open a tab, select it" flow interrupted the user

- `browser_tabs action:"select"` runs `page.bringToFront()` inside Playwright MCP.
  That activates the Chrome **app**. Measured: frontmost app went Code → Google Chrome.
- `browser_tabs action:"new"` opens a **foreground** tab in the user's last-active
  window, so the tab they were reading gets switched away.
- Background *tabs* are `visibilityState: hidden`. rAF stalls there, and
  Playwright's "visible, enabled and stable" check hangs, unless you apply the two CDP calls
  below (focus emulation + lifecycle active), which make the tab render normally.

## The fix: a background TAB, kept "visible" by CDP (user, 2026-10-02: "not open new window, just tab")

**Use a tab, not a window.** Every new window pops up on the user's screen. A background tab
doesn't. CDP `Target.createTarget {background:true}` (no `newWindow`) adds a tab behind the
active one in the last-active window of the profile. It doesn't activate Chrome, and the
active tab in every window stays the same (verified 2026-10-02 by reading each window's active
tab via osascript before and after).

A background tab starts `hidden`, and rAF stalls there. Two CDP calls on **that page only** make
it render: `Emulation.setFocusEmulationEnabled {enabled:true}` + `Page.setWebLifecycleState
{state:"active"}`. Measured after these: `visibilityState: visible`, rAF 61 fps, a Playwright
click passes actionability, and it stays visible 8 s later. Then no-op `bringToFront` on
**that one Page object** so MCP's `select` can't steal focus.

### 1. Open + adopt your tab (once per run)

```js
// browser_run_code_unsafe
async (page) => {
  const br = page.context().browser();
  const b = await br.newBrowserCDPSession();
  const { targetId } = await b.send('Target.createTarget',
    { url: 'https://chatgpt.com/#mine', background: true });      // ← your start URL; NO newWindow
  await b.detach();
  let p;
  for (let i = 0; i < 50 && !p; i++) {
    for (const q of br.contexts().flatMap(c => c.pages())) {      // all profiles, not just ctx.pages()
      const s = await q.context().newCDPSession(q);
      const { targetInfo } = await s.send('Target.getTargetInfo');
      await s.detach();
      if (targetInfo.targetId === targetId) { p = q; break; }
    }
    if (!p) await new Promise(r => setTimeout(r, 100));
  }
  const s = await p.context().newCDPSession(p);                   // keep this session open
  await s.send('Emulation.setFocusEmulationEnabled', { enabled: true });
  await s.send('Page.setWebLifecycleState', { state: 'active' });
  p.bringToFront = async () => {};                                // ONLY on your own page
  await p.waitForLoadState();
  const ti = await (await p.context().newCDPSession(p)).send('Target.getTargetInfo');
  const all = br.contexts().flatMap(c => c.pages());
  return { targetId, index: all.indexOf(p), url: p.url(), ctx: ti.targetInfo.browserContextId,
           vis: await p.evaluate(() => document.visibilityState) };
}
```

`vis` must be `visible`. If it reads `hidden` later (for example after a navigation), run the
two `Emulation`/`Page` calls again on your page; don't open another tab.

**PROFILE GATE: check it before anything else, every run.** The tab goes to the profile of the
last-active window, and `createTarget {browserContextId}` cannot pick another profile (it errors
with "Failed to find browser context"). So open the tab on `chrome://version/` first and read
the profile path off it:
```js
const prof = await p.evaluate(() => document.querySelector('#profile_path')?.textContent);
// Magnific → must end in "/$MAGNIFIC_PROFILE". ChatGPT → must end in "/$CHATGPT_PROFILE" (from config.env).
```
Only when it matches, `p.goto(<real start url>)` and re-apply the two visibility calls. A tab that
landed in the ChatGPT profile opens Magnific on the wrong account; that happened on 2026-10-02 even
though a Magnific-profile window existed.
**Wrong profile:** close your tab, then ask the user to click once in any window of the right
profile so it becomes the last-active one, and redo step 1. Only if no window of that profile
exists, open one with `open -na … --profile-directory` (step 1b.2). Open it once per session
and reuse it for every later tab; don't open a window per task.

### 2. Select it

Check that the "Open tabs" list in that same result shows **your** URL at
`index`. Then call `browser_tabs action:"select", index:<index>` and confirm the
result marks your URL `(current)`. If the index points at any other tab, don't
select it, because that tab still has the real `bringToFront`. Find your URL in
the list instead.

From here on, use `browser_navigate`, `browser_evaluate` (including
`filename:`), `browser_type`, `browser_click`, `browser_drag`, `browser_hover`,
`browser_file_upload`, `browser_snapshot`, `browser_take_screenshot` and
`browser_run_code_unsafe`. All of them act on your window. You don't need to
re-select before each action; MCP keeps the current tab per session.

### 1b. Get the right profile — never close the browser

Each tool has a strict profile (user, 2026-10-02):

| tool | profile in `$CDP_USER_DATA_DIR` (from `config.env`) |
|---|---|
| ChatGPT (gpt-image-web-ui) | `$CHATGPT_PROFILE` |
| Magnific (magnific-image-to-video, any magnific.com step) | `$MAGNIFIC_PROFILE` — strictly |

Every profile open inside the CDP Chrome is its own `browserContextId` on the
same :9222 connection (verified 2026-10-02: two profiles side by side,
one Chrome process). So switching profile never needs a relaunch or a quit:

1. **No CDP Chrome on :9222** → `CHROME_PROFILE="<profile>" bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh`.
2. **CDP is live but the profile has no window** → open the profile *inside* the
   running Chrome (it hands off to the existing process, nothing closes):
   ```bash
   open -na "Google Chrome" --args --user-data-dir="$CDP_USER_DATA_DIR" \
     --profile-directory="<profile>" --no-first-run --no-default-browser-check "<start url>"
   ```
   This shows one window. Note its targetId — you opened it, so you may close it later.
3. **Then open your background tab** with step 1. It lands in that profile because its
   window is now the last-active one. (Passing `browserContextId` to `createTarget` fails for
   profile contexts. Verified 2026-10-02.)
4. **Verify the account before any work**: ChatGPT `fetch('/api/auth/session')` → `user.email`;
   Magnific: the space loads (not the marketing page). Wrong account → stop.

**Closing = only what you opened.** `Target.closeTarget` (or `page.close()`) on your own
targetIds. **Never** CDP `Browser.close`, `browser.close()`, `browser_close`, or
`osascript … quit` — `Browser.close` shuts every profile's windows, including the
user's own (it closed the user's own windows on 2026-10-02).

### Rules

- **Never** `browser_tabs new`. **Never** `select` a tab you haven't patched in
  step 1. That includes re-selecting after an MCP restart: the patch lives on
  the Page object in the MCP process, so a restarted MCP needs step 1 again.
  To keep the same window, re-adopt it by `targetId` (same loop, no `createTarget`).
- Never `page.bringToFront()`. Never `browser_close`. Never close a tab you didn't open.
- **If your tab closes (by you or the user), MCP silently falls back to one
  of the user's tabs.** Every `browser_*` call would then drive *their* page.
  Before any further step, check that tool results still show your URL as
  `(current)`. If they don't, redo step 1.
- If your tab reports `hidden` (or clicks stall), re-run the two CDP calls
  (`Emulation.setFocusEmulationEnabled` + `Page.setWebLifecycleState active`) on your page.
  Never `select`/`bringToFront` to fix it.
- **Done with the run → leave your tab OPEN** (user, 2026-10-02: "do not close when done, I need
  to review"). The finished chat stays on screen for the user to review. Mark it by setting
  `document.title = '[review] ' + document.title` so it's easy to find. Report its `/c/<id>` URL.
- **Close your previous tab only when you need a new one.** At the start of the next run (or task),
  first close the tab you left open last time: find it by its `#<tag>` / `/c/<id>` / `[review]`
  title, then `await p.close()` on that Page. After that, open the new tab (step 1). Never close a tab
  you didn't open, and never close one the user is still looking at. If the user says they are still
  reviewing it, open the new tab and leave the old one alone. One leftover review tab at a time, not
  a growing pile.
