#!/usr/bin/env python3
"""Generate one storyboard frame through the ChatGPT web UI over raw CDP.

Text-first by design: no previously *generated* frame is attached as a style
anchor, because a rejected frame then re-seeds everything after it. The look
travels in the prompt (see SKILL.md "Generating frames").

`--ref` is the deliberate exception, for approved source art only — a client's
character sheet, a board the client signed off, a photograph for likeness.
Matching an established character's face is the one job words reliably lose to
a reference image.

Usage:
    python3 gen_frame.py prompts.json <panel-id> out.png [--tab A,B,C]

--tab accepts several targets. On an account-level block (image quota) the run
fails over to the next one, so a long batch rolls onto a second account instead
of stopping at the cap. Pass CDP target ids, not URL substrings, when more than
one profile has a ChatGPT tab open — a URL match silently picks whichever comes
first, which is how a job ends up driving the wrong account.

Exits non-zero with a readable reason on quota exhaustion or a refusal, rather
than polling until timeout — a blocked account and a slow render look identical
to a naive poller, and the difference matters a lot to whoever is waiting.
"""
import argparse
import base64
import json
import os
import re
import sys
import time

import cdp

# Page states that mean "no image is coming" — poll forever otherwise.
BLOCKERS = [
    (r"hit the Free plan limit|unavailable until usage resets|"
     r"You've reached your .{0,30}limit|limit resets in \d+ (hour|minute)|"
     r"couldn'?t generate the edited|couldn'?t generate .{0,40}right now", "image quota exhausted for this account"),
    (r"I can'?t (help with|create|generate)|unable to (create|generate)|"
     r"violates? (our|the) (content|usage) polic|"
     r"may violate our guardrails|similarity to third-party content",
     "model refused the prompt (guardrail)"),
    (r"Something went wrong|network error|try again later", "transient UI error"),
]


class Blocked(Exception):
    """No image is coming from this account/tab — try another or stop."""

    def __init__(self, reason, lines):
        super().__init__(reason)
        self.reason, self.lines = reason, lines

    # Both a capped account and a dead tab are "this target cannot serve the
    # request" — another account can. A content refusal is not.
    failover = property(lambda self: "quota" in self.reason
                        or "unresponsive" in self.reason)


# A hung tab does not refuse — it just stops answering, and every layer above
# waits politely: the CDP socket blocks for its own timeout, ev() retries that
# several times, and new_chat() loops on ev(). Stacked up, one dead tab can
# hold a run for many minutes and never reach the failover. DEADLINE is the
# backstop: one wall-clock budget for the whole attempt on a tab.
DEADLINE = 240


def ev(tab, expr, tries=3):
    for _ in range(tries):
        try:
            return cdp.evaluate(tab, expr)
        except Exception:
            time.sleep(1.0)
    return None


class Clock:
    """Wall-clock budget for one tab attempt."""

    def __init__(self, seconds=DEADLINE):
        self.until = time.time() + seconds

    def check(self, where):
        if time.time() > self.until:
            raise Blocked(f"tab unresponsive — no progress in {where}", [])


def new_chat(tab, clock):
    ev(tab, "location.href = 'https://chatgpt.com/'")
    for _ in range(40):
        clock.check("opening a new chat")
        time.sleep(1)
        if ev(tab, "!!document.querySelector('#prompt-textarea, [contenteditable=\"true\"]')"):
            time.sleep(1.5)
            return
    raise Blocked("composer never appeared — tab logged out or wedged", [])


def attach(tab, paths, clock):
    """Put files on the composer's hidden file input.

    The "Add photos & files" menu item does not reliably open a chooser we can
    drive, so skip the menu and set the input directly, then wait for the
    thumbnail to settle before typing — sending while the upload is still in
    flight silently drops the attachment.
    """
    s = cdp.Session(tab)
    s.send("DOM.enable")
    root = s.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    nid = 0
    for sel in ('input[type="file"][accept^="image"]', 'input[type="file"]'):
        nid = s.send("DOM.querySelector", {"nodeId": root, "selector": sel}).get("nodeId")
        if nid:
            break
    if not nid:
        raise RuntimeError("no file input on the page")
    # ONE FILE AT A TIME. Handing the input several files attaches only the first one (verified
    # 2026-10-16): every multi-reference send before this fix uploaded a single image, so character
    # sheets never reached the model. Add each file, wait for its thumbnail, then add the next.
    count_js = """(() => [...(document.querySelector('form') || document).querySelectorAll('img')]
                   .filter(i => /^(blob:|data:image)/.test(i.src || '') && i.naturalWidth > 0).length)()"""
    if re.search(r"limit for file|reached the limit", ev(tab, "document.body.innerText") or "", re.I):
        raise Blocked("ChatGPT file-attachment limit reached: uploads would be dropped", [])
    for k, path in enumerate(paths, 1):
        root = s.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]   # input re-renders after each add
        nid = 0
        for sel in ('input[type="file"][accept^="image"]', 'input[type="file"]'):
            nid = s.send("DOM.querySelector", {"nodeId": root, "selector": sel}).get("nodeId")
            if nid:
                break
        if not nid:
            raise RuntimeError("no file input on the page")
        s.send("DOM.setFileInputFiles", {"files": [path], "nodeId": nid})
        for _ in range(40):
            clock.check(f"waiting for attachment {k}/{len(paths)}")
            time.sleep(1)
            if (ev(tab, count_js) or 0) >= k:
                break
            if re.search(r"limit for file|reached the limit", ev(tab, "document.body.innerText") or "", re.I):
                raise Blocked("ChatGPT file-attachment limit reached: uploads would be dropped", [])
        else:
            raise RuntimeError(f"attachment {k} of {len(paths)} ({os.path.basename(path)}) never appeared")
        if re.search(r"limit for file|reached the limit", ev(tab, "document.body.innerText") or "", re.I):
            raise Blocked("ChatGPT file-attachment limit reached: uploads would be dropped", [])
    time.sleep(3)      # let the last upload settle before typing
    n = ev(tab, count_js) or 0
    if n < len(paths):
        raise RuntimeError(f"only {n} of {len(paths)} attachments are in the composer")


def verify_sent_refs(tab, prompt, want):
    """After sending, count the reference images in this run's own message. A reference that never
    arrived means the model is drawing characters without their sheets: stop, do not wait for an image.
    A background tab may not redraw after Send (blank 'Where should we begin?'): reload the chat once."""
    js = """(() => [...(document.querySelector('main') || document).querySelectorAll('img')]
              .filter(i => /^User attachment/i.test(i.alt || '') || (/^(blob:|data:image)/.test(i.src || '') && !/^Generated image/.test(i.alt || ''))).length)()"""
    got = 0
    for i in range(30):
        time.sleep(1.5)
        got = ev(tab, js) or 0
        if got >= want:
            return
        if i in (8, 20):                      # stale render: reload the conversation and look again
            url = ev(tab, "location.href") or ""
            if "/c/" in url:
                cdp.command(tab, "Page.navigate", {"url": url})
                time.sleep(6)
                for t in (tab,):
                    cdp.command(t, "Emulation.setFocusEmulationEnabled", {"enabled": True})
                    cdp.command(t, "Page.setWebLifecycleState", {"state": "active"})
    raise Blocked(f"only {got} of {want} reference images are in the sent message: sheets did not reach the model", [])


def send(tab, prompt):
    ev(tab, "document.querySelector('#prompt-textarea, [contenteditable=\"true\"]').focus()")
    time.sleep(0.4)
    cdp.command(tab, "Input.insertText", {"text": prompt})
    time.sleep(1.2)
    got = ev(tab, "document.querySelector('#prompt-textarea, [contenteditable=\"true\"]').innerText.length") or 0
    if got < 40:
        raise RuntimeError(f"prompt did not land in the composer (len={got})")
    clicked = ev(tab, """(() => {
      const b = document.querySelector('[data-testid="send-button"], main button[aria-label="Send"]')
             || document.querySelector('button[aria-label*="Send"]');
      if (!b) return 'nobutton';
      b.click(); return 'clicked';
    })()""")
    if clicked != "clicked":
        raise RuntimeError(f"send failed: {clicked}")
    # Remember which conversation this prompt went into. These tabs are shared
    # with whoever else is using the browser, and "the last generated image on
    # the page" is whatever finished most recently — which may belong to
    # someone else's chat entirely. Pinning the URL is what stops this run
    # downloading another project's artwork.
    for _ in range(20):
        time.sleep(1)
        url = ev(tab, "location.href") or ""
        if "/c/" in url:
            return url
    return ""


def check_blocked(tab):
    # Read the conversation region only. document.body.innerText also contains
    # the sidebar's chat titles and the free-tier upgrade CTA, both of which
    # match these patterns permanently — scoping to <main> is what keeps a
    # working account from being reported as blocked.
    text = ev(tab, """(() => {
      const m = document.querySelector('main');
      return m ? m.innerText : document.body.innerText;
    })()""") or ""
    tail = text[-2500:]
    for pattern, reason in BLOCKERS:
        if re.search(pattern, tail, re.I):
            return reason, tail.strip().splitlines()[-3:]
    return None, None


def _cid(url):
    """The /c/<id> conversation id, or "" — the stable part of the URL."""
    m = re.search(r"/c/([0-9a-fA-F-]+)", url or "")
    return m.group(1) if m else ""


def prompt_is_on_page(tab, prompt):
    """Confirm the page still shows THIS run's prompt before trusting an image.

    Pinning the conversation URL is not enough on its own: a tab can be
    navigated after the image lands, and the poller then downloads whatever
    picture is on screen. Matching a distinctive slice of the prompt text is
    the check that actually catches a swapped conversation.
    """
    text = " ".join((ev(tab, """(() => {
      const m = document.querySelector('main');
      return m ? m.innerText : document.body.innerText;
    })()""") or "").split())
    return any(p in text for p in _probes(prompt))


def _probes(prompt):
    """Start and middle slices: a long message shows its start but hides the middle behind 'Show more'."""
    flat = " ".join(prompt.split())
    return [flat[:70], _probe(prompt)]


def _probe(prompt):
    """A distinctive slice of the prompt. The opening words are generic
    ("Image 1 is ...") and match other agents' prompts on the same account,
    which is how a different project's image got onto a board (2026-10-16).
    The middle of the prompt is specific to this panel."""
    flat = " ".join(prompt.split())
    mid = len(flat) // 2
    return flat[mid:mid + 60]


def wait_image(tab, prompt, timeout=600, chat_url=""):
    time.sleep(20)
    waited, dead = 20, 0
    while waited < timeout:
        # Only an image that comes AFTER this run's own user message counts.
        # Another agent on the same account can put its conversation in front
        # of this tab; its images must never be downloaded as ours.
        state = ev(tab, """(() => {
          const probes = %s;
          const flat = t => (t || '').split(/\\s+/).join(' ');
          const has = t => probes.some(p => flat(t).includes(p));
          const stop = document.querySelector('[data-testid="stop-button"], button[aria-label*="Stop"]');
          // No stable turn markup on current builds: the deepest element whose
          // text holds the probe is this run's own message.
          const root = document.querySelector('main') || document.body;
          const pick = sel => [...root.querySelectorAll(sel)]
              .filter(u => has(u.innerText)).at(-1);
          const mine = pick('.whitespace-pre-wrap') || pick('div, p');
          const imgs = !mine ? [] : [...document.querySelectorAll('img')]
              .filter(i => /^Generated image/.test(i.alt||'') && i.naturalWidth > 500)
              .filter(i => mine.compareDocumentPosition(i) & Node.DOCUMENT_POSITION_FOLLOWING);
          return JSON.stringify({stop: !!stop, n: imgs.length, mine: !!mine,
                                 src: imgs.length ? imgs[imgs.length-1].src : null});
        })()""" % json.dumps(_probes(prompt)))
        if state is None:
            # The tab stopped answering CDP entirely. Left alone this looks
            # identical to a slow render and burns the whole timeout before
            # failing over, so treat a run of dead polls as a dead target.
            dead += 1
            if dead >= 4:
                raise Blocked("tab unresponsive — renderer hung", [])
            time.sleep(8)
            waited += 8
            continue
        dead = 0
        st = json.loads(state or '{"stop":false,"n":0,"src":null}')
        if chat_url:
            now = ev(tab, "location.href") or ""
            # Compare conversation IDs, not whole URLs, and allow one re-pin
            # early on. ChatGPT swaps the provisional /c/ id for the final one
            # (and tacks on query params) seconds after the first message, so a
            # strict !== on href aborts the run against its own tab while the
            # image is still rendering. After the settle window the id is
            # stable, and a change then really is someone else driving the tab.
            here, mine = _cid(now), _cid(chat_url)
            if here and mine and here != mine:
                if waited <= 60:
                    chat_url = now          # provisional id settled — re-pin
                else:
                    raise Blocked(
                        "tab navigated away from this run's conversation — "
                        "someone else is using it", [now[:80]])
        if st["n"] > 0 and not st["stop"]:
            return st["src"]
        if not st["stop"]:
            # Nothing rendering and nothing rendered — check for a hard stop
            # before sleeping again, so a blocked account fails in seconds.
            reason, lines = check_blocked(tab)
            if reason:
                raise Blocked(reason, lines or [])
        time.sleep(8)
        waited += 8
    raise Blocked("timed out with no image and no error on the page", [])


def download(tab, src, out_path, tries=4):
    """Fetch the finished image, retrying a transient CDN failure.

    The image already exists in the conversation at this point, so a 500 from
    the asset host is worth retrying — throwing the frame away and generating
    it again would burn quota to reproduce something we already have.
    """
    last = None
    for i in range(tries):
        try:
            return _download_once(tab, src, out_path)
        except Blocked as e:
            last = e
            if i < tries - 1:
                time.sleep(4 + 4 * i)
    raise last


def _download_once(tab, src, out_path):
    b64 = ev(tab, f"""(async () => {{
      const r = await fetch({json.dumps(src)});
      const b = await r.blob();
      return await new Promise(res => {{
        const fr = new FileReader();
        fr.onload = () => res(fr.result.split(',')[1]);
        fr.readAsDataURL(b);
      }});
    }})()""")
    if not b64:
        raise RuntimeError("image download returned nothing")
    data = base64.b64decode(b64)
    # The CDN sometimes answers an image URL with a JSON error body. Decoded and
    # written blind, that lands on disk as a "PNG" the whole pipeline then
    # believes in — the run reports success and the corruption only surfaces
    # later. Check the magic bytes before this counts as a frame.
    if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"
            or data[:4] == b"RIFF"):
        head = data[:120].decode("utf-8", "replace")
        raise Blocked(f"download was not an image ({len(data)} bytes)", [head])
    with open(out_path, "wb") as f:
        f.write(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts")
    ap.add_argument("panel_id")
    ap.add_argument("out")
    ap.add_argument("--tab", default="chatgpt.com",
                    help="comma-separated CDP target ids; failover in order")
    ap.add_argument("--prev", default="",
                    help="previous accepted shot of the same scene, for location continuity (attached last)")
    ap.add_argument("--ref", action="append", default=[],
                    help="approved source art to attach for likeness "
                         "(character sheet, signed-off board). Never a frame "
                         "this pipeline generated.")
    a = ap.parse_args()

    prompt = json.load(open(a.prompts))[a.panel_id]
    # Scene-cast sheets written by panel_prompts.py go first, matching the role lines in the prompt;
    # --ref extras follow, and --prev (the previous accepted shot) goes last with its own role line.
    rj = re.sub(r"\.json$", "", a.prompts) + ".refs.json"
    sheets = json.load(open(rj)).get(a.panel_id, []) if os.path.exists(rj) else []
    a.ref = sheets + a.ref
    if a.prev:
        a.ref.append(a.prev)
        prompt = (f"Image {len(a.ref)} is the previous shot of this film: continue its art style exactly (render "
                  "quality, shading, palette, lighting and colour grade) so the shots cut together; if it is the "
                  "same scene, also keep its location, set dressing and props. Do NOT copy its framing, and take "
                  "every character's design from their turnaround sheets, not from it. ") + prompt
    tabs = [t.strip() for t in a.tab.split(",") if t.strip()]
    last = None
    for i, tab in enumerate(tabs):
        try:
            print(f"[{a.panel_id}] new chat (tab {i + 1}/{len(tabs)})", flush=True)
            clock = Clock()
            new_chat(tab, clock)
            if a.ref:
                refs = [os.path.abspath(r) for r in a.ref]
                print(f"[{a.panel_id}] attaching {len(refs)} ref(s)", flush=True)
                attach(tab, refs, clock)
            print(f"[{a.panel_id}] sending ({len(prompt)} chars)", flush=True)
            chat_url = send(tab, prompt)
            if a.ref:
                verify_sent_refs(tab, prompt, len(a.ref))
            print(f"[{a.panel_id}] waiting", flush=True)
            src = wait_image(tab, prompt, chat_url=chat_url)
            if not prompt_is_on_page(tab, prompt):
                raise Blocked("tab no longer shows this run's prompt — "
                              "refusing to download another conversation's image", [])
            download(tab, src, a.out)
            print(f"[{a.panel_id}] saved {a.out}", flush=True)
            return
        except Blocked as e:
            last = e
            print(f"[{a.panel_id}] blocked on tab {i + 1}: {e.reason}", flush=True)
            # A refusal follows the prompt, not the account — another account
            # will refuse it too, so only a quota block is worth failing over.
            if not e.failover:
                break
        except Exception as e:
            # A wedged tab throws a raw TimeoutError out of new_chat/attach/send,
            # not a Blocked — uncaught it kills the process and the panel never
            # reaches the healthy tab. Any non-Blocked failure here is "this
            # target cannot serve the request", which is exactly a failover.
            last = Blocked(f"{type(e).__name__}: {e}", [])
            print(f"[{a.panel_id}] tab {i + 1} errored ({type(e).__name__}) "
                  f"— failing over", flush=True)
    raise SystemExit(f"BLOCKED: {last.reason}\n  " + "\n  ".join(last.lines))


if __name__ == "__main__":
    main()
