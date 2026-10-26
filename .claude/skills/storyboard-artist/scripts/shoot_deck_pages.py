import cdp, base64, json, os, re, sys, time
URL='DAHUCDtuZ2k'
OUT=sys.argv[1] if len(sys.argv) > 1 else 'output/deck-pages'
os.makedirs(OUT, exist_ok=True)
PG = r"""(() => { const m = document.body.innerText.match(/หน้า\s*\n?(\d+)\s*\/\s*(\d+)/); return m ? m[1]+'/'+m[2] : '?'; })()"""
BOUNDS = r"""(() => { let best=null;
  document.querySelectorAll('div').forEach(el=>{ const b=el.getBoundingClientRect();
    if(b.width>350&&b.height>150){ const r=b.width/b.height;
      if(r>1.6&&r<1.85&&(!best||b.width>best.w)) best={x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)};}});
  return JSON.stringify(best); })()"""

def wheel(dy, n=1):
    for _ in range(n):
        for attempt in range(3):
            try:
                cdp.command(URL,'Input.dispatchMouseEvent',
                    {'type':'mouseWheel','x':470,'y':430,'deltaX':0,'deltaY':dy,
                     'button':'none','clickCount':0}); break
            except Exception: time.sleep(1)

def ev(expr):
    for attempt in range(4):
        try: return cdp.evaluate(URL, expr)
        except Exception: time.sleep(1.5)
    return None

# to the top
for i in range(18):
    wheel(-1500, 12); time.sleep(0.4)
time.sleep(3)

shot = {}
for step in range(80):
    pg = ev(PG) or '?'
    if '/' not in pg: time.sleep(1); continue
    n, tot = pg.split('/')
    if n not in shot:
        b = json.loads(ev(BOUNDS) or 'null')
        if b:
            for attempt in range(3):
                try:
                    m = cdp.command(URL,'Page.captureScreenshot',
                        {'format':'png','clip':{'x':b['x'],'y':b['y'],'width':b['w'],
                                                'height':b['h'],'scale':2}})
                    data = m['result']['data']
                    open(f"{OUT}/page-{int(n):02d}.png",'wb').write(base64.b64decode(data))
                    shot[n]=True
                    print(f"shot page {n}/{tot}", flush=True); break
                except Exception as e:
                    print(f"  retry p{n}: {type(e).__name__}", flush=True); time.sleep(2)
    if n == tot: break
    wheel(800); time.sleep(1.0)
print("captured", len(shot), "pages")
