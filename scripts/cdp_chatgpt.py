"""Minimal CDP driver for the ChatGPT web UI.
Fallback for when the Playwright MCP server is down. Same flow as the
gpt-image-web-ui skill: own tab, attach refs, prompt, poll, download.
"""
import json, os, time, urllib.request, websocket

CDP = f"http://127.0.0.1:{os.environ.get('CDP_PORT', '9222')}"

def _http(path, method="GET"):
    r = urllib.request.Request(CDP + path, method=method)
    return json.load(urllib.request.urlopen(r, timeout=10))

class Tab:
    def __init__(self, url="about:blank"):
        t = _http(f"/json/new?{urllib.parse.quote(url, safe=':/?=&')}", "PUT")
        self.id = t["id"]
        self.ws = websocket.create_connection(t["webSocketDebuggerUrl"],
                                              timeout=180, max_size=None,
                                              suppress_origin=True)
        self._i = 0
        self.send("Runtime.enable"); self.send("Page.enable"); self.send("DOM.enable")

    def send(self, method, **params):
        self._i += 1
        self.ws.send(json.dumps({"id": self._i, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self._i:
                if "error" in m: raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    def go(self, url):
        self.send("Page.navigate", url=url)
        for _ in range(60):
            time.sleep(0.5)
            if self.js("document.readyState") == "complete": return
        raise TimeoutError("navigate")

    def js(self, expr, await_promise=False):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=True,
                      awaitPromise=await_promise, userGesture=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("text"))
        return r["result"].get("value")

    def objid(self, expr):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=False)
        return r["result"].get("objectId")

    def upload(self, selector, paths):
        oid = self.objid(f"document.querySelector({selector!r})")
        if not oid: raise RuntimeError(f"no element {selector}")
        self.send("DOM.setFileInputFiles", files=paths, objectId=oid)

    def close(self):
        try: self.ws.close()
        finally: _http(f"/json/close/{self.id}")

import urllib.parse

def attach(tab_id):
    t = Tab.__new__(Tab)
    ws = [x for x in _http("/json/list") if x["id"] == tab_id][0]["webSocketDebuggerUrl"]
    t.ws = websocket.create_connection(ws, timeout=180, max_size=None, suppress_origin=True)
    t.id, t._i = tab_id, 0
    t.send("Runtime.enable"); t.send("Page.enable"); t.send("DOM.enable")
    return t

def dismiss_modal(t):
    t.js("Array.from(document.querySelectorAll('button'))"
         ".find(x=>/got it/i.test(x.innerText||''))?.click()")

def type_into(t, selector, text):
    t.js(f"document.querySelector({selector!r}).focus()")
    t.send("Input.insertText", text=text)
