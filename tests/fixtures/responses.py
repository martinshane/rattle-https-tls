# SPDX-License-Identifier: Apache-2.0
"""Audit the Rattle response fixtures independently.

Run from the repository root with python3 -B tests/fixtures/responses.py.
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


def chunks(raw):
    """Use regular expressions and Python integers for the chunk oracle."""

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


def complete(h, clean):
    """Return the actual payload, including b'' on empty success."""
    if h is None:
        return None

    code, _, _, mode, wire = h

    if code in (204, 304):
        return b"" if not wire else None

    if mode == "chunked":
        body = chunks(wire)
    elif mode is None:
        body = wire if clean else None
    else:
        body = wire if mode == len(wire) else None

    if body is None or len(body) > CAP or (code == 205 and body):
        return None

    return body


def case(kind, raw, *args):
    h = head(raw)
    strict = complete(h, False)
    clean = complete(h, True)

    if kind == "bad_head":
        return h is None
    if h is None:
        return False

    code, _, _, mode, wire = h

    if kind == "fixed":
        return h == args and strict == clean == wire

    if kind == "bare":
        return h == (*args, None, b"") and strict == clean == b""

    if kind == "metadata":
        return code == 304 and mode == "chunked" and strict == clean == b""

    if kind == "closed":
        return mode is None and strict is None and (code, clean) == args

    if kind == "bad_body":
        return mode != "chunked" and clean is None and strict is None

    if kind == "chunk":
        return mode == "chunked" and strict == clean == args[0]

    if kind == "bad_chunk":
        return mode == "chunked" and clean is None and strict is None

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

    if len(seen) != 100:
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
            if (complete(head(raw), True) is not None) != (d <= 0):
                raise ValueError((d, len(raw)))

    prefix = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
    last = b"0\r\n\r\n"

    for d in (-1, 0, 1):
        count = 4096 + d
        n = CAP + d
        second = n - 524288

        samples = (
            (b"1\r\nx\r\n" * count + last, b"x" * count),
            (b"%x\r\n" % n + b"x" * n + b"\r\n" + last, b"x" * n),
            (b"80000\r\n" + b"a" * 524288 + b"\r\n"
             + b"%x\r\n" % second + b"b" * second + b"\r\n" + last,
             b"a" * 524288 + b"b" * second),
        )

        for wire, expected in samples:
            h = head(prefix + wire)

            if h is None or h[3] != "chunked":
                raise ValueError("boundary rejected at head")

            want = expected if d <= 0 else None

            if any(complete(h, clean) != want for clean in (False, True)):
                raise ValueError((d, len(wire)))

    print(f"PASS {len(seen)} distinct literal cases and 21 boundary checks")


if __name__ == "__main__":
    check()
