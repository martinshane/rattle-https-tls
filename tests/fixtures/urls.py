# SPDX-License-Identifier: Apache-2.0
"""Check URL fixture expectations against an independent byte grammar.

Run from the repository root:

    python3 -B tests/fixtures/urls.py
    python3 -B tests/fixtures/urls.py --json

The literal catalog lives in url/src/tests.rt.
Adapted from martinshane/rattle-web tests/fixtures/heads.py.
"""

import argparse
import ast
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "url" / "src" / "tests.rt"

LABEL = re.compile(rb"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
PORT = re.compile(rb"[1-9][0-9]{0,4}")

PCHAR = rb"(?:[A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})"
PATH = re.compile(rb"/(?:" + PCHAR + rb"|/)*")
QUERY = re.compile(rb"(?:" + PCHAR + rb"|[/?])*")


def reference(raw):
    """Return authority, host, effective port, path and optional query."""

    if len(raw) > 2048 or raw[:8].lower() != b"https://":
        return None

    before_query, mark, query_bytes = raw[8:].partition(b"?")
    query = query_bytes if mark else None

    authority, slash, after_slash = before_query.partition(b"/")
    path = b"/" + after_slash if slash else b"/"

    host, colon, digits = authority.partition(b":")

    if not 1 <= len(host) <= 253:
        return None

    labels = host.split(b".")

    if any(LABEL.fullmatch(label) is None for label in labels):
        return None

    if not labels[-1][:1].isalpha():
        return None

    if colon:
        if PORT.fullmatch(digits) is None:
            return None
        port = int(digits)
        if not 1 <= port <= 65535:
            return None
    else:
        port = 443

    if PATH.fullmatch(path) is None:
        return None

    if query is not None and QUERY.fullmatch(query) is None:
        return None

    target_length = len(path)
    if query is not None:
        target_length += 1 + len(query)

    if target_length > 2048:
        return None

    return authority, host, port, path, query


def literal_cases():
    text = SOURCE.read_text(encoding="utf-8")

    begin = "// BEGIN URL CATALOG"
    end = "// END URL CATALOG"

    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError("missing or duplicate catalog markers")

    catalog = text.split(begin, 1)[1].split(end, 1)[0]
    group = None

    for line_number, line in enumerate(catalog.splitlines(), 1):
        line = line.strip()

        match = re.fullmatch(r"fn ([a-z0-9_]+)\(\) \{", line)
        if match:
            group = match.group(1)
            continue

        if not line or line in {"#[test]", "}"}:
            continue

        match = re.fullmatch(r"(plain|queried|bad)\((.*)\);", line)
        if not match:
            raise ValueError(f"unknown catalog line {line_number}: {line}")

        kind, arguments = match.groups()

        # The catalog uses only byte literals and decimal integers.
        args = ast.literal_eval("(" + arguments + ",)")

        if not args or not isinstance(args[0], bytes):
            raise ValueError(f"invalid input on catalog line {line_number}")

        raw = args[0]

        if kind == "bad":
            if len(args) != 1:
                raise ValueError(f"bad fixture arity: {line}")
            expected = None
        elif kind == "plain":
            if len(args) != 5:
                raise ValueError(f"plain fixture arity: {line}")
            expected = (*args[1:], None)
        else:
            if len(args) != 6:
                raise ValueError(f"queried fixture arity: {line}")
            expected = args[1:]

        if expected is not None:
            authority, host, port, path, query = expected

            if not all(isinstance(x, bytes) for x in (authority, host, path)):
                raise TypeError(f"invalid expected bytes: {line}")

            if type(port) is not int:
                raise TypeError(f"invalid expected port: {line}")

            if query is not None and not isinstance(query, bytes):
                raise TypeError(f"invalid expected query: {line}")

        yield f"{group}-{line_number}", raw, expected


def boundary_cases():
    for size in (63, 64):
        host = b"a" * size
        raw = b"https://" + host + b"/"

        expected = (host, host, 443, b"/", None) if size == 63 else None

        yield f"label-{size}", raw, expected

    for size in (253, 254):
        host = b".".join(
            (
                b"a" * 63,
                b"b" * 63,
                b"c" * 63,
                b"d" * (size - 192),
            )
        )

        if len(host) != size:
            raise AssertionError("incorrect host construction")

        raw = b"https://" + host + b"/"

        expected = (host, host, 443, b"/", None) if size == 253 else None

        yield f"host-{size}", raw, expected

    for size in (2048, 2049):
        path = b"/" + b"a" * (size - 10)
        raw = b"https://x" + path

        if len(raw) != size:
            raise AssertionError("incorrect path construction")

        expected = (b"x", b"x", 443, path, None) if size == 2048 else None

        yield f"url-{size}", raw, expected

        query = b"a" * (size - 10)
        raw = b"https://x?" + query

        if len(raw) != size:
            raise AssertionError("incorrect query construction")

        expected = (b"x", b"x", 443, b"/", query) if size == 2048 else None

        yield f"query-{size}", raw, expected


def cases():
    yield from literal_cases()
    yield from boundary_cases()


def encode_expected(expected):
    if expected is None:
        return None

    authority, host, port, path, query = expected

    return {
        "authority_hex": authority.hex(),
        "host_hex": host.hex(),
        "port": port,
        "path_hex": path.hex(),
        "query_hex": None if query is None else query.hex(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()

    catalog = []
    seen = {}
    accepted = 0
    rejected = 0

    for name, raw, expected in cases():
        actual = reference(raw)

        if actual != expected:
            raise AssertionError(
                f"{name}: {raw!r}\n"
                f"  catalog: {expected!r}\n"
                f"  reference: {actual!r}"
            )

        if raw in seen and seen[raw] != expected:
            raise AssertionError(f"contradictory expectations for {raw!r}")

        seen[raw] = expected

        if expected is None:
            rejected += 1
        else:
            accepted += 1

        catalog.append(
            {
                "name": name,
                "input_hex": raw.hex(),
                "expected": encode_expected(expected),
            }
        )

    if accepted == 0 or rejected == 0:
        raise AssertionError("incomplete fixture catalog")

    if options.json:
        print(json.dumps(catalog, indent=2, sort_keys=True))
    else:
        print(
            f"PASS: {len(catalog)} catalog cases, "
            f"{accepted} accepted, {rejected} rejected, "
            f"{len(seen)} distinct inputs"
        )


if __name__ == "__main__":
    main()
