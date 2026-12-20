#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."

# Adapted from scripts/check-axioms.sh and check-axiom-rejection.sh.
bad=$(bazel query --output=label '
  let bins = set(
    //tls/check:probe
    //demo/get:get
    //demo/post:post
    //tls:tls_test_harness
    //tls:tls_test_io_harness
  ) in $bins except attr("axioms", "^\[tls::ffi::https_exchange\]$", $bins)
')
if [[ -n "$bad" ]]; then
    printf 'Unexpected axiom allowlist in\n%s\n' "$bad" >&2
    exit 1
fi

expected=tls/expected.verdict.axioms
test -s "$expected"
test "$(grep -c '^axiom ' "$expected")" = 1
grep -Fxq 'axiom tls::ffi::https_exchange, of the symbol `https_exchange`' "$expected"
for stem in tls/check/probe tls/tls_test_harness tls/tls_test_io_harness demo/get/get demo/post/post; do
    file="bazel-bin/$stem.verdict.axioms"
    if [[ ! -s "$file" ]]; then
        printf 'Missing or empty verdict file %s\n' "$file" >&2
        exit 1
    fi
    diff -u "$expected" "$file"
    printf 'Verified %s\n' "$file"
done

flags=(--config=recheck --jobs=12 --color=no --curses=no)
src=tls/check
tmp=$(mktemp -d tls/negative_XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
cp -R "$src/src" "$src/proofs" "$src/BUILD.bazel" "$tmp/"
target="//$tmp:probe"

# Require a working baseline in the temporary package.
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
expect_rejection 'probe calls foreign code, so it needs either foreign `axioms` or `proved = False`'

sed 's/tls::ffi::https_exchange/tls::ffi::wrong_name/' \
    "$src/BUILD.bazel" >"$tmp/BUILD.bazel"
expect_rejection 'the program takes the contract of `tls::ffi::https_exchange` as an axiom, and no `--axiom` allows that'

echo 'Both TLS axiom rejection checks passed.'
