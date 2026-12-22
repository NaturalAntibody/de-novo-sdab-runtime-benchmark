#!/bin/bash
# Clone the three workflows into tools/ at the commits in setup/tools.lock and apply the local patches.
# Usage (from the repository root): bash setup/fetch_tools.sh
# Safe to re-run: an existing clone at the right commit is left alone; at another commit it is an error.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$ROOT"
mkdir -p tools
grep -v '^#' setup/tools.lock | while IFS=$'\t' read -r dir url commit patch; do
    [ -n "$dir" ] || continue
    d="tools/$dir"
    if [ -d "$d/.git" ]; then
        have=$(git -C "$d" rev-parse HEAD)
        [ "$have" = "$commit" ] || { echo "ERROR: $d is at $have, expected $commit"; exit 1; }
        echo "$d: present at $commit"; continue
    fi
    git clone --quiet "$url" "$d"
    git -C "$d" -c advice.detachedHead=false checkout --quiet "$commit"
    if [ "$patch" != "-" ]; then
        git -C "$d" apply "$ROOT/$patch"
        echo "$d: $commit + $(basename "$patch")"
    else
        echo "$d: $commit"
    fi
done
