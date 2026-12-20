#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C

# Manual only. One public POST, no credentials, no retry.
bin=bazel-bin/demo/post/post
test -x "$bin"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

printf 'echo=rattle-ok\n' >"$tmp/want"
rc=0
timeout -k 5s 35s "$bin" >"$tmp/got" || rc=$?
if (( rc != 0 )); then
    printf 'FAIL post-network exit=%d\n' "$rc" >&2
    if [[ -s "$tmp/got" ]]; then
        printf 'Unexpected stdout on failure\n' >&2
    fi
    exit 1
fi

if ! cmp -s "$tmp/want" "$tmp/got"; then
    printf 'FAIL post-network stdout differs from echo=rattle-ok plus LF\n' >&2
    exit 1
fi

od -An -v -c "$tmp/want" >"$tmp/want.od"
od -An -v -c "$tmp/got" >"$tmp/got.od"
cmp "$tmp/want.od" "$tmp/got.od"
cat "$tmp/got.od" >&2
printf 'PASS: post-network 1 case\n'
