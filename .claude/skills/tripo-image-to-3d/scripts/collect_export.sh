#!/bin/bash
# Find the model file Tripo just exported and copy it to the destination with the
# name you actually want. Exports land where Chrome's save panel points — usually
# ~/Desktop for this profile (savefile.default_directory), NOT ~/Downloads — so we
# check both, newest first.
# Usage: collect_export.sh <dest-path.glb> [minutes-back (default 5)]
DEST="$1"; MIN="${2:-5}"
[ -z "$DEST" ] && { echo "usage: collect_export.sh <dest-path> [minutes-back]"; exit 2; }
SRC=$(find "$HOME/Desktop" "$HOME/Downloads" -maxdepth 1 \
  \( -name "*.glb" -o -name "*.fbx" -o -name "*.obj" -o -name "*.zip" -o -name "*.usd*" -o -name "*.stl" \) \
  -mmin -"$MIN" 2>/dev/null | xargs -I{} stat -f "%m %N" {} 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)
[ -z "$SRC" ] && { echo "no fresh export found on Desktop/Downloads (last $MIN min)"; exit 1; }
mkdir -p "$(dirname "$DEST")"
cp "$SRC" "$DEST"
echo "copied: $SRC -> $DEST"
file "$DEST"
