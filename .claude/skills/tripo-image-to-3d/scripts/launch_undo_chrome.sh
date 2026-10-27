#!/bin/bash
# Launch CDP Chrome with $TRIPO_PROFILE — the profile with the Tripo paid plan.
# Idempotent: if CDP :9222 is already live on that profile, does nothing.
# Load account config (CDP_USER_DATA_DIR, *_PROFILE) — see config.example.env.
CONFIG="${GPT_UI_GEN_CONFIG:-$PWD/config.env}"
[[ -f "$CONFIG" ]] && source "$CONFIG"
PORT="${CDP_PORT:-9222}"
USER_DATA="${CDP_USER_DATA_DIR:-$HOME/chrome-cdp-data}"
PROFILE="${TRIPO_PROFILE:-Default}"

if curl -s -m 2 http://127.0.0.1:$PORT/json/version >/dev/null 2>&1; then
  if ps -ef | grep -v grep | grep "remote-debugging-port=$PORT" | grep -q "profile-directory=$PROFILE"; then
    echo "OK: CDP Chrome already running with $PROFILE"
    exit 0
  fi
  echo "CDP Chrome is running with the wrong profile — restarting"
fi

osascript -e 'quit app "Google Chrome"' 2>/dev/null
for i in $(seq 1 10); do pgrep -x "Google Chrome" >/dev/null || break; sleep 1; done
pgrep -x "Google Chrome" >/dev/null && { pkill -x "Google Chrome"; sleep 3; }

"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir="$USER_DATA" \
  --profile-directory="$PROFILE" \
  --remote-debugging-port=$PORT --no-first-run --no-default-browser-check \
  "https://studio.tripo3d.ai/workspace/generate" >/dev/null 2>&1 &

for i in $(seq 1 15); do
  curl -s -m 1 http://127.0.0.1:$PORT/json/version >/dev/null 2>&1 && break
  sleep 1
done
curl -s http://127.0.0.1:$PORT/json/version | grep Browser && echo "OK: CDP live with $PROFILE"
