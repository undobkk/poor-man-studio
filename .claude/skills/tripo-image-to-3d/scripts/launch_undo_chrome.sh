#!/bin/bash
# Open Tripo Studio in the CDP Chrome under $TRIPO_PROFILE — the profile with the Tripo paid plan.
# Never quits Chrome. If CDP is already live it opens a $TRIPO_PROFILE window in that
# same instance (same user-data-dir, same port); otherwise it launches one alongside
# whatever is running. Idempotent: does nothing if a Tripo tab is already open.
# Load account config (CDP_USER_DATA_DIR, *_PROFILE) — see config.example.env.
CONFIG="${GPT_UI_GEN_CONFIG:-$PWD/config.env}"
[[ -f "$CONFIG" ]] && source "$CONFIG"
PORT="${CDP_PORT:-9222}"
USER_DATA="${CDP_USER_DATA_DIR:-$HOME/chrome-cdp-data}"
PROFILE="${TRIPO_PROFILE:-Default}"
URL="https://studio.tripo3d.ai/workspace/generate"

if curl -s -m 2 http://127.0.0.1:$PORT/json/list | grep -q 'studio.tripo3d.ai'; then
  echo "OK: Tripo tab already open on CDP :$PORT"
  exit 0
fi

# With a CDP Chrome already on this user-data-dir, Chrome hands this to the running
# instance and opens a $PROFILE window there; otherwise it starts a new instance.
open -na "Google Chrome" --args \
  --user-data-dir="$USER_DATA" \
  --profile-directory="$PROFILE" \
  --remote-debugging-port=$PORT --no-first-run --no-default-browser-check \
  "$URL"

for i in $(seq 1 15); do
  curl -s -m 1 http://127.0.0.1:$PORT/json/list | grep -q 'studio.tripo3d.ai' && break
  sleep 1
done
curl -s http://127.0.0.1:$PORT/json/list | grep -q 'studio.tripo3d.ai' \
  && echo "OK: Tripo open on CDP :$PORT with $PROFILE" \
  || { echo "warning: no Tripo tab on :$PORT after 15s — is the CDP Chrome on a different user-data-dir than $USER_DATA?" >&2; exit 1; }
