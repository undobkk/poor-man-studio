#!/usr/bin/env python3
"""Minimal CDP client over raw sockets — stdlib only.

Usage: python3 cdp.py <url-substring> <js-expression>
Evaluates the JS in the first matching page target and prints the result.
ponytail: no ws library, no playwright — one Runtime.evaluate is all we need.
"""
import base64, json, os, socket, struct, sys, urllib.request


def targets():
    with urllib.request.urlopen(f"http://127.0.0.1:{os.environ.get('CDP_PORT', '9222')}/json/list", timeout=5) as r:
        return json.load(r)


class WS:
    def __init__(self, url):
        host_port, path = url[5:].split("/", 1)
        host, port = host_port.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.s.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        assert b"101" in buf.split(b"\r\n")[0], buf[:200]
        self.rest = buf.split(b"\r\n\r\n", 1)[1]

    def _recv(self, n):
        while len(self.rest) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise EOFError
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        n = len(data)
        hdr = b"\x81"
        if n < 126:
            hdr += struct.pack("!B", n | 0x80)
        elif n < 65536:
            hdr += struct.pack("!BH", 126 | 0x80, n)
        else:
            hdr += struct.pack("!BQ", 127 | 0x80, n)
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.s.sendall(hdr + mask + masked)

    def recv(self):
        payload = b""
        while True:
            b0, b1 = self._recv(2)
            fin, opcode = b0 & 0x80, b0 & 0x0F
            ln = b1 & 0x7F
            if ln == 126:
                ln = struct.unpack("!H", self._recv(2))[0]
            elif ln == 127:
                ln = struct.unpack("!Q", self._recv(8))[0]
            payload += self._recv(ln)
            if fin:
                break
        return json.loads(payload.decode())


def find_page(selector):
    """Match a page target by exact target id, else by URL substring.

    Several tabs of the same site are usually open (one per Chrome profile),
    and matching on URL alone silently picks whichever is first — which is how
    a job ends up driving the wrong account. Pin the target id when it matters.
    """
    pages = [t for t in targets() if t.get("type") == "page"]
    for t in pages:
        if t.get("id") == selector:
            return t
    for t in pages:
        if selector in t.get("url", ""):
            return t
    raise LookupError(f"no page target matching {selector!r}")


def evaluate(url_sub, expr):
    page = find_page(url_sub)
    ws = WS(page["webSocketDebuggerUrl"])
    ws.send({
        "id": 1, "method": "Runtime.evaluate",
        "params": {"expression": expr, "returnByValue": True, "awaitPromise": True},
    })
    while True:
        msg = ws.recv()
        if msg.get("id") == 1:
            res = msg.get("result", {})
            if "exceptionDetails" in res:
                return "JS ERROR: " + json.dumps(res["exceptionDetails"])[:500]
            return res.get("result", {}).get("value")


if __name__ == "__main__":
    print(evaluate(sys.argv[1], sys.argv[2]))


class Session:
    """Several commands over ONE connection.

    DOM node ids are scoped to the connection that produced them, so a
    getDocument on one socket and a querySelector on the next always fails with
    "Could not find node with given id". Anything touching node ids has to
    share a session.
    """

    def __init__(self, selector):
        self.ws = WS(find_page(selector)["webSocketDebuggerUrl"])
        self._id = 0

    def send(self, method, params=None):
        self._id += 1
        mine = self._id
        self.ws.send({"id": mine, "method": method, "params": params or {}})
        while True:
            msg = self.ws.recv()
            if msg.get("id") == mine:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error'].get('message')}")
                return msg.get("result", {})


def command(url_sub, method, params=None):
    """Send an arbitrary CDP command to the matching page target."""
    page = find_page(url_sub)
    ws = WS(page["webSocketDebuggerUrl"])
    ws.send({"id": 1, "method": method, "params": params or {}})
    while True:
        msg = ws.recv()
        if msg.get("id") == 1:
            return msg
