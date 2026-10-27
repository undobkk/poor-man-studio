# Poor Man Studio

I didn't want to pay per-image API prices for storyboard frames and concept art when I already had a ChatGPT Plus subscription. So this repo drives the ChatGPT website instead: Claude Code opens a Chrome tab, uploads your reference image, writes the prompt, waits for the result and saves the PNG. The same approach covers the rest of a small production pipeline. That means turning images into video on Magnific, making 3D models on Tripo, and adding sound in Premiere.

Everything is a set of Claude Code skills in `.claude/skills/`. You don't call them by name. You ask for what you want in plain English and the matching skill picks it up.

## What's in here

| Skill | What it does |
|---|---|
| `gpt-image-web-ui` | Generates images in the ChatGPT web UI from your reference images in `asset/` |
| `character-consistency` | Keeps recurring characters on-model by attaching their character sheets to every request |
| `character-turnaround` | Makes the character sheets (front/side/back turnarounds) in the first place |
| `storyboard-artist` | Turns a script into a numbered shot list and storyboard frames |
| `panel-qc-loop` | Checks storyboard frames against the character sheets and fixes the ones that drift |
| `magnific-bulk-upload` | Puts a folder of images onto a Magnific Space canvas |
| `magnific-image-to-image` | Restyles images in bulk on Magnific (GPT Image, Nano Banana, Flux, …) |
| `magnific-image-to-video` | Animates images in bulk on Magnific (Kling, Veo, …) |
| `tripo-image-to-3d` | Makes a GLB/FBX/OBJ from one image on Tripo Studio |
| `premiere-audio` | Generates SFX, music and voice lines with ElevenLabs and drops them onto your Premiere timeline |

## Setup

You'll need [Claude Code](https://claude.com/claude-code), Node 18+, Google Chrome, `jq` (`brew install jq`) and a ChatGPT Plus account. Magnific, Tripo, ElevenLabs and Premiere are only needed for the skills that use them.

```bash
git clone https://github.com/undobkk/poor-man-studio.git
cd poor-man-studio
claude
```

Approve the project's `.mcp.json` when Claude asks. That's the Playwright MCP server, which connects to Chrome on `localhost:9222`.

**Accounts.** Copy `config.example.env` to `config.env` and fill in which Chrome profiles hold which logins. You can also skip this step. On first run Claude will ask you for these values and write the file itself. `config.env` is gitignored.

**Chrome.** Start a separate Chrome just for automation and log in once:

```bash
bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh
curl -s http://127.0.0.1:9222/json/version | grep Browser   # should print a version
```

This opens a fresh profile in `$CDP_USER_DATA_DIR` (default `~/chrome-cdp-data`) with remote debugging on. Sign into ChatGPT in that window, plus Magnific or Tripo if you'll use them. The login sticks, so you only do this once. The script never closes your other Chrome windows, and it's safe to run again.

Port 9222 already taken, or running a second setup side by side? Set `CDP_PORT` (and a separate `CDP_USER_DATA_DIR`) in `config.env`, and `export CDP_PORT=...` before starting `claude` so the Playwright MCP server attaches to the same port.

> **Don't point this at your everyday Chrome profile, and don't copy it.** I tried it once. Google saw the same session running in two browsers and signed me out of every Google account. Use a fresh profile and log in by hand.

## Using it

Put your reference images in `asset/`. Your images there are never committed. Then just ask:

```
make asset/my-character.png waving hello in a sunny park, flat vector, cheerful
run every image in asset/props/ as 3d cartoon on a white background
```

Results land in `output/<asset-name>.png`. The default output is 9:16 portrait in neutral daylight. Say otherwise in your request if you want something else.

Once you have images, keep going in the same session or a later one:

```
animate these in my Magnific space https://magnific.com/app/spaces/…
turn asset/robot.png into a 3D model
swoosh sfx at 00:00:38:09 on A3
regen the bgm more dramatic on A6
```

## Sound in Premiere (optional)

`premiere-audio` covers the part after the video exists. Give it a timecode and an audio track and it generates a few takes with ElevenLabs. It picks the best one, trims it to fit and places it in your open sequence.

Save your ElevenLabs key outside the repo. Never put it in a `.env` file in this repo:

```bash
mkdir -p ~/.config/elevenlabs
read -s "k?key: " && echo "$k" > ~/.config/elevenlabs/key && chmod 600 ~/.config/elevenlabs/key
python3 .claude/skills/premiere-audio/scripts/el.py voices   # lists voices if the key works
```

Exporting `ELEVENLABS_API_KEY` works too.

Then install the [Premiere Pro MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP), which needs Node 20+ and Premiere 2020 or later:

```bash
npm install -g adobe-premiere-pro-mcp
premiere-pro-mcp --install-cep
claude mcp add premiere -e PREMIERE_TEMP_DIR=/tmp/premiere-mcp-bridge -- premiere-pro-mcp
premiere-pro-mcp --doctor
```

Restart Premiere and open Window > Extensions > MCP Bridge (CEP). Check that its Temp Directory matches `PREMIERE_TEMP_DIR`, then start the bridge. If every Premiere command times out, those two folders don't match.

No ElevenLabs key, or ElevenLabs is down? `premiere-audio` falls back to Magnific's audio nodes (e.g. Voiceover). ElevenLabs stays the default.

## Layout

```
asset/            your reference images (gitignored)
output/           everything generated: images, clips, audio (gitignored)
.claude/skills/   the skills
CLAUDE.md         project rules Claude follows: prompt format, defaults, Chrome safety
config.env        your Chrome profiles (gitignored; template in config.example.env)
```

## When things break

- **`curl` to :9222 prints nothing.** The automation Chrome isn't running. Run `launch_clean_chrome.sh` again.
- **ChatGPT shows "Log in".** You haven't done the one-time sign-in in the automation Chrome yet.
- **"outside allowed roots" on upload.** Playwright only uploads files inside the project. Move the file into `asset/`.
- **"Target page, context or browser has been closed".** This usually happens on the first call after a break. Retry once.

## License

MIT, see [LICENSE](LICENSE).
