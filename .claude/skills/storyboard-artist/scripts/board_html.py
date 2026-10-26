#!/usr/bin/env python3
"""Live contact board — one HTML file that reads the panels off disk.

The working companion to the PDF. The PDF is a deliverable: you rebuild it when
you hand it to someone. This is for iterating, and it has no rebuild step at
all — the page points at the PNGs, so regenerating a frame and hitting refresh
shows the new frame. Leave it open in a browser tab while you work.

Usage:
    python3 board_html.py spec.json out.html [--open]

Click a panel to enlarge it. Panels whose art is a TO BE DRAWN card are dimmed
so the holes stay visible at a glance.
"""
import argparse
import html
import json
import os
import subprocess

CSS = """
:root { --ink:#111; --muted:#6e6e74; --rule:#dcdce2; --accent:#b71c1c; --bg:#fff; --vo:#8a6100; }
* { box-sizing: border-box; }
body { margin:0; padding:24px 28px; background:var(--bg); color:var(--ink);
       font:14px/1.45 "Helvetica Neue",Helvetica,Arial,"Sukhumvit Set",sans-serif; }
header { border-bottom:2px solid var(--ink); padding-bottom:10px; margin-bottom:22px;
         display:flex; justify-content:space-between; align-items:flex-end; gap:20px; }
h1 { font-size:22px; margin:0; letter-spacing:.2px; }
.sub { color:var(--muted); font-size:13px; margin-top:3px; }
.meta { color:var(--muted); font-size:12px; text-align:right; white-space:nowrap; }
.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(330px,1fr)); gap:26px 22px; }
figure { margin:0; }
figure.todo { opacity:.5; }
img { width:100%; aspect-ratio:16/9; object-fit:cover; display:block;
      border:2px solid var(--ink); cursor:zoom-in; background:#f4f4f6; }
.hd { display:flex; align-items:baseline; gap:8px; margin:7px 0 2px; }
.num { font-size:20px; font-weight:700; }
.slug, .shot { color:var(--muted); font-size:12px; font-weight:700; }
dl { margin:6px 0 0; display:grid; grid-template-columns:max-content 1fr; gap:2px 8px; }
dt { color:var(--muted); font-size:10px; font-weight:700; text-transform:uppercase;
     padding-top:2px; }
dd { margin:0; font-size:12.5px; }
dd.cont { color:var(--accent); }
dd.vo   { color:var(--vo); }
dd.script { font-style:italic; white-space:normal; }
.tr { color:var(--accent); font-weight:700; font-size:11px; margin-top:5px; }
#lb { position:fixed; inset:0; background:rgba(0,0,0,.88); display:none;
      align-items:center; justify-content:center; cursor:zoom-out; z-index:9; }
#lb img { max-width:94vw; max-height:94vh; width:auto; aspect-ratio:auto;
          object-fit:contain; border:0; }
@media (prefers-color-scheme:dark){
  :root { --ink:#eee; --muted:#9a9aa2; --rule:#3a3a42; --accent:#ff6b6b; --bg:#141416; --vo:#ffd64a; }
}
"""

JS = """
const lb = document.getElementById('lb'), lbi = lb.querySelector('img');
document.querySelectorAll('.grid img').forEach(i => i.onclick = () => {
  lbi.src = i.src; lb.style.display = 'flex';
});
lb.onclick = () => lb.style.display = 'none';
addEventListener('keydown', e => { if (e.key === 'Escape') lb.style.display = 'none'; });
"""

FIELDS = [("script", "Script", "script"), ("visual", "Visual", ""), ("action", "Action", ""),
          ("key_message", "Key", ""), ("voiceover", "VO", "vo"),
          ("sfx", "SFX", ""), ("ambient", "Amb", ""),
          ("note", "Cont.", "cont")]


def build(spec, out_path):
    g = spec
    rows = []
    for p in g["panels"]:
        src = os.path.abspath(p["image"])
        todo = ".todo." in src
        dl = []
        for key, label, cls in FIELDS:
            v = (p.get(key) or "").strip()
            if not v or v == "-":
                continue
            body = html.escape(v).replace("\n", "<br>") if key == "script" else html.escape(v)
            dl.append(f'<dt>{label}</dt><dd class="{cls}">{body}</dd>')
        tr = p.get("transition_after")
        rows.append(f"""<figure class="{'todo' if todo else ''}">
<img loading="lazy" src="file://{html.escape(src)}" alt="panel {p['number']}">
<div class="hd"><span class="num">{html.escape(str(p['number']))}</span>
<span class="slug">{html.escape(p.get('slug',''))}</span></div>
<div class="shot">{html.escape(' · '.join(str(x) for x in
   (p.get('shot'), p.get('camera'), p.get('duration')) if x))}</div>
<dl>{''.join(dl)}</dl>
{f'<div class="tr">&gt;&gt; {html.escape(tr)}</div>' if tr else ''}
</figure>""")

    doc = f"""<!doctype html><meta charset="utf-8">
<title>{html.escape(g.get('production','Storyboard'))}</title>
<style>{CSS}</style>
<header>
  <div><h1>{html.escape(g.get('production','Storyboard'))}</h1>
       <div class="sub">{html.escape(g.get('subtitle',''))}</div></div>
  <div class="meta">{html.escape(g.get('sequence','')) } &nbsp;·&nbsp;
       {html.escape(g.get('format',''))} &nbsp;·&nbsp;
       {html.escape(g.get('version',''))} &nbsp;·&nbsp;
       {len(g['panels'])} panels</div>
</header>
<div class="grid">{''.join(rows)}</div>
<div id="lb"><img alt=""></div>
<script>{JS}</script>"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)
    return len(g["panels"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--open", action="store_true", help="open it when done")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(a.spec))
    for p in spec["panels"]:
        if not os.path.isabs(p["image"]):
            p["image"] = os.path.join(base, p["image"])
    n = build(spec, a.out)
    print(f"wrote {os.path.abspath(a.out)} — {n} panels (refresh to see new art)")
    if a.open:
        subprocess.run(["open", a.out])
