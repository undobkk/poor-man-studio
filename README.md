# Poor Man Studio

Cheap bulk media generation driven by Claude Code skills. Each row of `data.csv` goes through the ChatGPT **web UI** (a Plus subscription, not the paid API): upload a reference image, send a one-sentence prompt, save the generated PNG. Optional follow-ons: animate the results in a [Magnific](https://magnific.com) Space (Kling/Veo/etc. image-to-video), restyle them, storyboard a script, or turn an image into a 3D model on Tripo. All automation lives in `.claude/skills/` and triggers from plain-language asks.

## Prerequisites

- [Claude Code](https://claude.com/claude-code) CLI
- Node.js ≥ 18 (Playwright MCP runs via `npx`)
- Google Chrome
- `jq` (`brew install jq`)
- A ChatGPT Plus account
- Optional: a Magnific account (image-to-video), the claude.ai **Google Drive** connector (only if `reference_image_url` points to Drive — local file paths need nothing)

## Install

1. Clone the repo, `cd` into it, run `claude`. When prompted, approve the project's `.mcp.json` — that installs the Playwright MCP server (CDP attach on `localhost:9222`). No manual `claude mcp add` needed.

2. Set your accounts: `cp config.example.env config.env` and fill in the Chrome profile names (or skip this — the agent asks for them on first run and writes `config.env` for you). `config.env` is gitignored.

3. Launch the automation Chrome and log in once:

   ```bash
   bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh
   ```

   This opens a **fresh Chrome profile** at `$CDP_USER_DATA_DIR` (default `~/chrome-cdp-data`) with remote debugging on `:9222`. Sign into ChatGPT in that window (and Magnific, if you'll use image-to-video). The login persists — this is a one-time step. The script is idempotent; rerun it anytime.

   > ⚠️ **Never point CDP Chrome at your main Chrome profile or clone it.** A cloned profile performs OAuth refresh against Google and rotates your tokens server-side, signing you out of every Google-tied account. See `CLAUDE.md`.

4. Verify Chrome is reachable:

   ```bash
   curl -s http://127.0.0.1:9222/json/version | grep Browser
   ```

5. (Drive references only) Connect the Google Drive connector at [claude.ai/settings/connectors](https://claude.ai/settings/connectors) — connectors are per-account and can't be checked into the repo.

## Usage

Fill `data.csv` (columns: `id, subject, style, mood, notes, reference_image_url` — Drive link or a local path inside this project), then ask Claude:

> run rows 1–3 of data.csv

The `gpt-image-web-ui` skill triggers automatically: reference upload → prompt → poll → `output/row-<id>.png`. Images default to 9:16 vertical.

Follow-on asks, same session or later:

> animate these in my Magnific space https://magnific.com/app/spaces/…  ← `magnific-image-to-video`
> put the folder on the canvas only, no animation  ← `magnific-bulk-upload`

## Layout

| Path | What |
|---|---|
| `data.csv` | Input rows |
| `.claude/skills/` | The automation skills (image gen, character consistency, storyboard, Magnific image/video, Tripo 3D) |
| `output/` | Generated PNGs / video clips |
| `mcp-screenshots/` | Debug screenshots |
| `CLAUDE.md` | Project rules Claude follows (prompt template, aspect ratio, Chrome safety) |

## Troubleshooting

- **CDP not reachable** (`curl` above returns nothing) → rerun `launch_clean_chrome.sh`.
- **chatgpt.com shows "Log in"** → the one-time sign-in in the CDP Chrome window wasn't completed.
- **Upload rejected "outside allowed roots"** → the file must live inside this project directory (`/tmp` won't work).
- **`Target page, context or browser has been closed`** on the first browser call after a break → stale Playwright session; retry the same call once.

## License

MIT — see [LICENSE](LICENSE).
