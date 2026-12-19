#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."

# Check the expanded rules too. A wildcard can yield the same verdict.
bad=$(bazel query --output=label '
  let bins = set(
    //ffi_smoke/check:smoke
    //ffi_smoke:ffi_smoke_test_harness
    //ffi_smoke:ffi_smoke_test_io_harness
  ) in $bins except attr("axioms", "^\[ffi_smoke::ffi::smoke_exchange\]$", $bins)
')
if [[ -n "$bad" ]]; then
    printf 'Unexpected axiom allowlist in\n%s\n' "$bad" >&2
    exit 1
fi

expected=ffi_smoke/expected.verdict.axioms
test -s "$expected"
test "$(grep -c '^axiom ' "$expected")" = 1
grep -Fxq 'axiom ffi_smoke::ffi::smoke_exchange, of the symbol `smoke_exchange`' "$expected"

for stem in check/smoke ffi_smoke_test_harness ffi_smoke_test_io_harness; do
    file="bazel-bin/ffi_smoke/$stem.verdict.axioms"
    if [[ ! -s "$file" ]]; then
        printf 'Missing or empty verdict file %s\n' "$file" >&2
        exit 1
    fi
    diff -u "$expected" "$file"
    printf 'Verified %s\n' "$file"
done
