#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
d=$(mktemp -d "${TMPDIR:-/tmp}/verified-fixture.XXXXXXXX")
trap 'rm -rf "$d"' EXIT HUP INT TERM
swiftc -o "$d/verified-fixture" "$base/Sources/VerifiedFixture/main.swift"
if [ "$(uname -s)" = Darwin ]; then
 swiftc -o "$d/verified-appkit-fixture" "$base/Sources/VerifiedAppKitFixture/main.swift"
fi
python3 -B "$base/check.py" "$d"
