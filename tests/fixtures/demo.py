#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit the embedded request and response fixtures without network access."""

import ast
from hashlib import sha256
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


def post_expected(wire):
    head = responses.head(wire)
    body = responses.complete(head, True)
    if body is None:
        return 67, b""
    if head[0] != 200:
        return 68, b""
    try:
        values = json_cases.unique(json_cases.decode(body), "data")
    except ValueError:
        return 69, b""
    # The JSON oracle represents numeric lexemes with a subclass of str.
    if len(values) != 1 or type(values[0]) is not str:
        return 69, b""
    if values[0] != "rattle-ok":
        return 71, b""
    return 0, b"echo=rattle-ok\n"


def post_cases():
    source = SOURCE.with_name("post_tests.rt").read_text(encoding="utf-8")
    url = b"https://postman-echo.com/post"
    request = requests.reference(url, [(b"Content-Type", b"text/plain")], b"rattle-ok")
    expected_body = "1bfb27bd2b4a3554b53756d80e20ae7d60b5e4d011ec2e996c6c30ac87845d06"
    requests_seen = []
    seen = set()
    counts = Counter()
    captured = 0
    for kind, args in re.findall(r"^    (request_case|check)\((.*?)\);", source, re.M | re.S):
        values = ast.literal_eval("(" + args + ")")
        if kind == "request_case":
            requests_seen.append(values)
            continue
        wire, rc, line = values
        if wire in seen or post_expected(wire) != (rc, line):
            raise AssertionError((wire, rc, line))
        seen.add(wire)
        counts[rc] += 1
        head = responses.head(wire)
        if head is not None and head[3] == 286 and rc == 0:
            body = responses.complete(head, True)
            if sha256(body).hexdigest() != expected_body:
                raise AssertionError("observed echo body changed")
            captured += 1

    if request is None or len(request) != 147 or requests_seen != [(url, request)]:
        raise AssertionError("POST request")
    if captured != 1 or counts != {0: 5, 67: 5, 68: 4, 69: 7, 71: 3}:
        raise AssertionError((captured, counts))
    print("POST demo fixtures PASS 1 request, 24 responses, 5 success, 19 errors")


if __name__ == "__main__":
    main()
    post_cases()
