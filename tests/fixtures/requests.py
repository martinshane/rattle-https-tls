# SPDX-License-Identifier: Apache-2.0
"""Check the literal Rattle catalog and the boundary calculations.

Run from the repository root with python3 -B tests/fixtures/requests.py.

This checks fixture expectations independently of the Rattle builder.
The Rattle test harness runs the implementation itself.
"""

import ast
import re
from pathlib import Path

from urls import reference as parse_url


SOURCE = Path(__file__).resolve().parents[2] / "request" / "src" / "tests.rt"

TOKEN = re.compile(rb"[!#$%&'*+\-.^_`|~A-Za-z0-9]+")
VALUE = re.compile(rb"[\t\x20-\x7e]*")

BLOCKED = set(
    b"host content-length transfer-encoding connection expect upgrade accept-encoding".split()
)


def reference(raw, headers, body=None):
    parsed = parse_url(raw)

    if parsed is None or len(headers) > 32:
        return None

    authority, _, _, path, query = parsed

    target = path if query is None else path + b"?" + query
    method = b"GET" if body is None else b"POST"

    lines = [
        method + b" " + target + b" HTTP/1.1",
        b"Host: " + authority,
        b"Connection: close",
        b"Accept-Encoding: identity",
    ]

    if body is not None:
        if len(body) > 1048576:
            return None

        lines.append(b"Content-Length: " + str(len(body)).encode("ascii"))

    for name, value in headers:
        if (
            not TOKEN.fullmatch(name)
            or name.lower() in BLOCKED
            or not VALUE.fullmatch(value)
        ):
            return None

        lines.append(name + b": " + value)

    head = b"\r\n".join(lines) + b"\r\n\r\n"

    return head + (body or b"") if len(head) <= 8192 else None


def check():
    text = SOURCE.read_text(encoding="utf-8")

    catalog = text.split(
        "// BEGIN REQUEST CATALOG\n", 1
    )[1].split("// END REQUEST CATALOG", 1)[0]

    seen = set()

    for line in catalog.splitlines():
        line = line.strip()

        if not line:
            continue

        match = re.fullmatch(
            r"(get_case|post_case|allow|deny)\((.*)\);", line
        )

        if match is None:
            raise ValueError(line)

        kind, args = match.groups()
        items = ast.literal_eval("(" + args + ",)")

        if line in seen or not all(isinstance(x, bytes) for x in items):
            raise ValueError(line)

        seen.add(line)

        if kind == "get_case":
            url, expected = items
            ok = reference(url, []) == expected

        elif kind == "post_case":
            url, body, expected = items
            ok = reference(url, [], body) == expected

        else:
            name, value = items
            ok = all(
                (reference(b"https://x", [(name, value)], body) is not None)
                == (kind == "allow")
                for body in (None, b"x")
            )

        if not ok:
            raise ValueError(line)

    if len(seen) != 33:
        raise ValueError(f"expected 33 literal cases, found {len(seen)}")

    for delta in (-1, 0, 1):
        for body, maximum in ((None, 8114), (b"", 8094)):
            headers = [(b"X", b"a" * (maximum + delta))]
            result = reference(b"https://x", headers, body)
            size = None if result is None else len(result)

            if size != (8192 + delta if delta <= 0 else None):
                raise ValueError((body, delta, size))

        for result in (
            reference(b"https://x", [(b"X", b"")] * (32 + delta)),
            reference(b"https://x", [], b"x" * (1048576 + delta)),
        ):
            if (result is not None) != (delta <= 0):
                raise ValueError(delta)

    print(f"PASS {len(seen)} literal expectations and 12 boundary calculations")


if __name__ == "__main__":
    check()
