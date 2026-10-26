// Optional per-session helpers for the Magnific Spaces canvas.
// Inject once via browser_evaluate at the start of a multi-scene loop to cut
// per-scene JS boilerplate; each subsequent evaluate is then a one-liner like
// window.__mag.openPlus(). DOM-mutation calls still need separate
// browser_evaluate ticks so React re-renders between them.
window.__mag = window.__mag || (() => {
  const fire = (el, type, x, y) => el.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, view: window, button: 0, buttons: type==='mouseup'?0:1}));
  const seq = (el) => { const r = el.getBoundingClientRect(); const opts = {bubbles:true,cancelable:true,clientX:r.x+r.width/2,clientY:r.y+r.height/2,view:window,button:0}; ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => el.dispatchEvent(new MouseEvent(t, opts))); };
  return {
    openPlus: () => { const bs = [...document.querySelectorAll('button')].filter(b => { const r = b.getBoundingClientRect(); return r.x>0&&r.x<60&&r.width<60&&r.y>100&&r.y<350; }).sort((a,b) => a.getBoundingClientRect().y - b.getBoundingClientRect().y); bs[0]?.click(); },
    clickMenu: (txt) => { const t = [...document.querySelectorAll('*')].find(el => el.children.length===0 && el.textContent?.trim() === txt); let c = t; for (let i=0;i<5;i++) { c=c.parentElement; if (getComputedStyle(c).cursor==='pointer'||c.tagName==='BUTTON') break; } seq(c); },
    setPrompt: (vgId, txt) => { const ed = document.querySelector(`[data-id="${vgId}"] [contenteditable="true"]`); ed.focus(); document.execCommand('selectAll', false); document.execCommand('insertText', false, txt); },
    zoomFit: () => { document.activeElement?.blur(); const z = [...document.querySelectorAll('button')].find(b => /^\d+%$/.test(b.textContent?.trim()||'')); seq(z); setTimeout(() => { const t = [...document.querySelectorAll('*')].find(el => el.children.length===0 && el.textContent?.trim() === 'Zoom to fit'); let c=t; for (let i=0;i<5;i++) { c=c.parentElement; if (getComputedStyle(c).cursor==='pointer'||c.tagName==='BUTTON') break; } seq(c); }, 50); },
    run: (vgId) => { const n = document.querySelector(`[data-id="${vgId}"]`); const bs = [...n.querySelectorAll('button')].filter(b => !b.disabled); bs[bs.length-1].click(); },
    newestVgId: () => [...document.querySelectorAll('.vue-flow__node')].filter(n => /Video Generator #\d/.test(n.textContent)).pop()?.dataset.id,
  };
})();
