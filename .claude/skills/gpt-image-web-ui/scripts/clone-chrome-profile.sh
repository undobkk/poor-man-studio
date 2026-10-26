#!/usr/bin/env bash
# DANGER: This script previously cloned the user's main Chrome profile into
# a second user-data-dir so a second Chrome instance could run with CDP.
# That approach SIGNED THE USER OUT of every Google-tied account in their
# main Chrome, because the cloned Chrome made OAuth refresh requests that
# rotated the tokens server-side. --disable-sync does not prevent this;
# token rotation happens regardless of sync state.
#
# The script has been replaced with a safe alternative: launch_clean_chrome.sh.
# That one uses a fresh, empty profile and asks the user to log in once.
# That clean profile is then safe to reuse across runs without ever touching
# your real Chrome data.

echo "This script has been retired because it caused account sign-out." >&2
echo "Use scripts/launch_clean_chrome.sh instead." >&2
exit 2
