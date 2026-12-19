#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independent bounded JSON oracle and Rattle atom fixture audit.

Run from the repository root:

    python3 -B tests/fixtures/json_cases.py

Optionally compare fixture bytes against an upstream checkout:

    python3 -B tests/fixtures/json_cases.py /path/to/JSONTestSuite

Upstream JSONTestSuite commit:
    1ef36fa01286573e846ac449e8683f8833c5b26a

The original fixture bytes are stored in json_suite.txt.
See JSONTestSuite.LICENSE for the upstream MIT license.

The Python oracle already describes the intended document profile.
The Rattle entry point in this session covers non-string primitives.
"""

import ast
import hashlib
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / "json" / "src" / "tests.rt"

REVISION = "1ef36fa01286573e846ac449e8683f8833c5b26a"

LICENSE_SHA = (
    "8bd0e0578be788c617ea01d18b2a8146e3746ae50bddadc65a5f9d3aad08ad49"
)

CAP = 1 << 20


class Number(str):
    """The decoder preserves the original validated number spelling."""

    def __new__(cls, text):
        if len(text) > 1024:
            raise ValueError("number length")
        return super().__new__(cls, text)


class Pairs(list):
    """Ordered object members, including duplicate decoded names."""


def forbidden(value):
    """Python's optional NaN and infinity extensions are prohibited."""
    raise ValueError(value)


def preflight(raw):
    """Bound input, nesting and raw string spelling before JSON decoding."""

    if len(raw) > CAP or raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("size or BOM")

    start = None
    escaped = False
    depth = 0

    for i, b in enumerate(raw):
        if start is not None:
            if escaped:
                escaped = False
            elif b == 92:
                escaped = True
            elif b == 34:
                if i - start > 262144:
                    raise ValueError("string length")
                start = None

        elif b == 34:
            start = i + 1

        elif b in b"[{":
            depth += 1

            if depth > 64:
                raise ValueError("depth")

        elif b in b"]}":
            depth -= 1

            if depth < 0:
                raise ValueError("unmatched closing delimiter")


def tokens(value):
    """Count lexical tokens and verify all decoded Unicode strings."""

    if isinstance(value, str):
        value.encode("utf-8", "strict")
        return 1

    if not isinstance(value, list):
        return 1

    if len(value) > 16384:
        raise ValueError("collection")

    # Both delimiters and the commas between members or elements.
    n = 2 + max(0, len(value) - 1)

    if isinstance(value, Pairs):
        # Key, colon and value.
        return n + sum(tokens(k) + 1 + tokens(v) for k, v in value)

    return n + sum(map(tokens, value))


def decode(raw):
    preflight(raw)

    value = json.loads(
        raw.decode("utf-8", "strict"),
        strict=True,
        parse_int=Number,
        parse_float=Number,
        parse_constant=forbidden,
        object_pairs_hook=Pairs,
    )

    if tokens(value) > 65536:
        raise ValueError("tokens")

    return value


def unique(obj, key):
    """Return zero or one value. Ambiguous decoded keys fail."""

    if not isinstance(obj, Pairs):
        raise ValueError("expected object")

    matches = [v for k, v in obj if k == key]

    if len(matches) > 1:
        raise ValueError("ambiguous key")

    return matches


def atom(raw):
    """Expected result for the session-1 Rattle entry point."""

    try:
        value = decode(raw)
    except ValueError:
        return ("bad",)

    if value is None:
        return ("null_value",)

    if type(value) is bool:
        return ("boolean", value)

    if type(value) is Number:
        return ("number", value.encode("ascii"))

    return ("bad",)


def catalog(lines):
    """Read literal test calls without executing Rattle source."""

    cases = {}

    for line in lines.splitlines():
        if not line.strip() or line.strip().startswith("//"):
            continue

        tree = ast.parse(line.strip())

        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Expr):
            raise AssertionError(line)

        call = tree.body[0].value

        if not isinstance(call, ast.Call):
            raise AssertionError(line)

        if not isinstance(call.func, ast.Name):
            raise AssertionError(line)

        if call.keywords or not call.args:
            raise AssertionError(line)

        raw = ast.literal_eval(call.args[0])

        if type(raw) is not bytes:
            raise AssertionError(line)

        extra = []

        for arg in call.args[1:]:
            if isinstance(arg, ast.Name) and arg.id in ("true", "false"):
                extra.append(arg.id == "true")
            else:
                extra.append(ast.literal_eval(arg))

        want = (call.func.id, *extra)
        got = atom(raw)

        if raw in cases or want != got:
            raise AssertionError((raw, want, got))

        cases[raw] = got

    return cases


def accepted(raw):
    try:
        decode(raw)
    except ValueError:
        return False

    return True


def suite(lines, cases, checkout=None):
    """Check exact upstream bytes and explicit implementation decisions."""

    found = set()
    complete = 0
    projected = 0
    future = 0

    for line in lines.splitlines():
        name, digest, text = line.split()
        raw = b"" if text == "-" else bytes.fromhex(text)

        if name in found or hashlib.sha256(raw).hexdigest() != digest:
            raise AssertionError(name)

        found.add(name)

        if checkout:
            original = checkout / "test_parsing" / name

            if original.read_bytes() != raw:
                raise AssertionError(("upstream bytes", name))

        if name.startswith("y_"):
            want = True
        elif name.startswith("n_"):
            want = False
        elif name.startswith("i_number_"):
            # Exact numeric spellings require no numeric conversion.
            want = True
        elif name.startswith(("i_structure_", "i_string_")):
            # The selected cases contain a BOM or unmatched surrogate.
            want = False
        else:
            raise AssertionError(("unclassified fixture", name))

        if accepted(raw) != want:
            raise AssertionError(("document", name))

        if name.startswith(("i_structure_", "i_string_", "y_string_")):
            future += 1
            continue

        if raw.startswith(b"["):
            if not raw.endswith(b"]"):
                raise AssertionError(name)

            part = raw[1:-1]
            projected += 1
        else:
            part = raw
            complete += 1

        if part not in cases or (cases[part][0] != "bad") != want:
            raise AssertionError(("atom", name))

    if (len(found), complete, projected, future) != (28, 9, 15, 4):
        raise AssertionError((len(found), complete, projected, future))

    print(
        "JSONTestSuite PASS",
        len(found),
        "files,",
        complete,
        "complete atom cases,",
        projected,
        "projected cases,",
        future,
        "future document cases",
    )


def many(n):
    return b"[" + b"0," * (n - 1) + b"0]"


def boundaries():
    count = 0

    for n in (1023, 1024, 1025):
        raw = b"7" * n
        want = ("number", raw) if n <= 1024 else ("bad",)

        if atom(raw) != want:
            raise AssertionError(("number", n))

        count += 1

    for n in (CAP - 1, CAP, CAP + 1):
        if accepted(b" " * (n - 1) + b"0") != (n <= CAP):
            raise AssertionError(("input", n))

        count += 1

    for raw, want in [
        (b"[" * 64 + b"0" + b"]" * 64, True),
        (b"[" * 65 + b"0" + b"]" * 65, False),
        (b'"' + b"a" * 262144 + b'"', True),
        (b'"' + b"a" * 262145 + b'"', False),
        (many(16384), True),
        (many(16385), False),
        (b"[" + many(16384) + b"," + many(16381) + b"]", True),
        (b"[" + many(16384) + b"," + many(16380) + b",[]]", True),
        (b"[" + many(16384) + b"," + many(16382) + b"]", False),
        (b'"\xed\xa0\x80"', False),
        (b'"\\uD800\\uDC00"', True),
        (b'{"\\uD800":0}', False),
        (b'"\x01"', False),
    ]:
        if accepted(raw) != want:
            raise AssertionError((len(raw), want))

        count += 1

    if unique(decode(b'{"mer\\u0067ed":true}'), "merged") != [True]:
        raise AssertionError("escaped key")

    count += 1

    duplicate = decode(b'{"a":1,"\\u0061":2}')

    if len(duplicate) != 2:
        raise AssertionError("duplicate preservation")

    try:
        unique(duplicate, "a")
    except ValueError:
        count += 1
    else:
        raise AssertionError("duplicate lookup")

    print("JSON oracle boundaries and policies PASS", count)


def main():
    if len(sys.argv) > 2:
        raise SystemExit("usage: json_cases.py [JSONTestSuite-directory]")

    checkout = Path(sys.argv[1]) if len(sys.argv) == 2 else None

    license_bytes = (HERE / "JSONTestSuite.LICENSE").read_bytes()

    if hashlib.sha256(license_bytes).hexdigest() != LICENSE_SHA:
        raise AssertionError("JSONTestSuite license hash")

    if checkout and (checkout / "LICENSE").read_bytes() != license_bytes:
        raise AssertionError("upstream license")

    source = SOURCE.read_text(encoding="utf-8")
    start = "// BEGIN JSON ATOM CATALOG"
    end = "// END JSON ATOM CATALOG"

    if source.count(start) != 1 or source.count(end) != 1:
        raise AssertionError("catalog markers")

    body = source.split(start, 1)[1].split(end, 1)[0]
    cases = catalog(body)

    if len(cases) != 69:
        raise AssertionError(("literal count", len(cases)))

    print("JSON atom catalog PASS", len(cases), "distinct cases")

    suite((HERE / "json_suite.txt").read_text(), cases, checkout)
    boundaries()

    print("JSONTestSuite revision", REVISION)


if __name__ == "__main__":
    main()
