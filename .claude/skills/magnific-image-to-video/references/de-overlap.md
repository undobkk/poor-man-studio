# De-overlapping stacked nodes ("subtree intercepts pointer events")

Zoom-to-fit *can* stack a new Video Generator on top of its source image, in which case `browser_drag` fails with `<div ...> subtree intercepts pointer events`. In recent Magnific builds this doesn't seem to happen — five connections in a row went through cleanly without any node-shuffling. So:

- **First drag attempt: don't pre-shuffle.** Just try `browser_drag` after Zoom-to-fit.
- **Only if it errors with "subtree intercepts pointer events"** drag the Video Gen node body down ~600 px and re-Zoom-to-fit. Bare `.dragTo()` on the node body **does not** move Vue Flow nodes; you have to synthesise the full pointer/mouse sequence on the element at the start point.

```js
const vg = document.querySelector('[data-id="<video-gen-id>"]');
const r = vg.getBoundingClientRect();
const sx = r.x + r.width * 0.7, sy = r.y + 15;          // near top of node body
const ex = sx, ey = sy + 600;                           // 600px down
const fire = (el, type, x, y) => el.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, view: window, button: 0, buttons: type==='mouseup'?0:1}));
const firePtr = (el, type, x, y) => el.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, view: window, pointerId: 1, pointerType: 'mouse', button: 0, buttons: type==='pointerup'?0:1}));
const startEl = document.elementFromPoint(sx, sy);
firePtr(startEl, 'pointerdown', sx, sy); fire(startEl, 'mousedown', sx, sy);
for (let i = 1; i <= 20; i++) {
  const x = sx + (ex-sx)*i/20, y = sy + (ey-sy)*i/20;
  firePtr(document, 'pointermove', x, y); fire(document, 'mousemove', x, y);
}
firePtr(document, 'pointerup', ex, ey); fire(document, 'mouseup', ex, ey);
```

Then re-run Zoom-to-fit so the now-spread-out graph fits again.
