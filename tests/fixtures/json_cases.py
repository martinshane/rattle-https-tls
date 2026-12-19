#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independent bounded JSON oracle and Rattle atom, string, tape and document fixture audit.

Run from the repository root:

    python3 -B tests/fixtures/json_cases.py

Optionally compare fixture bytes against an upstream checkout:

    python3 -B tests/fixtures/json_cases.py /path/to/JSONTestSuite

Upstream JSONTestSuite commit:
    1ef36fa01286573e846ac449e8683f8833c5b26a

String session 2 adds json_strings.txt alongside json_suite.txt.
See JSONTestSuite.LICENSE for the upstream MIT license.

The Python oracle already describes the intended document profile.
The Rattle string parser accepts scalar escapes and adjacent surrogate pairs.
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


def string_result(raw):
    """Expected result for the string entry point."""

    try:
        value = decode(raw)
    except ValueError:
        return ("bad",)

    if type(value) is not str:
        return ("bad",)

    return ("string", value.encode("utf-8"))


def lexical_rows(raw):
    """Recognize tokens only. The offsets are measured in bytes."""

    if len(raw) > CAP:
        raise ValueError("input")

    text = raw.decode("utf-8", "strict")
    decoder = json.JSONDecoder(
        strict=True,
        parse_int=Number,
        parse_float=Number,
        parse_constant=forbidden,
    )

    spaces = " \t\r\n"
    marks = "{}[]:,"
    delimiters = spaces + marks + '"'
    i = offset = 0
    rows = []

    while i < len(text):
        c = text[i]

        if c in spaces:
            i += 1
            offset += 1
            continue

        if len(rows) == 65536:
            raise ValueError("tokens")

        if c in marks:
            j, tag = i + 1, c
        else:
            value, j = decoder.raw_decode(text, i)

            if type(value) is str:
                value.encode("utf-8", "strict")
                tag = "s"
            else:
                if j < len(text) and text[j] not in delimiters:
                    raise ValueError("atom delimiter")

                if type(value) is Number:
                    tag = "#"
                elif value is None:
                    tag = "n"
                elif type(value) is bool:
                    tag = "t" if value else "f"
                else:
                    raise AssertionError("unexpected container")

        end = offset + len(text[i:j].encode("utf-8"))

        if tag == "s" and end - offset > 262146:
            raise ValueError("string")

        rows.append((tag, offset, end))
        i, offset = j, end

    return rows


def lexical(raw):
    """Catalog offsets are compact bytes only for the small literal cases."""
    try:
        rows = lexical_rows(raw)
    except ValueError:
        return ("bad",)

    return (
        "tape",
        "".join(t for t, _, _ in rows).encode("ascii"),
        bytes(a for _, a, _ in rows),
        bytes(b for _, _, b in rows),
    )


def tape_boundaries():
    count = 0

    for limit, build in [
        (65536, lambda n: b"," * n + b" \r\n"),
        (CAP, lambda n: b" " * (n - 1) + b"0"),
        (1024, lambda n: b"7" * n),
        (262144, lambda n: b'"' + b"a" * n + b'"'),
    ]:
        for n in (limit - 1, limit, limit + 1):
            raw = build(n)

            try:
                rows = lexical_rows(raw)
            except ValueError:
                if n <= limit:
                    raise
            else:
                if n > limit:
                    raise AssertionError(("accepted over limit", limit, n))

                if limit == 65536:
                    want = (n, (",", n - 1, n))
                elif limit == CAP:
                    want = (1, ("#", n - 1, n))
                elif limit == 1024:
                    want = (1, ("#", 0, n))
                else:
                    want = (1, ("s", 0, n + 2))

                if (len(rows), rows[-1]) != want:
                    raise AssertionError((limit, n, want))

            count += 1

    print("JSON tape boundaries PASS", count)


def catalog(lines, oracle):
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
        got = oracle(raw)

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


def suite(lines, atoms, strings, checkout=None):
    """Check exact upstream bytes and explicit implementation decisions."""

    found = set()

    # Complete atoms, projected atoms, complete strings, projected
    # strings, outside-domain BOM object.
    counts = [0, 0, 0, 0, 0]

    for line in lines:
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
            # Selected cases contain BOM, unmatched surrogate or
            # a surrogate encoded directly as invalid UTF-8.
            want = False
        else:
            raise AssertionError(("unclassified fixture", name))

        if accepted(raw) != want:
            raise AssertionError(("document", name))

        if name == "i_structure_UTF-8_BOM_empty_object.json":
            if strings.get(raw) != ("bad",):
                raise AssertionError(name)
            counts[4] += 1
            continue

        projected = raw.startswith(b"[")

        if projected and not raw.endswith(b"]"):
            raise AssertionError(name)

        part = raw[1:-1] if projected else raw

        if "_string_" in name or name == "y_structure_lonely_string.json":
            result = strings[part]
            counts[2 + int(projected)] += 1
        else:
            result = atoms[part]
            counts[int(projected)] += 1

        if (result[0] != "bad") != want:
            raise AssertionError(("primitive", name, result))

    if len(found) != 44 or counts != [9, 15, 5, 14, 1]:
        raise AssertionError((len(found), counts))

    print("JSONTestSuite PASS 44 files, atoms 9+15, strings 5+14,"
          " 1 BOM object")


def document_result(raw):
    return ("yes",) if accepted(raw) else ("bad",)


def documents(lines, cases, checkout):
    extra = (HERE / "json_documents.txt").read_text().splitlines()
    if len(extra) != 18:
        raise AssertionError(len(extra))

    names = set()
    originals = set()
    passed = 0

    for i, line in enumerate(lines + extra):
        name, digest, text = line.split()
        raw = b"" if text == "-" else bytes.fromhex(text)

        if name in names or raw in originals:
            raise AssertionError(("duplicate document", name))

        if hashlib.sha256(raw).hexdigest() != digest:
            raise AssertionError(("hash", name))

        if checkout and (checkout / "test_parsing" / name).read_bytes() != raw:
            raise AssertionError(("upstream document", name))

        names.add(name)
        originals.add(raw)

        if i >= len(lines):
            if not name.startswith(("y_", "n_")) or lexical(raw)[0] != "tape":
                raise AssertionError(("structural fixture", name))
            want = name.startswith("y_")
        else:
            # suite() has already checked the original y/n/i decisions.
            want = accepted(raw)

        if cases.get(raw) != (("yes",) if want else ("bad",)):
            raise AssertionError(("complete document", name))

        passed += want

    if (len(originals), passed) != (62, 31):
        raise AssertionError((len(originals), passed))

    print("JSONTestSuite document PASS 62 complete inputs, 31 accepted, 31 rejected")


def document_boundaries():
    count = 0

    def check(raw, want, size=None):
        nonlocal count
        if accepted(raw) != want:
            raise AssertionError(("document boundary", len(raw), want))
        if size is not None:
            # Count independently of the production tape cap.
            value = json.loads(raw, object_pairs_hook=Pairs)
            if tokens(value) != size:
                raise AssertionError(("token count", size))
        count += 1

    for n in (63, 64, 65):
        check(b"[" * n + b"0" + b"]" * n, n <= 64)
        check(b'{"k":' * n + b"0" + b"}" * n, n <= 64)

    for n in (16383, 16384, 16385):
        check(many(n), n <= 16384)
        check(b'{' + b'"":0,' * (n - 1) + b'"":0}', n <= 16383,
              4 * n + 1 if n <= 16384 else None)

    for n, extra, size in [(16381, b"", 65535), (16380, b",[]", 65536),
                           (16382, b"", 65537)]:
        raw = b"[" + many(16384) + b"," + many(n) + extra + b"]"
        check(raw, size <= 65536, size)

    print("JSON document boundaries PASS", count)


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

    def read(path, kind, oracle):
        source = path.read_text(encoding="utf-8")
        start = f"// BEGIN JSON {kind} CATALOG"
        end = f"// END JSON {kind} CATALOG"

        if source.count(start) != 1 or source.count(end) != 1:
            raise AssertionError(("catalog markers", kind))

        body = source.split(start, 1)[1].split(end, 1)[0]
        return catalog(body, oracle)

    atoms = read(SOURCE, "ATOM", atom)
    strings = read(SOURCE.with_name("string_tests.rt"), "STRING", string_result)

    counts = tuple(sum(v[0] == k for v in strings.values())
                   for k in ("string", "bad"))

    if len(atoms) != 69 or len(strings) != 100 or counts != (39, 61):
        raise AssertionError((len(atoms), len(strings), counts))

    print("JSON atom catalog PASS 69 distinct cases")
    print("JSON string catalog PASS 100 cases, 39 decoded, 61 rejected")

    lines = (HERE / "json_suite.txt").read_text().splitlines()
    lines += (HERE / "json_strings.txt").read_text().splitlines()

    suite(lines, atoms, strings, checkout)

    tapes = read(SOURCE.with_name("tape_tests.rt"), "TAPE", lexical)
    passed = sum(v[0] == "tape" for v in tapes.values())

    if (len(tapes), passed) != (80, 44):
        raise AssertionError((len(tapes), passed))

    print("JSON tape catalog PASS 80 cases, 44 tokenized, 36 rejected")

    n_ok = 0

    for line in lines:
        name, _, text = line.split()
        raw = b"" if text == "-" else bytes.fromhex(text)
        ok = tapes[raw][0] == "tape"

        want = accepted(raw) or name in (
            "n_single_space.json", "n_structure_no_data.json",
        )

        if ok != want:
            raise AssertionError(("tape", name))

        n_ok += ok

    if n_ok != 24:
        raise AssertionError(n_ok)

    print("JSONTestSuite tape PASS 44 complete inputs, 24 tokenized, 20 rejected")
    tape_boundaries()

    cases = read(SOURCE.parent / "document" / "tests.rt",
                 "DOCUMENT", document_result)
    passed = sum(v == ("yes",) for v in cases.values())
    tokenized = sum(lexical(raw)[0] == "tape" for raw in cases)

    if (len(cases), passed, tokenized) != (100, 40, 80):
        raise AssertionError((len(cases), passed, tokenized))

    print("JSON document catalog PASS 100 cases, 40 accepted, 60 rejected")
    documents(lines, cases, checkout)
    document_boundaries()

    def merged(raw):
        try:
            values = unique(decode(raw), "merged")
        except ValueError:
            return ("miss",)
        if len(values) == 1 and type(values[0]) is bool:
            return ("hit", values[0])
        return ("miss",)

    lookups = read(SOURCE.with_name("lookup_tests.rt"), "LOOKUP", merged)
    hits = sum(v[0] == "hit" for v in lookups.values())
    large = b'{"items":' + many(16384) + b',"merged":false}'
    if (len(lookups), hits, merged(large)) != (28, 9, ("hit", False)):
        raise AssertionError("lookup catalog")
    print("JSON lookup PASS 28 literals, 9 hits, 19 misses, 1 large object")

    def echo_result(raw):
        try:
            values = unique(decode(raw), "data")
        except ValueError:
            return ("no_echo",)
        # Number subclasses str. Only actual JSON strings qualify.
        if len(values) == 1 and type(values[0]) is str:
            return ("echo", values[0] == "rattle-ok")
        return ("no_echo",)

    echoes = read(SOURCE, "ECHO", echo_result)
    counts = tuple(list(echoes.values()).count(row)
                   for row in (("echo", True), ("echo", False), ("no_echo",)))
    if counts != (6, 6, 16):
        raise AssertionError(("echo catalog", counts))
    print("JSON string equality PASS 28 literals, 6 equal, 6 unequal, 16 absent")
    boundaries()

    print("JSONTestSuite revision", REVISION)


if __name__ == "__main__":
    main()
