#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C

# Manual only. Requires the linked binary, outbound DNS and HTTPS.
bin=bazel-bin/demo/get/get
test -x "$bin"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
bad=0

check() {
    local url=$1 expected=$2 rc=0
    printf 'merged=%s\n' "$expected" >"$tmp/want"
    timeout -k 5s 35s "$bin" "$url" >"$tmp/got" || rc=$?
    if (( rc != 0 )); then
        printf 'FAIL %s exit=%d\n' "$url" "$rc" >&2
        bad=1
    elif ! cmp -s "$tmp/want" "$tmp/got"; then
        printf 'FAIL %s stdout differs from merged=%s plus LF\n' "$url" "$expected" >&2
        bad=1
    fi
}

check 'https://api.github.com/repos/mikamika06/awesome-rattle/pulls/8' true
check 'https://api.github.com/repos/anthropics/rattle/pulls/14' false

if (( bad != 0 )); then
    exit 1
fi
printf 'PASS: demo-network 2 cases\n'
