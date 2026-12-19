# SPDX-License-Identifier: Apache-2.0
"""Audit the Rattle response fixtures independently.

Run from the repository root with python3 -B tests/fixtures/responses.py.

The chunk decoder checks expectations for the subsequent chunked
implementation. The current Rattle parser recognizes chunked heads
and rejects ordinary chunked bodies.
"""

import ast
import re
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[2] / "response" / "src" / "tests.rt"

STATUS = re.compile(rb"HTTP/1\.1 ([1-5][0-9]{2}) ([\t -~]*)")
FIELD = re.compile(rb"([!#$%&'*+\-.^_\x60|~A-Za-z0-9]+):([\t -~]*)")

CAP = 1048576


def head(raw):
    if len(raw) > 1179648:
        return None

    pos = 0

    for _ in range(9):
        end = raw.find(b"\r\n\r\n", pos, 16384)

        if end < 0:
            return None

        lines = raw[pos:end].split(b"\r\n")
        status = STATUS.fullmatch(lines[0])

        if not status or len(lines) > 101:
            return None

        code, why = int(status[1]), status[2]
        mode = None

        for row in lines[1:]:
            m = FIELD.fullmatch(row)

            if not m:
                return None

            name, value = m[1].lower(), m[2].strip(b" \t")

            if name not in (b"content-length", b"transfer-encoding"):
                continue

            if mode is not None:
                return None

            if name == b"transfer-encoding":
                if value.lower() != b"chunked":
                    return None

                mode = "chunked"

            else:
                if not value.isdigit():
                    return None

                digits = value.lstrip(b"0") or b"0"

                if len(digits) > 7 or int(digits) > CAP:
                    return None

                mode = int(digits)

        if code == 101 or ((code < 200 or code == 204) and mode is not None):
            return None

        fields = raw[pos + len(lines[0]) + 2:end + 2]
        pos = end + 4

        if code >= 200:
            return code, why, fields, mode, raw[pos:]

    return None


def complete(h, clean):
    if h is None:
        return False

    code, _, _, mode, body = h

    if len(body) > CAP or (code == 205 and body):
        return False

    if code in (204, 304):
        return not body

    if mode is None:
        return clean

    return mode == len(body)


def chunks(raw):
    """Independent expectation oracle for the future chunked module."""

    out = bytearray()
    pos = 0

    for i in range(4097):
        end = raw.find(b"\r\n", pos, pos + 10)

        if end < 0 or not re.fullmatch(rb"[0-9a-fA-F]{1,8}", raw[pos:end]):
            return None

        n = int(raw[pos:end], 16)
        pos = end + 2

        if n == 0:
            return bytes(out) if raw[pos:] == b"\r\n" else None

        if i == 4096 or n > CAP - len(out):
            return None

        if raw[pos + n:pos + n + 2] != b"\r\n":
            return None

        out.extend(raw[pos:pos + n])
        pos += n + 2

    return None


def case(kind, raw, *args):
    h = head(raw)

    strict = complete(h, False)
    clean = complete(h, True)

    if kind == "bad_head":
        return h is None

    if h is None:
        return False

    code, why, fields, mode, body = h

    if kind == "fixed":
        return strict and clean and h == args

    if kind == "bare":
        return strict and clean and h == (*args, None, b"")

    if kind == "metadata":
        return strict and clean and code == 304 and mode == "chunked"

    if kind == "closed":
        return clean and not strict and (code, body) == args

    if kind == "bad_body":
        return not clean and not strict and mode != "chunked"

    if kind in ("chunk", "bad_chunk"):
        expected = args[0] if kind == "chunk" else None

        return (
            mode == "chunked"
            and not clean
            and not strict
            and chunks(body) == expected
        )

    return False


def check():
    source = SOURCE.read_text(encoding="utf-8")

    catalog = source.split(
        "// BEGIN RESPONSE CATALOG\n", 1
    )[1].split("// END RESPONSE CATALOG", 1)[0]

    seen = set()

    for line in catalog.splitlines():
        line = line.strip()

        if not line:
            continue

        m = re.fullmatch(r"([a-z_]+)\((.*)\);", line)

        if not m:
            raise ValueError(line)

        args = ast.literal_eval("(" + m[2] + ",)")

        if args[0] in seen or not case(m[1], *args):
            raise ValueError(line)

        seen.add(args[0])

    if len(seen) != 75:
        raise ValueError(len(seen))

    start = b"HTTP/1.1 204 OK\r\n"

    for d in (-1, 0, 1):
        rows = (
            start + b"X:" + b"a" * (16384 + d - 23) + b"\r\n\r\n",
            start + b"X:\r\n" * (100 + d) + b"\r\n",
            b"HTTP/1.1 103 \r\n\r\n" * (8 + d) + start + b"\r\n",
            b"HTTP/1.1 200 OK\r\n\r\n" + b"x" * (CAP + d),
        )

        for raw in rows:
            if complete(head(raw), True) != (d <= 0):
                raise ValueError((d, len(raw)))

    print(f"PASS {len(seen)} distinct literal cases and 12 boundary checks")


if __name__ == "__main__":
    check()
