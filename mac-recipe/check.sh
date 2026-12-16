#!/bin/sh
# Offline checks: unit tests of the core logic and CLI argument handling.
# Does not open any app, use Accessibility, or touch the network.
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ "$(uname -s)" = Darwin ] || { echo "mac-recipe needs macOS"; exit 1; }
d=$(mktemp -d "${TMPDIR:-/tmp}/mac-recipe-check.XXXXXXXX")
trap 'rm -rf "$d"' EXIT HUP INT TERM

swiftc -o "$d/unit" "$base/Sources/Core/Core.swift" "$base/Tests/main.swift"
"$d/unit"

swiftc -o "$d/cli" "$base/Sources/Core/Core.swift" "$base/Sources/Platform/Platform.swift" "$base/Sources/CLI/main.swift"
cli="$d/cli"

expect_code() { # expected_code description command...
  want=$1; what=$2; shift 2
  set +e; "$@" >/dev/null 2>&1; got=$?; set -e
  [ "$got" = "$want" ] || { echo "FAIL cli: $what (exit $got, wanted $want)"; exit 1; }
}
expect_code 64 "no args" "$cli"
expect_code 64 "unknown command" "$cli" open
expect_code 64 "path as id" "$cli" run --id ../../etc/passwd
expect_code 64 "shell in id" "$cli" run --id 'abcdefgh;touch x'
expect_code 64 "extra flag" "$cli" run --file /etc/hosts
expect_code 64 "id with trailing newline" "$cli" run --id "$(printf 'abcdefgh12\n_')"
expect_code 64 "missing id value" "$cli" run --id
expect_code 64 "verify needs id" "$cli" verify
expect_code 64 "repeated id" "$cli" plan --id abcdefgh --id ijklmnop
expect_code 0 "plan ok" "$cli" plan --id abcdefgh12

out=$("$cli" plan --id abcdefgh12)
case "$out" in *'"marker":"DOTDIVE-SAMPLE-abcdefgh12"'*'"dry_run":true'*) ;; *) echo "FAIL cli: plan output: $out"; exit 1;; esac
python3 -c 'import json,sys; json.loads(sys.argv[1])' "$out" || { echo "FAIL cli: plan is not JSON"; exit 1; }
# verify-only on an id never opened must not claim success and must not open anything
set +e; v=$("$cli" verify --id neverused99); code=$?; set -e
[ "$code" = 2 ] || { echo "FAIL cli: verify unknown id exit $code"; exit 1; }
case "$v" in *'"reason":"id_not_opened_by_this_recipe"'*'"status":"unverified"'*) ;; *) echo "FAIL cli: verify output: $v"; exit 1;; esac
echo "mac-recipe check: ok"
