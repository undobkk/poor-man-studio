# Creating a fresh Magnific Space

**Also make a new Space when the current board goes unstable** — clicks timing
out on `visible, enabled and stable` after you've already re-fronted the tab,
an add palette that won't open, or console errors piling up. Don't grind on a
wedged board and don't bother with a new *page* in the same Space (it shares the
same wedged app state). Creating a Space takes ~5 seconds and is always clean.

When the user says "open a new space", "make a new space", "start fresh", or just gives you images without a URL after a prior dirty session, don't ask — make one. The path:

1. Navigate to the project page (not a specific space):
   `mcp__playwright__browser_navigate` → `https://www.magnific.com/app/projects/<project-uuid>` (the user's main project; you can grab the UUID from the breadcrumb of any space they've shown you before, or from the project landing page).
2. Click the **Add** button in the top-right of the project page (older builds labelled it `Create`). It opens a popover with options Folder / Space / Image / Video / Audio / 3D.
3. Click **Space**. Magnific redirects the tab to `magnific.com/app/spaces/<new-uuid>?tab=blank` within a couple of seconds.
4. Note the new UUID from the URL — that's the space you'll be operating on for the rest of the flow.

```js
// Step 2 + 3 in one shot — open Create popover then click Space
const fire = (el) => {
  const r = el.getBoundingClientRect();
  const opts = {bubbles: true, cancelable: true, clientX: r.x + r.width/2, clientY: r.y + r.height/2, view: window, button: 0};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => el.dispatchEvent(new MouseEvent(t, opts)));
};
fire(Array.from(document.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Create'));
// Then in a second evaluate, after the popover renders:
fire(Array.from(document.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Space'));
```

A fresh space has no node history, so the model picker defaults to "Auto" (not Kling 2.5) and the aspect ratio defaults to 16:9 — see step 4b of the main SKILL.md. Both are still sticky once you set them on the first Video Generator.
