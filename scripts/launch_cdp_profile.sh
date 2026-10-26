#!/usr/bin/env bash
# Launch an additional CDP Chrome on its own port + own data dir, so several
# image-gen agents can run in parallel on different ChatGPT accounts.
#
# Why a separate data dir per instance: Chrome locks the whole --user-data-dir.
# Two instances cannot share $CDP_USER_DATA_DIR, so each parallel browser needs
# its own. We copy ONLY the one profile folder we need (plus Local State),
# skipping caches — a full copy of the data dir can be many GB.
#
# Never touches ~/Library/Application Support/Google/Chrome (the real Chrome).
#
# CAUTION: don't copy a profile signed into the same Google account as your
# main Chrome. Running one Google account in two Chromes at once rotates its
# OAuth tokens and signs every account out. Use dedicated work accounts.
#
# Usage:
#   launch_cdp_profile.sh <port> <src-profile> <dest-dir-name> [url]
# Examples:
#   launch_cdp_profile.sh 9223 "Profile 1" chrome-cdp-b
#   launch_cdp_profile.sh 9224 "Profile 2" chrome-cdp-c

set -euo pipefail

# Load account config (CDP_USER_DATA_DIR, *_PROFILE) — see config.example.env.
CONFIG="${GPT_UI_GEN_CONFIG:-$PWD/config.env}"
[[ -f "$CONFIG" ]] && source "$CONFIG"

PORT="${1:?usage: launch_cdp_profile.sh <port> <src-profile> <dest-dir-name> [url]}"
SRC_PROFILE="${2:?missing source profile, e.g. 'Profile 1'}"
DEST_NAME="${3:?missing dest dir name, e.g. chrome-cdp-b}"
URL="${4:-https://chatgpt.com/}"

SRC_ROOT="${CDP_USER_DATA_DIR:-$HOME/chrome-cdp-data}"
DEST="$HOME/$DEST_NAME"
REAL_CHROME="$HOME/Library/Application Support/Google/Chrome"

# Guards: never operate on the real Chrome dir, never on $HOME itself.
case "$DEST" in
  "$REAL_CHROME"|"$REAL_CHROME"/*) echo "refusing: dest inside real Chrome dir" >&2; exit 2 ;;
esac
[[ "$DEST" == "$HOME" || "$DEST" == "/" ]] && { echo "refusing dangerous dest '$DEST'" >&2; exit 2; }
[[ -d "$SRC_ROOT/$SRC_PROFILE" ]] || { echo "no such profile: $SRC_ROOT/$SRC_PROFILE" >&2; exit 2; }

# Already live on this port? Reuse, never relaunch — it may be another agent's.
if curl -sf "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
  echo "CDP already live on :$PORT; reusing."
  curl -s "http://127.0.0.1:$PORT/json/version" | grep '"Browser"'
  exit 0
fi

# Slim copy: the profile minus caches, plus Local State (maps profile -> account).
if [[ ! -d "$DEST/$SRC_PROFILE" ]]; then
  echo "Seeding $DEST from '$SRC_PROFILE' (caches skipped)..."
  mkdir -p "$DEST/$SRC_PROFILE"
  rsync -a \
    --exclude='Cache/' --exclude='Code Cache/' --exclude='GPUCache/' \
    --exclude='Service Worker/CacheStorage/' --exclude='DawnGraphiteCache/' \
    --exclude='DawnWebGPUCache/' --exclude='optimization_guide*' \
    --exclude='Extension State/' --exclude='blob_storage/' \
    "$SRC_ROOT/$SRC_PROFILE/" "$DEST/$SRC_PROFILE/"
  [[ -f "$SRC_ROOT/Local State" ]] && cp "$SRC_ROOT/Local State" "$DEST/Local State"
  echo "Seeded: $(du -sh "$DEST" | cut -f1)"
else
  echo "Reusing existing $DEST."
fi

echo "Launching Chrome: profile '$SRC_PROFILE', CDP :$PORT"
open -na "Google Chrome" --args \
  --user-data-dir="$DEST" \
  --profile-directory="$SRC_PROFILE" \
  --remote-debugging-port="$PORT" \
  --no-first-run --no-default-browser-check \
  "$URL"

for _ in {1..12}; do
  sleep 1
  if curl -sf "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
    echo "CDP live on :$PORT"
    curl -s "http://127.0.0.1:$PORT/json/version" | grep '"Browser"'
    exit 0
  fi
done

echo "CDP did not come up on :$PORT within 12s" >&2
exit 1
