#!/usr/bin/env bash
# Decode the JSON written by `browser_evaluate` (containing the generated
# image's base64 bytes) into a real PNG on disk, sanity-check it, and remove
# the intermediate JSON.
#
# Usage: decode-generated.sh <input.json> <output.png>

set -euo pipefail

IN="${1:?missing input JSON path}"
OUT="${2:?missing output image path}"

if [[ ! -f "$IN" ]]; then
  echo "error: input not found: $IN" >&2
  exit 1
fi

# Surface error fields if the in-page fetch failed.
ERR="$(jq -r '.error // empty' "$IN")"
if [[ -n "$ERR" ]]; then
  echo "error from fetch: $ERR" >&2
  jq . "$IN" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
jq -r '.b64' "$IN" | base64 -D -o "$OUT"

# Sanity-check: must be a real PNG, not e.g. an HTML error page.
if ! file "$OUT" | grep -q 'PNG image data'; then
  echo "error: decoded file is not a PNG:" >&2
  file "$OUT" >&2
  exit 1
fi

echo "wrote $OUT ($(jq -r '.size' "$IN") bytes, alt: $(jq -r '.alt' "$IN"))"
rm -f "$IN"
