#!/bin/bash
# Usage: refresh_item.sh ITEM_DIR
# Rewrites md5sums.txt (all non-hidden files except itself and MANIFEST.txt) and MANIFEST.txt, then verifies.
# Run after every edit of any file in the item, README.txt included.
set -euo pipefail
d=$1; here=$(dirname "$(readlink -f "$0")")
tmp=$(mktemp)
(cd "$d" && rm -f MANIFEST.txt && ls | grep -v -E '^(md5sums|MANIFEST)\.txt$' | LC_ALL=C sort | xargs md5sum > "$tmp" && mv "$tmp" md5sums.txt)
python3 "$here/mkmanifest.py" "$d"
(cd "$d" && md5sum -c md5sums.txt | grep -vc ': OK' || true)
