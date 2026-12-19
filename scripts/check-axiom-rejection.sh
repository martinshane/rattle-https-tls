#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."

flags=(--config=recheck --config=foreign --jobs=12 --color=no --curses=no)
src=ffi_smoke/check
tmp=$(mktemp -d ffi_smoke/negative_XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
cp -R "$src/src" "$src/proofs" "$src/BUILD.bazel" "$tmp/"
target="//$tmp:smoke"

# Establish that the copied package works with the original declaration.
bazel build "${flags[@]}" "$target"

expect_rejection() {
    local diagnostic=$1
    if bazel build "${flags[@]}" "$target" >"$tmp/log" 2>&1; then
        echo "Unexpectedly built $target" >&2
        exit 1
    fi
    if ! grep -F -- "$diagnostic" "$tmp/log"; then
        cat "$tmp/log" >&2
        exit 1
    fi
}

sed '/^    axioms = /d' "$src/BUILD.bazel" >"$tmp/BUILD.bazel"
expect_rejection 'smoke calls foreign code, so it needs either foreign `axioms` or `proved = False`'

sed 's/ffi_smoke::ffi::smoke_exchange/ffi_smoke::ffi::wrong_name/' \
    "$src/BUILD.bazel" >"$tmp/BUILD.bazel"
expect_rejection 'the program takes the contract of `ffi_smoke::ffi::smoke_exchange` as an axiom, and no `--axiom` allows that'

echo 'Both foreign axiom rejection checks passed.'
