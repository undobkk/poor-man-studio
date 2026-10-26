# gpt-ui-gen

CSV-driven image generation through the ChatGPT web UI. The full per-row flow
(upload → prompt → poll → download) lives in the **gpt-image-web-ui** skill —
follow it; this file only holds project-specific overrides.

## Image-generation character consistency

Before any image generation or edit request, including "continue panels", load
[character-consistency](.claude/skills/character-consistency/SKILL.md) to check whether
recurring/reference-based characters need identity locking. Apply its reference and
sequential Claude/Jev review workflow when they do; skip character reviews for images
without such characters. Use the chosen generation workflow underneath it. The user
prefers one review question at a time, not batched questions or speculative rerenders.

## Rules

- **Re-read [data.csv](data.csv) from disk before EVERY run**, including reruns
  of the same row. Re-derive the prompt and re-download the Drive reference
  (overwrite `.gpt-ui-gen-ref-<id>.<ext>`) — never reuse cached values.
- **Prompt structure is the GPT Image 2.5 block brief**, not the old
  one-sentence template — see the "Prompt structure" section of the
  **gpt-image-web-ui** skill for the full form and the rules. Shape:
  intended use → Scene → Subject → Action → Composition → Light → Style →
  Mood → Constraints, one labeled line per block. `{style}` goes in verbatim
  (no trailing "style" word); `{mood}` stays, but must be **followed by the
  visible cues that carry it** — a mood word on its own does nothing.
- Default aspect ratio **9:16 vertical** — on the Composition line.
- **Default lighting is bright white daylight (~6000K), never warm/amber** —
  images kept drifting toward an orange/tungsten cast. Append something like
  put "bright white daylight, ~6000K, no warm/amber color cast" on the Light
  line of every prompt unless the user explicitly asks for warm light.
- **Never put a number on a figure's body in a prompt.** No head counts
  ("8 heads tall"), no "shorten the legs/torso", no "scale the head up" — each
  one produces a stubby figure (asked 8 heads, got 7.63; 2026-09-22). Say what
  to keep: "keep the full standing height and leg length, change only <X>, all
  figures share the same eye-line / shoulder / hip / knee heights". Then
  **measure** with `python3 scripts/measure_figure.py <png>` — it auto-splits a
  sheet and prints heads-tall + W:H per figure. Full rationale: "Proportions" in the gpt-image-web-ui skill.
- New chat per row (navigate to chatgpt.com), so context doesn't bleed.
- **Every file you name in a reply gets its full absolute path — no exceptions.**
  Not just files you send: any file you mention, list, offer, or point at.
  `/absolute/path/to/project/output/thing.pdf`, never `thing.pdf` and never
  `output/thing.pdf`. This project has thousands of files with similar names;
  a bare filename means the user has to go hunting, and a relative path isn't
  clickable. A Cmd-clickable absolute path opens it in one click.
  - This applies inside lists and tables too — the place it is most often
    dropped is a "here are the other outputs" list, which is exactly where the
    user most needs to click through.
  - Same for directories: `/absolute/path/to/project/output/board-art/`.
  - When several files share a directory, still write each path in full rather
    than naming the folder once and the files bare underneath it.
  - **Bare path, nothing wrapped around it.** No `file://` scheme, no quotes,
    no backticks, no markdown link — VS Code Cmd+click only fires on a plain
    absolute path. Write it on its own line:
    /absolute/path/to/project/output/board-v16.html
  - Never hand back a path you have not just confirmed on disk (`ls` it).
    Files get reorganised between turns; a stale path is the same failure as
    a relative one.
- **NEVER clone the user's main Chrome profile** — it rotates Google OAuth
  tokens and signs them out of every account (happened 2026-05-20). Use
  `bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh`
  (fresh profile at `$CDP_USER_DATA_DIR`, one-time manual ChatGPT login,
  CDP on :9222).

## Browser launch — open your own workspace, close nothing

The user and other agents share this Chrome. **Never quit Chrome, never
`browser_close`, never close a tab you didn't open.** Work in your own
**background window**: follow `.claude/skills/gpt-image-web-ui/references/background-tab.md`.
**Never `browser_tabs new` or `select` another tab.** Both call `bringToFront`,
which pulls Chrome in front of the user.

**Accounts and paths come from `config.env`** (gitignored; template in
[config.example.env](config.example.env)). If it's missing, ask the user for the
values one at a time and write it before any browser step — never hardcode a
profile name or email. The logged-in sessions live in **`$CDP_USER_DATA_DIR`** as
named profiles: **`$CHATGPT_PROFILE`** is the default for ChatGPT,
**`$CHATGPT_FALLBACK_PROFILE`** is the fallback when it's logged out or
rate-limited, and **`$MAGNIFIC_PROFILE`** is the one Magnific is logged in on
(magnific.com bounces to its marketing page on any other profile).

1. **Launch (or reuse) the CDP Chrome — it never quits anything:**
   ```bash
   bash .claude/skills/gpt-image-web-ui/scripts/launch_clean_chrome.sh   # reads config.env
   ```
   If CDP is already live on :9222 the script reuses that instance; otherwise it
   starts one alongside whatever is open. Verify: open your tab, navigate to
   chatgpt.com, check `#prompt-textarea` exists → you're in, go.
2. **Don't relaunch to switch profiles.** A live CDP Chrome may belong to
   another agent's run. If the session on it is logged out or rate-limited, try
   `CHROME_PROFILE="$CHATGPT_FALLBACK_PROFILE"` only when :9222 is dead; otherwise ask the user.
   Map profile → account via `$CDP_USER_DATA_DIR/Local State`
   (`profile.info_cache`); confirm the live account with
   `await (await fetch('/api/auth/session',{credentials:'include'})).json()`.
3. **Only if every saved session is dead** do you need a fresh login. Ask the
   user to sign in themselves in that Chrome window (passkeys / 2FA need them).

Dead ends — do NOT waste time on these (confirmed 2026-08-06, Chrome 151):
- **In-place CDP on the real/default Chrome profile is impossible** — Chrome
  refuses it: *"DevTools remote debugging requires a non-default data directory."*
  CDP only works on a separate `--user-data-dir` like `$CDP_USER_DATA_DIR`.
- **Copying session cookies between profiles is hard-blocked by the safety
  classifier** ("credential exploration"). Don't attempt the cookie transplant.
- **Never clone the main profile / never run the same Google account in two
  Chromes at once** — that's what rotates OAuth tokens (2026-05-20).

## Paths

- LINE downloads (line-media-download skill): `./line-media/<chat>/<date>/`, gitignored
- Data: [data.csv](data.csv) — `id, subject, style, mood, notes, reference_image_url`
- Reference images in: `./.gpt-ui-gen-ref-<id>.<ext>` (overwritten per run)
- Generated images out: `./output/row-<id>.png`
- **All generative-AI output goes in `output/`** — images, video, audio, any
  model-produced file, from any skill or pipeline. Never the project root.
- Debug screenshots: `./mcp-screenshots/<topic>-<state>.png` — never the project root

## Agent skills

### TypeSafe

Use the **typesafe-ai** skill (plugin `typesafe@typesafe-ai`) when working on this
project — any time code needs an AI judgment (routing, ranking, selecting,
verifying) instead of prompt-and-parse. Read its live docs before integrating.
