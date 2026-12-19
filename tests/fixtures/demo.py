#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the embedded request and response fixtures without network access."""

import ast
import re
from collections import Counter
from pathlib import Path

import json_cases
import requests
import responses

SOURCE = Path(__file__).resolve().parents[2] / "demo/src/tests.rt"
HEADERS = [
    (b"User-Agent", b"rattle-https-tls-demo"),
    (b"Accept", b"application/vnd.github+json"),
    (b"X-GitHub-Api-Version", b"2022-11-28"),
]


def expected(wire):
    head = responses.head(wire)
    body = responses.complete(head, True)
    if body is None:
        return 67, b""
    if head[0] != 200:
        return 68, b""
    try:
        matches = json_cases.unique(json_cases.decode(body), "merged")
    except ValueError:
        return 69, b""
    if len(matches) != 1 or type(matches[0]) is not bool:
        return 69, b""
    return 0, b"merged=true\n" if matches[0] else b"merged=false\n"


def main():
    source = SOURCE.read_text(encoding="utf-8")
    urls = set()
    results = Counter()
    seen = set()
    for kind, args in re.findall(r"^    (request_case|check)\((.*?)\);", source, re.M | re.S):
        values = ast.literal_eval("(" + args + ")")
        if kind == "request_case":
            raw, wire = values
            if requests.reference(raw, HEADERS) != wire:
                raise AssertionError(raw)
            urls.add(raw)
        else:
            wire, rc, line = values
            if wire in seen or expected(wire) != (rc, line):
                raise AssertionError((wire, rc, line))
            seen.add(wire)
            results[rc] += 1

    if urls != {
        b"https://api.github.com/repos/mikamika06/awesome-rattle/pulls/8",
        b"https://api.github.com/repos/anthropics/rattle/pulls/14",
    } or results != {0: 6, 67: 6, 68: 4, 69: 7}:
        raise AssertionError((urls, results))
    print("GET demo fixtures PASS 2 requests, 23 responses, 6 success, 17 errors")


if __name__ == "__main__":
    main()
