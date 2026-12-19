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

echo 'Checking the URL library, grammar theorem and request builder'
/usr/bin/time -v bazel --batch build "${flags[@]}" \
    //url:url \
    //url/grammar:url_grammar \
    //request:request

echo 'Checking the URL and request test harnesses and running the tests'
/usr/bin/time -v bazel --batch test "${flags[@]}" \
    --test_output=errors \
    //url:url_test \
    //request:request_test

if [[ -r /sys/fs/cgroup/memory.peak ]]; then
    printf 'Cgroup memory.peak (bytes) %s\n' "$(cat /sys/fs/cgroup/memory.peak)"
fi
