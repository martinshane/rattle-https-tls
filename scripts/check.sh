#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C

if [[ ! -x /usr/bin/time ]]; then
    echo 'GNU time is required at /usr/bin/time (Debian package time).' >&2
    exit 1
fi

flags=(--config=recheck)

if [[ -n "${JOBS:-}" ]]; then
    [[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || exit 2
    flags+=("--jobs=$JOBS")
else
    flags+=(--config=small)
fi

python3 -B tests/fixtures/urls.py
python3 -B tests/fixtures/requests.py
python3 -B tests/fixtures/responses.py
python3 -B tests/fixtures/json_cases.py
python3 -B tests/fixtures/demo.py

echo 'Checking URL, grammar, request, response, JSON and demo proofs'
/usr/bin/time -v bazel --batch build "${flags[@]}" \
    //url:url \
    //url/grammar:url_grammar \
    //request:request \
    //response:response \
    //json:json \
    //demo:demo

echo 'Checking URL, request, response, JSON and demo harnesses and running the tests'
/usr/bin/time -v bazel --batch test "${flags[@]}" \
    --test_output=errors \
    //url:url_test \
    //request:request_test \
    //response:response_test \
    //json:json_test \
    //demo:demo_test

if [[ -r /sys/fs/cgroup/memory.peak ]]; then
    printf 'Cgroup memory.peak (bytes) %s\n' "$(cat /sys/fs/cgroup/memory.peak)"
fi
