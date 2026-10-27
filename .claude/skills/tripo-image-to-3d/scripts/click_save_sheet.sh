#!/bin/bash
# Tripo's Export opens a NATIVE macOS save sheet that Playwright cannot see or click.
# This polls for the sheet and clicks Save. Run this IMMEDIATELY after clicking the
# dialog's Export button — the export looks "stuck" until the sheet is dismissed.
# Requires Accessibility access for the terminal/Claude app (error -25211 otherwise).
# Usage: click_save_sheet.sh [tries]   (default 15 tries x 4s = 60s)
TRIES=${1:-15}
for i in $(seq 1 "$TRIES"); do
  R=$(osascript -e '
tell application "System Events"
  tell process "Google Chrome"
    if exists sheet 1 of window 1 then
      tell sheet 1 of window 1
        if exists button "Save" then
          click button "Save"
          return "clicked"
        end if
      end tell
      keystroke return
      return "return"
    end if
  end tell
end tell
return "none"' 2>&1)
  case "$R" in
    clicked|return) echo "save sheet handled ($R) on try $i"; exit 0 ;;
    *-25211*) echo "ERROR: no Accessibility access. Ask the user to enable it: System Settings > Privacy & Security > Accessibility > enable Claude/Terminal"; exit 2 ;;
  esac
  sleep 4
done
echo "no save sheet appeared after $TRIES tries"
exit 1
