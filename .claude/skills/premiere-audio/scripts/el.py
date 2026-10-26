#!/usr/bin/env python3
"""ElevenLabs CLI for SFX / BGM / voice-over takes (stdlib only). API checked 2026-10-26.

  el.py sfx   "glass shattering on concrete" out.mp3 [--seconds 1.5] [--loop] [--influence 0.3] [--takes 3]
  el.py music "tense dark synth drone, slow" out.mp3 [--ms 10000] [--vocals] [--takes 2]
  el.py music --plan plan.json out.mp3            # composition_plan {"chunks": [...]}, music_v2_5
  el.py tts   VOICE_ID "[whispers] Not yet..." out.mp3 [--model eleven_v4] [--takes 2]
  el.py stt   take.mp3                            # print what scribe_v2 hears (check a take)
  el.py voices [search]                           # list voice ids

--takes N writes out-1.mp3 .. out-N.mp3. Key: $ELEVENLABS_API_KEY or ~/.config/elevenlabs/key.
"""
import argparse, json, os, sys, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

API = "https://api.elevenlabs.io"
FMT = "mp3_44100_128"  # works on every plan; 44.1k WAV/PCM needs Pro


def key():
    k = os.environ.get("ELEVENLABS_API_KEY")
    p = Path.home() / ".config/elevenlabs/key"
    if not k and p.exists():
        k = p.read_text().strip()
    if not k:
        sys.exit("No ElevenLabs key: set $ELEVENLABS_API_KEY or write it to ~/.config/elevenlabs/key")
    return k


def call(path, body=None, data=None, ctype="application/json", method=None):
    req = urllib.request.Request(API + path, data if data is not None else
                                 (json.dumps(body).encode() if body is not None else None),
                                 {"xi-api-key": key(), "Content-Type": ctype}, method=method)
    try:
        return urllib.request.urlopen(req, timeout=600).read()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} {path}: {e.read()[:400].decode(errors='replace')}")


def outs(out, takes):
    out = Path(out)
    return [out] if takes == 1 else [out.with_name(f"{out.stem}-{i}{out.suffix}") for i in range(1, takes + 1)]


def save(path, body, out, takes):
    for o in outs(out, takes):
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_bytes(call(path, body))
        print(o)


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sfx"); s.add_argument("text"); s.add_argument("out")
    s.add_argument("--seconds", type=float, help="0.5-30; omit to let the model choose")
    s.add_argument("--loop", action="store_true"); s.add_argument("--influence", type=float, default=0.3)
    s.add_argument("--model", default="eleven_text_to_sound_v2"); s.add_argument("--takes", type=int, default=1)
    m = sub.add_parser("music"); m.add_argument("prompt", nargs="?"); m.add_argument("out")
    m.add_argument("--plan", help="composition_plan JSON file (replaces prompt)")
    m.add_argument("--ms", type=int, help="length 3000-600000, prompt mode only")
    m.add_argument("--vocals", action="store_true", help="allow vocals (default: instrumental)")
    m.add_argument("--model", default="music_v2_5"); m.add_argument("--takes", type=int, default=1)
    t = sub.add_parser("tts"); t.add_argument("voice"); t.add_argument("text"); t.add_argument("out")
    t.add_argument("--model", default="eleven_v4"); t.add_argument("--takes", type=int, default=1)
    r = sub.add_parser("stt"); r.add_argument("file")
    v = sub.add_parser("voices"); v.add_argument("search", nargs="?")
    a = ap.parse_args()

    if a.cmd == "sfx":
        body = {"text": a.text, "loop": a.loop, "prompt_influence": a.influence, "model_id": a.model}
        if a.seconds:
            body["duration_seconds"] = a.seconds
        save(f"/v1/sound-generation?output_format={FMT}", body, a.out, a.takes)
    elif a.cmd == "music":
        body = {"model_id": a.model}
        if a.plan:
            body["composition_plan"] = json.loads(Path(a.plan).read_text())
        elif a.prompt:
            body.update(prompt=a.prompt, force_instrumental=not a.vocals)
            if a.ms:
                body["music_length_ms"] = a.ms
        else:
            sys.exit("music needs a prompt or --plan")
        save(f"/v1/music?output_format={FMT}", body, a.out, a.takes)
    elif a.cmd == "tts":
        save(f"/v1/text-to-speech/{a.voice}?output_format={FMT}", {"text": a.text, "model_id": a.model}, a.out, a.takes)
    elif a.cmd == "stt":
        b = uuid.uuid4().hex
        f = Path(a.file)
        data = (f"--{b}\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\nscribe_v2\r\n"
                f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{f.name}\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + f.read_bytes() + f"\r\n--{b}--\r\n".encode()
        print(json.loads(call("/v1/speech-to-text", data=data, ctype=f"multipart/form-data; boundary={b}"))["text"])
    elif a.cmd == "voices":
        q = "?" + urllib.parse.urlencode({"search": a.search, "page_size": 50}) if a.search else "?page_size=50"
        for x in json.loads(call("/v2/voices" + q, method="GET"))["voices"]:
            print(x["voice_id"], x["name"], (x.get("labels") or {}).get("description", ""), sep="\t")


if __name__ == "__main__":
    main()
