# Re-running an already-completed Video Generator

The completed-clip viewer has a different button layout than the empty input form, and the rerun button is gated behind hover. Pattern:

1. **Hover the node** to expose the rerun controls. The `#cdn-reimagine` SVG only enters the DOM after a pointer-enter event on the node.
   ```
   mcp__playwright__browser_hover  →  [data-id="<video-gen-id>"]
   ```
2. **Edit the prompt** via the same `contenteditable` route as the first time (`selectAll` + `insertText`).
3. **Click the run button again.** On the current build (Chrome 153, 2026-09)
   there is NO `#cdn-reimagine` button: the completed node keeps the same
   `[data-cy="workflow-run-icon-button"]` (an `infinity` glyph) and clicking it
   re-runs with whatever prompt is in the editable now. Hovering is not needed
   for this button.
   ```js
   const node = document.querySelector('[data-id="<video-gen-id>"]');
   node.querySelector('[data-cy="workflow-run-icon-button"]').click();
   ```
   Sprite hrefs are now absolute (`/svg-sprite/sprite/<hash>.svg#infinity`), so
   match on `data-cy` or on the fragment after `#`, never on a bare `#cdn-*`
   string. The older `#cdn-reimagine` path below is kept only for old builds.

   Legacy build:
   ```js
   const reimagine = Array.from(node.querySelectorAll('button')).find(b =>
     b.querySelector('svg use')?.getAttribute('xlink:href') === '#cdn-reimagine'
   );
   reimagine.click();
   ```
4. The previous output stays in a per-node carousel (visible as `02/02`, `03/03`, etc. in the node text). Nothing is lost on regenerate — the user can scrub back to older versions via the `#cdn-next-small` arrows.

Caveat: if the prior generation is still in queue when you try to rerun, `#cdn-reimagine` won't be in the DOM yet. Re-poll the node status with the sanity-check query (step 5 of SKILL.md) and wait for the queue text to disappear before hovering.
