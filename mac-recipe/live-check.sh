#!/bin/sh
# One live run: opens ONE fresh sample file of our own in TextEdit (background, no focus
# steal, no keys), then checks the document through Accessibility.
# Requires Accessibility permission for the terminal app; without it the result is
# "unverified", never "verified". Never closes TextEdit or touches other windows.
# Usage: sh live-check.sh [ID]   (repeat with the same ID: no second open)
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ "$(uname -s)" = Darwin ] || { echo "mac-recipe needs macOS"; exit 1; }
d=$(mktemp -d "${TMPDIR:-/tmp}/mac-recipe-live.XXXXXXXX")
trap 'rm -rf "$d"' EXIT HUP INT TERM
swiftc -o "$d/cli" "$base/Sources/Core/Core.swift" "$base/Sources/Platform/Platform.swift" "$base/Sources/CLI/main.swift"
if [ $# -ge 1 ]; then set -- run --id "$1"; else set -- run; fi
set +e
"$d/cli" "$@"
code=$?
set -e
case $code in
  0) echo "live-check: VERIFIED" ;;
  2) echo "live-check: UNVERIFIED (see reason above; not a failure of TextEdit, a failure to prove)" ;;
  *) echo "live-check: error (exit $code)" ;;
esac
exit $code
