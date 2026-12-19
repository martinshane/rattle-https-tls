#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."

# Manual only. Requires outbound DNS and HTTPS.
# Run after the real Bazel consumer and anchors have been built.

bin=bazel-bin/tls/check/probe
test -x "$bin"

describe() {
    case "$1" in
        0) echo clean-http-200 ;;
        1) echo argument ;;
        2) echo dns ;;
        3) echo connect ;;
        4) echo deadline ;;
        5) echo socket-io ;;
        6) echo bare-eof ;;
        7) echo capacity ;;
        8) echo tls ;;
        9) echo local ;;
        10) echo other-certificate ;;
        11) echo certificate-dates ;;
        12) echo hostname ;;
        13) echo untrusted ;;
        14) echo invalid-foreign-result ;;
        64) echo usage ;;
        65) echo url ;;
        66) echo request ;;
        67) echo http-framing ;;
        68) echo http-non-200 ;;
        124) echo process-timeout ;;
        *) echo unexpected ;;
    esac
}

bad=0

check() {
    local host=$1 want=$2 rc=0 verdict=PASS
    timeout -k 5s 35s "$bin" "https://$host/" || rc=$?
    if (( rc != want )); then
        verdict=FAIL
        bad=1
    fi
    printf '%s %s expected=%s(%s) observed=%s(%s)\n' \
        "$verdict" "$host" "$want" "$(describe "$want")" \
        "$rc" "$(describe "$rc")"
}

date -u
sha256sum "$bin" "$bin.verdict.axioms" bazel-bin/tls/anchors.h

check badssl.com 0
check expired.badssl.com 11
check wrong.host.badssl.com 12
check self-signed.badssl.com 13
check untrusted-root.badssl.com 13

exit "$bad"
