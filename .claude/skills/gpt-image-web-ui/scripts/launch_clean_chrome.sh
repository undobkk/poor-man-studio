#!/usr/bin/env bash
# Launch Chrome with a fresh, isolated user-data-dir and remote-debugging
# enabled, so Playwright MCP (CDP on :9222) can attach.
#
# This script DOES NOT TOUCH the user's main Chrome profile. Their real
# cookies, sessions, and Google account tokens are 100% untouched, and they
# stay logged in everywhere they were before.
#
# Tradeoff: the first time you run this, you have to sign into ChatGPT
# manually inside the new Chrome window that opens. After that, the
# CDP profile at $CDP_USER_DATA_DIR persists across runs, so subsequent
# launches are zero-touch.
#
# Why a fresh profile is required:
#   - Chrome >= 137 silently ignores --remote-debugging-port when used
#     against the default user-data-dir, so we can't attach to the user's
#     main Chrome directly.
#   - Cloning their main profile DOES enable CDP, but causes Google to
#     rotate OAuth refresh tokens, which signs them out of every Google
#     account in their main Chrome. So we never clone.
#
# Never quits the user's (or another agent's) Chrome. If CDP is already live
# on the port it reuses that instance; otherwise it launches one more Chrome
# process alongside whatever is already running.
#
# Usage: launch_clean_chrome.sh [target-url]
#   [target-url]     optional, defaults to https://chatgpt.com/
#   CHROME_PROFILE   optional, profile inside $CDP_USER_DATA_DIR (default $CHATGPT_PROFILE)
#   Reads ./config.env (or $GPT_UI_GEN_CONFIG) — see config.example.env.

set -euo pipefail

# Load account config (CDP_USER_DATA_DIR, *_PROFILE) — see config.example.env.
CONFIG="${GPT_UI_GEN_CONFIG:-$PWD/config.env}"
[[ -f "$CONFIG" ]] && source "$CONFIG"
PORT="${CDP_PORT:-9222}"

TARGET_URL="${1:-https://chatgpt.com/}"
USER_DATA="${CDP_USER_DATA_DIR:-$HOME/chrome-cdp-data}"
PROFILE="${CHROME_PROFILE:-${CHATGPT_PROFILE:-Default}}"
SRC_ROOT="$HOME/Library/Application Support/Google/Chrome"

# Guard: refuse to touch anything inside the real Chrome data dir.
case "$USER_DATA" in
  "$SRC_ROOT"|"$SRC_ROOT"/*)
    echo "refusing to use \$USER_DATA inside the real Chrome data dir" >&2
    exit 2
    ;;
esac
if [[ -z "$USER_DATA" || "$USER_DATA" = "/" || "$USER_DATA" = "$HOME" ]]; then
  echo "refusing dangerous \$USER_DATA: '$USER_DATA'" >&2
  exit 2
fi

# If a debug Chrome is already running on :9222, reuse it. Don't quit the
# user's main Chrome — there's no need; the debug instance is a separate
# process with its own user-data-dir.
if curl -sf http://127.0.0.1:$PORT/json/version >/dev/null 2>&1; then
  echo "CDP already live on :$PORT; reusing existing debug Chrome."
  curl -s http://127.0.0.1:$PORT/json/version | grep -E '"Browser"|"Protocol-Version"'
  exit 0
fi

mkdir -p "$USER_DATA"

# Is the clean profile already set up (i.e. user has logged in before)?
if [[ -d "$USER_DATA/$PROFILE" ]]; then
  echo "Reusing existing clean profile at $USER_DATA."
else
  echo "First-run setup: a clean Chrome window will open."
  echo "You'll need to log into ChatGPT inside it once."
  echo "Subsequent runs will skip this step."
fi

echo "Launching Chrome with CDP on :$PORT (separate process from your main Chrome)..."
open -na "Google Chrome" --args \
  --user-data-dir="$USER_DATA" \
  --profile-directory="$PROFILE" \
  --remote-debugging-port=$PORT \
  --no-first-run --no-default-browser-check \
  "$TARGET_URL"

# Poll for CDP up to ~10s.
for i in {1..10}; do
  sleep 1
  if curl -sf http://127.0.0.1:$PORT/json/version >/dev/null 2>&1; then
    echo "CDP live:"
    curl -s http://127.0.0.1:$PORT/json/version | grep -E '"Browser"|"Protocol-Version"'
    if [[ ! -d "$USER_DATA/$PROFILE" ]]; then
      echo
      echo "NEXT: log into ChatGPT in the Chrome window that just opened,"
      echo "then come back here and we'll continue."
    fi
    exit 0
  fi
done

echo "warning: CDP did not come up on :$PORT within 10s" >&2
exit 1
