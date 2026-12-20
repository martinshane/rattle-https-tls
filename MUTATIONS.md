# Mutation checks

The tables record 173 distinct proof rejections across changes to
implementations, specifications and grammars. Four axiom enforcement
checks (A01–A04) and ten runtime observations (C01–C10) are separate.

The URL rows below were run on 2026-12-19 on an x86-64 RunPod CPU pod
(the `--config=recheck` build of `//url:url`, upstream rev `3237c149`).
Each mutation was applied alone, the library build was rerun, and the
baseline was restored and rebuilt green afterwards.

## Procedure

Run each mutation independently on a disposable copy of a clean,
successfully verified baseline.

1. Record the baseline commit, upstream Rattle revision and build flags.
2. Apply exactly the indicated mutation.
3. Run the affected library build and capture its exit status and log.
4. Confirm that an applicable proof obligation failed.
5. Restore the baseline before applying another mutation.
6. Recheck the clean baseline.

A syntax error, unavailable dependency, timeout or resource limit
does not establish that a mutation was detected by the proof.

For each completed row record the failing function or lemma, the
specific goal or type mismatch, the command and the observed result.

## URL parser

| ID | File | Mutation | Expected detection | Status |
|---|---|---|---|---|
| U01 | `url/src/fields.rt` | Change default port from 443 to 80 | `fields-port` exact result | Rejected: `fields-port` goal `returns` (line 99) |
| U02 | `url/src/fields.rt` | Change maximum label width from 63 to 64 | `fields-label_step` exact result or label invariant | Rejected: `fields-label_step` goal `returns` (line 25) |
| U03 | `url/src/fields.rt` | Accept a single zero as a port | `fields-digits` exact result or port bounds | Rejected: `fields-digits` goals `loop-b-init` and `returns` (line 89) |
| U04 | `url/src/component.rt` | Return true after an incomplete percent escape | `component-chars` exact result | Rejected: `component-chars` goal `returns` (line 56), `result = true` |
| U05 | `url/src/scan.rt` | Convert a present empty query suffix to `None` | `scan-divide` suffix contract | Rejected: `scan-divide` goal `returns-clause-right` (line 112) |
| U06 | `url/src/lib.rt` | Replace a query consisting of `+` with a space | `finish` exact result or validity invariant | Rejected: `finish` goals `invariant_of-result` and `returns` (line 126) |
| U07 | `url/src/scan.rt` | Return the path after the first slash, omitting that slash | `scan-path` path contract | Rejected: `scan-path` goal `returns-clause-path` (line 128) |
| U08 | `url/src/component.rt`, `url/specs/Lib.antt` | Consistently permit raw CR as an ordinary component byte in both implementation and executable specification | Independent `target_clean` proof in `url/specs/Safety.antt` | Rejected: `url/specs/Safety.antt:264` (`target_clean`, byte 13): expected `ordinary false 13 ≡ false` |

U03 must change both checks preventing the spelling `0` from
succeeding. Changing only the final numeric test leaves the earlier
leading-zero rejection in place.

U08 is a coordinated mutation of the implementation and its executable
reference. The implementation still matches its (mutated) reference, so
the exact-result goals pass; the build fails only because the separate
byte-exclusion theorem `target_clean` still forbids CR. This is the row
that shows the safety property is independent of the reference parser.

U06 was written as a `match` on the optional query inside `finish`; U07
returns the text after the first slash instead of re-slicing from it.
Both compiled, so the rejection is a proof failure, not a syntax error.

## Commands

```bash
bazel build --jobs=12 --config=recheck //url:url
bazel test --jobs=12 --config=recheck //url:url_test --test_output=errors
bazel build --jobs=12 --config=recheck //url/grammar:url_grammar
```

## Baseline evidence

| Property | Recorded value |
|---|---|
| Repository commit | The commit that adds this table |
| Upstream Rattle revision | `3237c1496bb7566637d2bacf51c67d8c984d4e56` |
| Compiler digest | `rattle` SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` (matches independent bootstraps in anthropics/rattle#13) |
| Toolchain image digest | Not used for this run (prebuilt compiler installed into a source checkout at the same revision) |
| Proof configuration | `--config=recheck` (`--define=checked=off`), `--jobs=12` |
| URL library theorem | `bazel build //url:url` passes |
| URL tests | `bazel test //url:url_test` passes (12 test functions over 125 catalog inputs) |
| Independent safety theorem | Passes as part of `//url:url` (`url/specs/Safety.antt`) |
| Grammar equivalence theorem | `bazel build //url/grammar:url_grammar` passes |
| Mutations detected | 8 of 8 (U01–U08) |

## FFI smoke adapter

Apply each implementation mutation independently to
`ffi_smoke/src/lib.rt`, leaving its contracts unchanged.

| ID | Function | Mutation | Expected detection | Status |
|---|---|---|---|---|
| F01 | `prefix` | Replace `Some(out.split_at(count as usize).0)` with `Some(out)` | Exact reported-length clause | Rejected: `prefix` goal `returns` (line 37) |
| F02 | `prefix` | Change `.0` to `.1` after `split_at` | Exact length or prefix-content clause | Rejected: `prefix` goal `returns` (line 37) |
| F03 | `prefix` | Change `count < 0` to `count <= 0` | The `None` branch requires a strictly negative count | Rejected: `prefix` goal `returns-then-count-le0` (line 34) |

Run each with the following command.

```bash
bazel build --jobs=12 --config=recheck --config=foreign //ffi_smoke:ffi_smoke
```

The proof permits a zero-byte success even though the current C pattern
always writes at least three bytes on success. F03 checks that the
adapter handles every result admitted by the foreign contract.

## Foreign axiom enforcement

These checks exercise build and verdict enforcement separately from
the adapter's functional proofs.

| ID | Target | Mutation | Expected detection | Status |
|---|---|---|---|---|
| A01 | `//ffi_smoke/check:smoke` | Remove the `axioms` attribute | Bazel refuses a proved foreign binary without named axioms | Rejected: `smoke calls foreign code, so it needs either foreign axioms or proved = False` |
| A02 | `//ffi_smoke/check:smoke` | Replace the allowed function with `ffi_smoke::ffi::wrong_name` | The compiler rejects the actual import as an unlisted axiom | Rejected: `the program takes the contract of ffi_smoke::ffi::smoke_exchange as an axiom, and no --axiom allows that` |

```bash
bash scripts/check-axiom-rejection.sh
```

The script checks a working copy of the consumer in a temporary
package and requires the expected diagnostic in each failing build.

Changing C alone may violate a foreign axiom without producing a
Rattle proof failure. C behavior is covered separately by runtime
tests and review of the trusted implementation.

## HTTP request builder

Run on 2026-12-19 on the same kind of RunPod pod (`--config=recheck`
build of `//request:request`, which also checks the test harness's
theorem). Each mutation was applied alone to a verified baseline; the
baseline was restored and rebuilt green afterwards (rc 0).

| ID | File | Mutation | Expected detection | Status |
|---|---|---|---|---|
| R01 | `request/src/wire.rt` | Remove the three writes of the generated Content-Length line in POST | `wire-fixed` exact bytes | Rejected: `wire-fixed` goal `returns` (line 84) |
| R02 | `request/src/size.rt` | Change the final `total > 8190` guard to `total > 8189` | `size-measure` exact acceptance boundary | Rejected: `size-measure` goal `returns-then-total-gt8189-clause-exact` (line 97) |
| R03 | `request/src/fields.rt` | Permit CR in `value_byte` | `fields-value_byte` exact result | Rejected: `fields-value_byte` goal `returns` (line 71) |
| R04 | `request/src/fields.rt` | Remove the case-insensitive `accept-encoding` exclusion | `fields-forbidden` exact result | Rejected: `fields-forbidden` goal `returns` (line 107) |
| R05 | `request/src/wire.rt` | Write `HTTP/1.0` in the request line | `wire-common` exact bytes | Rejected: `wire-common` goal `returns` (line 61) |
| R06 | `request/src/lib.rt` | Change the body rejection threshold from `1048576` to `1048575` | `build` exact acceptance boundary | Rejected: `build` goal `returns-then-len-gt1048575` (line 37) |
| R07 | `request/src/lib.rt` | Permit 33 caller headers | `build` exact header-count policy | Rejected: `build` goal `returns` (line 59) |
| R08 | `request/src/wire.rt` | Replace `u.authority()` with `u.host()` | `wire-common` preservation of an explicit port | Rejected: `wire-common` goal `returns` (line 61) |
| R09 | `request/src/size.rt` | Change the decimal recursion threshold from `n >= 10` to `n > 10` | `size-width` exact decimal width | Rejected: the `size-width-returns` answer in `request/proofs/Lib.antt:100` no longer proves (`grind` found no proof) |
| R10 | `request/src/fields.rt`, `request/specs/Lib.antt` | Consistently permit raw CR in header values in both code and executable specification | Independent `field_good` proof in `request/specs/Safety.antt` | Rejected: `request/specs/Safety.antt:161` (`field_good`, byte 13): expected `value_byte 13 ≡ false` |

```bash
bazel build --jobs=12 --config=recheck //request:request
bazel test --jobs=12 --config=recheck //request:request_test --test_output=errors
python3 -B tests/fixtures/requests.py
```

R10 is the coordinated mutation. Add `b == b'\r'` to the implementation
of `value_byte` and `eqb b 13` to the corresponding executable
specification. Leave the independent framing theorem unchanged.

The expected failure is the proof that a validated caller value lacks
CR. A runtime fixture failure alone does not count as proof detection.

Record the baseline commit, proof configuration, failing obligation
and diagnostic for each completed mutation.

## HTTP response head and framing

Run on 2026-12-19 on the same kind of RunPod pod (`--config=recheck`
build of `//response:response`). Each mutation was applied alone; the
baseline was restored and rebuilt green afterwards (rc 0).

Apply each mutation independently. For each replacement require
exactly one occurrence of the old text in the specified file.

| ID | File | Old text | New text | Expected detection | Status |
|---|---|---|---|---|---|
| P01 | `response/src/head.rt` | `!scan::same(version, b"HTTP/1.1")` | `!scan::same(version, b"HTTP/1.0")` | `head-status` exact protocol version | Rejected: `head-status` goals `returns-then-not-same` (line 52) and `returns` (line 57) |
| P02 | `response/src/head.rt` | `raw.len() != 3` | `raw.len() != 2` | `head-checked_code` exact status width | Rejected: `head-checked_code` goal `returns-then-not-value_chars` (line 27) |
| P03 | `response/src/scan.rt` | `has(row, b'\n')` | `has(row, b'\t')` | `scan-line` bare-LF exclusion | Rejected: `scan-line` goals `returns-then-not-prefix` (line 96) and `returns` (line 99) |
| P04 | `response/src/head.rt` | `more(99, Framing::Absent, rest)` | `more(98, Framing::Absent, rest)` | `head-one` exact field budget | Rejected: `head-one` goals `returns-in_err-state` (line 198) and `returns` (line 200) |
| P05 | `response/src/fields.rt` | `Framing::Fixed(_) => None,` | `Framing::Fixed(_) => Some(next),` | `fields-insert` duplicate CL and CL-before-TE rejection | Rejected: `fields-insert` goal `returns` (line 163) |
| P06 | `response/src/fields.rt` | `Framing::Chunked => None,` | `Framing::Chunked => Some(next),` | `fields-insert` TE-before-CL and duplicate TE rejection | Rejected: `fields-insert` goal `returns` (line 163) |
| P07 | `response/src/fields.rt` | `if next > 1048576 {` | `if next >= 1048576 {` | `fields-number` inclusive decimal bound | Rejected: `fields-number` goal `returns-then-next-ge1048576` (line 145) |
| P08 | `response/src/lib.rt` | `Framing::Fixed(k) => n == k,` | `Framing::Fixed(k) => n >= k,` | `matches_length` rejection of surplus body bytes | Rejected: `matches_length` goal `returns` (line 110) |
| P09 | `response/src/lib.rt` | `Framing::Absent => closed,` | `Framing::Absent => true,` | `matches_length` authenticated-close policy | Rejected: `matches_length` goal `returns` (line 110) |
| P10 | `response/src/lib.rt` and `response/specs/Lib.antt` | See coordinated edits below | Permit short fixed-length bodies | Independent `length_exact` theorem in `response/specs/Safety.antt` | Rejected: `response/specs/Safety.antt:41` (`length_exact`): expected `eqb n k ≡ true`, got `matches_length closed (Fixed k) n ≡ true` |

For P10 make both replacements together.

| File | Old text | New text |
|---|---|---|
| `response/src/lib.rt` | `Framing::Fixed(k) => n == k,` | `Framing::Fixed(k) => n <= k,` |
| `response/specs/Lib.antt` | `matches_length _ (Fixed k) n = eqb n k` | `matches_length _ (Fixed k) n = leb n k` |

The coordinated implementation and executable specification now
agree on accepting truncated fixed-length responses. The separate
theorem still requires exact equality with the declared length.

```bash
bazel build --jobs=12 --config=recheck //response:response
bazel test --jobs=12 --config=recheck //response:response_test --test_output=errors
python3 -B tests/fixtures/responses.py
```

P01–P10 cover the response head and framing. K01–K09 below cover
chunked decoding.

## HTTP chunked decoding

Run on 2026-12-19 on the same kind of RunPod pod (`--config=recheck`
build of `//response:response`). Each mutation was applied alone; the
baseline was restored and rebuilt green afterwards (rc 0). The edits
are machine-readable in
[`tests/mutations/chunks.json`](tests/mutations/chunks.json). All
implementation edits apply to `response/src/chunks.rt`.

| ID | Old text | New text | Expected detection | Status |
|---|---|---|---|---|
| K01 | `row.len() > 8` | `row.len() > 9` | `chunks-size` spelling bound | Rejected: `chunks-size` goal `loop-b-init` (line 45) |
| K02 | `n = n * 16 + d;` | `n = n * 15 + d;` | `chunks-size` hexadecimal accumulator invariant | Rejected: `chunks-size` goal `loop-b-preserved` (line 45) |
| K03 | `if !b.is_ascii_hexdigit() {` | `if !b.is_ascii_digit() {` | `chunks-size` acceptance of hexadecimal letters | Rejected: `chunks-size` goal `returns-then-not-is_ascii_digit` (line 47) |
| K04 | `scan::prefix(after, b"\r\n")` | `scan::prefix(after, b"\n\n")` | `chunks-piece` exact delimiter | Rejected: `chunks-piece` goal `returns-then-not-prefix` (line 82) |
| K05 | `after.split_at(2).1` | `after.split_at(1).1` | `chunks-piece` exact remaining suffix | Rejected: `chunks-piece` goal `returns` (line 85) |
| K06 | `count <= 1048576 - total` | `count < 1048576 - total` | `chunks-room` inclusive aggregate limit | Rejected: `chunks-room` goal `returns` (line 92) |
| K07 | `out.extend_from_bytes(part);` | `out.extend_from_bytes(b"");` | `chunks-walk` accumulated output invariant | Rejected: `chunks-walk` goal `pump-preserved` (line 132) |
| K08 | `walk(input, 4096)` | `walk(input, 4095)` | `chunks-decode` exact positive-frame budget | Rejected: `chunks-decode` goal `returns` (line 140) |
| K09 | Coordinated, see below | Accept trailing bytes after the last chunk | Independent `terminal_empty` theorem | Rejected: `response/specs/ChunkGrammar.antt:292` (`terminal_empty`): expected `true ≡ false`, got `true ≡ terminal (x' ∷ x'')` |

K09 makes both edits together, so the implementation and the
executable specification agree on accepting bytes after the final
empty trailer section (for example `0\r\n\r\nx`):

| File | Old text | New text |
|---|---|---|
| `response/src/chunks.rt` | `scan::empty(rest)` | `rest.len() == rest.len()` |
| `response/specs/Lib.antt` | `terminal rest = empty rest` | `terminal _ = true` |

Only the separately stated chunk grammar catches it.

After the chunked change, P01–P10 were rerun on the new baseline and
all ten were still rejected by the same functions (P08/P09 now at
`matches_length` line 122, P10 at `response/specs/Safety.antt:46`).

## TLS adapter and conditional consumer

Apply each replacement independently and require exactly one
occurrence of its old text in the specified file. Keep the contracts
and the foreign declaration unchanged.

| ID | File | Old text | New text | Expected detection | Status |
|---|---|---|---|---|---|
| T01 | `tls/src/lib.rt` | `Some(out.split_at(count as usize).0)` | `Some(out)` | `prefix` exact successful length | Rejected: `prefix` goal `returns` (line 41) |
| T02 | `tls/src/lib.rt` | `out.split_at(count as usize).0` | `out.split_at(count as usize).1` | `prefix` exact prefix and length | Rejected: `prefix` goal `returns` (line 41) |
| T03 | `tls/src/lib.rt` | `if count < 0 {` | `if count <= 0 {` | `prefix` rejection requires a negative count | Rejected: `prefix` goal `returns-then-count-le0` (line 38) |
| T04 | `tls/src/lib.rt` | `(count, prefix(count, out))` | `(-1, prefix(count, out))` | `fetch` reported count must equal the successful prefix length | Rejected: `fetch` goal `returns-clause-reported` (line 93) |
| T05 | `tls/check/src/main.rt` | `(0i64 - count) as u8` | `1` | `failure` exact transport error conversion | Rejected: `failure` goal `returns` (line 30) |
| T06 | `tls/check/src/main.rt` | `response::parse_closed(bytes)` | `response::parse(bytes)` | `judge` exact authenticated-close interpretation | Rejected: `judge` goal `returns-else-parse-clause-exact` (line 48) |
| T07 | `tls/check/src/main.rt` | `if reply.head.status == 200 {` | `if reply.head.status == 404 {` | `judge` exact HTTP success criterion | Rejected: `judge` goal `returns-clause-exact` (line 55) |
| T08 | `tls/check/src/main.rt` | `return 67;` | `return 0;` | `judge` rejects an unsuccessful HTTP parse | Rejected: `judge` goal `returns-else-parse_closed-clause-exact` (line 48) |

For T01 through T04 run:

```bash
bazel build --jobs=12 --config=recheck //tls:tls
```

For T05 through T08 run:

```bash
bazel build --jobs=12 --config=recheck //tls/check:probe
```

T06 changes the interpretation of a successful exchange. A valid
close-delimited HTTP response distinguishes the two parsers. The
consumer's contract explicitly requires the authenticated-close
interpretation.

These mutations exercise conditional Rattle proofs. Their results
depend on the foreign contract remaining in force.

## TLS axiom enforcement

| ID | Target | Mutation | Expected detection | Status |
|---|---|---|---|---|
| A03 | `//tls/check:probe` | Remove the `axioms` attribute | Bazel refuses a proved foreign consumer without named axioms | Rejected: `probe calls foreign code, so it needs either foreign axioms or proved = False` |
| A04 | `//tls/check:probe` | Replace `tls::ffi::https_exchange` with `tls::ffi::wrong_name` | The compiler rejects the actual import as an unlisted axiom | Rejected: `the program takes the contract of tls::ffi::https_exchange as an axiom, and no --axiom allows that` |

```bash
bash scripts/check-tls-axioms.sh
```

The script checks five inventories for the probe, both TLS test
harnesses and the GET and POST demos. It builds a temporary copy of
the probe successfully before exercising A03 and A04.

## TLS runtime checks

These checks exercise trusted implementation behavior outside the
Rattle proof.

| ID | Behavior under test | Expected observation | Status |
|---|---|---|---|
| C01 | Accept a compatible trusted HTTPS host | `badssl.com` exits 0 | Observed 0 |
| C02 | Reject an expired certificate | `expired.badssl.com` exits 11 | Observed 11 |
| C03 | Reject a hostname mismatch | `wrong.host.badssl.com` exits 12 | Observed 12 |
| C04 | Reject a self-signed certificate | `self-signed.badssl.com` exits 13 | Observed 13 |
| C05 | Reject an untrusted root | `untrusted-root.badssl.com` exits 13 | Observed 13 |
| C06 | Accept an exact-capacity response followed by TLS closure | Loopback returns the exact response length | Observed 41 at capacity 41 and 42 |
| C07 | Reject the same response followed by bare TCP EOF | Loopback returns -6 | Observed -6 |
| C08 | Reject additional application data beyond capacity | Loopback returns -7 and preserves the guard byte | Observed -7 (capacity 40 and 0) |
| C09 | Check the server name even when the common name matches and SAN differs | Loopback returns -12 | Observed -12 |
| C10 | Send the original hostname in SNI | Loopback server observes `localhost` | Observed (checked in every loopback case) |

```bash
bash tests/tls-network.sh
python3 -B tests/tls-loopback.py /path/to/bearssl-0.6.tar.gz
```

A mutation that disables certificate identity checking in C can
preserve every declared Rattle postcondition. The conditional proof
therefore supplies no evidence against that mutation. C03 and C09
exercise the corresponding runtime behavior.

Observed example (2026-12-19): changing `br_ssl_client_reset(&s->client, name, 0)`
to pass `NULL` (no SNI and no server-name check in BearSSL) left
`bazel build //tls/check:probe` green (rc 0). `tests/tls-loopback.py`
failed on its first case (`AssertionError: ('clean', [None], 41, 41, ...)`:
the server received no server name). After restoring the line the
loopback test passed 6/6 again. This is a runtime detection, not a
proof result, and is not counted with the T rows.

Likewise, a C implementation that reports bare TCP EOF as clean
closure may still satisfy the signed-count and slice-length clauses.
C07 exercises that behavior independently.

A DNS failure, timeout, unrelated handshake error or HTTP parsing
failure does not establish successful certificate rejection.

Record actual exit statuses, the observation date, the source
revision, the binary and anchor digests and any unexpected
diagnostics. Keep runtime results separate from the count of
proof-detected mutations.

## JSON: non-string values (session 1)

Run 2026-12-19 on an x86-64 RunPod CPU pod, upstream `3237c149`,
`bazel build --config=recheck --jobs=12 //json:json`, applying the
edits in `tests/mutations/json-atoms.json` one row at a time (each edit site matched exactly once; baseline restored and rebuilt
green, rc 0, after the run). Each row failed at the goal named below.

| ID | Change | Intended check | Result |
|---|---|---|---|
| J01 | Complete-input limit 1048576 → 1048577 | `parse_atom` exact result | Rejected: `parse_atom` goal `returns` (lib.rt line 90) |
| J02 | Number spelling limit 1024 → 1025 | `number-valid` exact result | Rejected: `number-valid` goal `returns` (number.rt line 141) |
| J03 | Admit form feed as whitespace | `scan-white` exact result | Rejected: `scan-white` goal `returns` (scan.rt line 28) |
| J04 | Return `true` for the literal `false` | `classify` exact result | Rejected: `classify` goal `returns-then-same-3` (lib.rt line 52) |
| J05 | Consume more integer digits after a leading zero | `number-unsigned` exact result | Rejected: `number-unsigned` goal `returns-then-b-eq48` (number.rt line 127) |
| J06 | Skip the first fraction byte without checking it is a digit | `number-fraction_digits` exact result | Rejected: `number-fraction_digits` goal `returns` (number.rt line 97) |
| J07 | Drop uppercase `E` as exponent marker | `number-marker` exact result | Rejected: `number-marker` goal `returns` (number.rt line 30) |
| J08 | Ignore bytes after the first exponent digit | `number-exponent_digits` exact result | Rejected: `number-exponent_digits` goal `returns` (number.rt line 73) |
| J09 | Accept unconsumed trailing input | `finish` exact result | Rejected: `finish` goal `returns` (lib.rt line 74) |
| J10 | Coordinated: admit a leading `+` in both the code and the executable specification | Independent `negative_sound` lemma | Rejected: `json/specs/AtomGrammar.antt:223:30`, expected `eqb b 45 ≡ true`, got `negative b ≡ true` |

J10 shows why the separate grammar exists: with code and executable
specification changed the same way, every exact-result goal still
holds, and only `AtomGrammar.antt` (where a sign before the integer
part can only be a minus, RFC 8259 §6) fails. The tests also include
the counterexample `+1`.

## JSON: strings and short escapes (session 2)

Run 2026-12-19 on the same x86-64 RunPod CPU pod, upstream `3237c149`,
`bazel build --config=recheck --jobs=12 //json:json`, applying the
edits in `tests/mutations/json-strings.json` one row at a time (each
edit site matched exactly once; baseline restored and rebuilt green,
rc 0, after the run). J01–J10 were rerun on the new baseline afterwards
and were all rejected again.

The string parser accepts one complete JSON string with optional JSON
whitespace, strictly validated UTF-8 and the eight short escapes.
Spelling limit 262144 bytes between the quotation marks; whole input
limit 1048576 bytes. `\uXXXX` escapes are rejected in this stage and
carry explicit "deferred" test expectations.

| ID | Change | Intended check | Result |
|---|---|---|---|
| S01 | Complete-input limit raised by one | `parse_string` exact result | Rejected: `strings-parse_string` goal `returns` (strings.rt line 227) |
| S02 | Spelling limit raised by one | `content` exact result | Rejected: `strings-content` goal `returns` (strings.rt line 180) |
| S03 | Treat an escaped quote as the closing quote | closing scan | Rejected: `strings-closing` goal `returns-then-b-eq34` (strings.rt line 34) |
| S04 | Lose reverse-solidus parity in the closing scan | closing scan invariant | Rejected: `strings-closing` goal `seek-preserved` (strings.rt line 38) |
| S05 | Admit unescaped byte 31 | `plain` exact result | Rejected: `strings-plain` goal `returns` (strings.rt line 72) |
| S06 | Decode `\/` as `\` | `short` exact result | Rejected: `strings-short` goal `returns-then-b-eq47` (strings.rt line 119) |
| S07 | Append the escape code instead of the decoded byte | decoder loop invariant | Rejected: `strings-unescape` goal `loop-b-preserved` (strings.rt line 136) |
| S08 | Accept an unfinished escape at the end of the decoder input | decoder exact result | Rejected: `strings-unescape` goal `returns` (strings.rt line 156) |
| S09 | Invert the raw UTF-8 validation guard | `content` exact result | Rejected: `strings-content` goals `returns-then-utf8` and `returns` (strings.rt lines 177, 180) |
| S10 | Ignore non-whitespace after the closing quote | `finish` exact result | Rejected: `strings-finish` goal `returns` (strings.rt line 194) |
| S11 | Coordinated: decode `\n` as carriage return (13) in both the code and the executable specification | Independent `Escape` table in `StringGrammar.antt` | Rejected: `json/specs/StringGrammar.antt:266:5`, "the two types differ only where one has `13` (expected) and the other has `10` (found)" |

S11 is the paired change: with code and executable specification
changed the same way, every exact-result goal still holds, and only the
separately written escape table (`line_feed : Escape 110 10`) fails, at
the `line_feed` step of the control-escape correspondence proof.

S08 changes the private decoder; a complete public input with an
unfinished escape is also rejected earlier, by the closing-quote scan.

## JSON: `\uXXXX` escapes and surrogate pairs (session 3)

Run 2026-12-19 on the same x86-64 RunPod CPU pod, upstream `3237c149`,
`bazel build --config=recheck --jobs=12 //json:json`, applying the
edits in `tests/mutations/json-unicode.json` one row at a time (each
edit site matched exactly once; baseline restored and rebuilt green,
rc 0, after the run). Because the decoder loop changed, S01–S11 and
J01–J10 were rerun on the new baseline and were all rejected again
(S07 now fails at `walk-preserved-2`, S08 at `returns`).

The string decoder now accepts `\u` followed by four hexadecimal
digits for non-surrogate BMP scalars, and an immediately adjacent
high-surrogate/low-surrogate escape pair for supplementary scalars.
An isolated or reversed surrogate, a missing second `\u`, a
non-hexadecimal digit or an incomplete escape is rejected. Decoded bytes
are never rescanned (`"\u005cu0041"` gives the six characters `\u0041`).

The independent decoding relation gains separate `unicode_scalar` and
`surrogate_pair` constructors; the pair case uses upstream's
`Rattle.core.specs.Text.Utf16.joined` formula, not the implementation's
arithmetic, and the encoded bytes come from upstream's
`Rattle.core.specs.Text.Utf8.encode`.

| ID | Change | Intended check | Result |
|---|---|---|---|
| E01 | Lowercase hexadecimal letters start at 9 | `unicode-nibble` exact result | Rejected: `unicode-nibble` goal `returns` (unicode.rt line 25) |
| E02 | Reject accumulator 4095 before its final digit | `unicode-digits` exact accumulator | Rejected: `unicode-digits` goal `returns-then-n-gt4094` (unicode.rt line 36) |
| E03 | Multiply the hexadecimal accumulator by 15 | `unicode-digits` loop invariant | Rejected: `unicode-digits` goal `loop-b-preserved` (unicode.rt line 34) |
| E04 | Require more than four remaining bytes for one unit | `unicode-quad` exact result | Rejected: `unicode-quad` goal `returns-then-len-le4` (unicode.rt line 55) |
| E05 | Consume three digits instead of four | `unicode-quad` exact value and suffix | Rejected: `unicode-quad` goal `returns` (unicode.rt line 61) |
| E06 | Exclude high surrogate DBFF | `unicode-read` exact result | Rejected: `unicode-read` goal `returns` (unicode.rt line 134) |
| E07 | Exclude scalar E000 | `unicode-read` exact result | Rejected: `unicode-read` goal `returns` (unicode.rt line 134) |
| E08 | Require uppercase U in the second escape marker | `unicode-pair` exact result | Rejected: `unicode-pair` goal `returns-then-not-same` (unicode.rt line 101) |
| E09 | Exclude low surrogate DC00 | `unicode-pair` exact result | Rejected: `unicode-pair` goal `returns-then-low-gt57343` (unicode.rt line 107) |
| E10 | Exclude low surrogate DFFF | `unicode-pair` exact result | Rejected: `unicode-pair` goal `returns-then-low-ge57343` (unicode.rt line 107) |
| E11 | Dispatch Unicode escapes on uppercase U | `strings-unescape` decoder | Rejected: `strings-unescape` goal `walk-preserved` (strings.rt line 154) |
| E12 | Resume at the hexadecimal digits already consumed | `strings-unescape` loop invariant | Rejected: `strings-unescape` goal `walk-preserved` (strings.rt line 154) |
| E13 | Append an extra NUL after each encoded scalar | `unicode-emit` exact output | Rejected: `unicode-emit` goal `returns` (unicode.rt line 145) |
| E14 | Coordinated: surrogate offset 65536 → 65535 in both the code and the executable specification | Independent `combine_exact` (upstream `Utf16.joined`) | Rejected: `json/specs/UnicodeGrammar.antt:145:26` (`combine_exact`), "the two types differ only where one has `65536` (expected) and the other has `65535` (found)" |

E14 is the paired change: with code and executable specification
changed the same way (D800 DC00 would become U+FFFF instead of U+10000),
every exact-result goal still holds, and only the separate
correspondence to upstream's UTF-16 formula fails.

## JSON lexical tape — session 4

The bounded lexical tape records every structural punctuation byte,
validated string spelling and non-string primitive, together with its
zero-based, half-open source byte range.

The lexical entry point accepts at most 1048576 input bytes and 65536
tokens. Whitespace consumes no token slots. Existing string and number
spelling bounds continue to apply.

Lexical success establishes token spelling and source correspondence.
Container structure and the requirement for exactly one complete root
value belong to the document parser.

The independent `TapeGrammar.Covers` relation accounts for every
source byte through token productions and JSON whitespace. Its `Span`
predicate specifies absolute token boundaries by addition.

Mutation definitions are in `tests/mutations/json-tape.json`.

| ID | Change | Intended check | Result |
|---|---|---|---|
| L01 | Raise the complete-input limit by one | `tape-lex` exact result | Rejected: `tape-lex` returns |
| L02 | Reduce the token budget to 65535 | `tape-lex` exact result | Rejected: `tape-lex` returns |
| L03 | Recognize semicolon in place of colon | `tape-punct` exact result | Rejected: `tape-punct` returns |
| L04 | Remove whitespace from bare-atom boundaries | `tape-stop` exact result | Rejected: `tape-stop` returns |
| L05 | Invert the bare-atom stopping condition | `tape-tail` suffix invariant | Rejected: `tape-tail` returns-then-not-stop, seek-preserved |
| L06 | Classify the remaining suffix instead of the scanned prefix | `tape-bare` exact result | Rejected: `tape-bare` returns-in_err-atom |
| L07 | Invert the closing quotation-mark check | `tape-quoted` exact result | Rejected: `tape-quoted` returns-then-quote-eq34 |
| L08 | Validate an empty string in place of the actual spelling | `tape-quoted` content validation | Rejected: `tape-quoted` returns |
| L09 | Retain the entire suffix as a string payload | `tape-quoted` exact borrowed spelling | Rejected: `tape-quoted` returns |
| L10 | Emit every punctuation token as a comma | `tape-one` exact token kind | Rejected: `tape-one` returns-then-punct |
| L11 | Compute the starting offset from the ending suffix | `tape-located` exact offsets | Rejected: `tape-located` returns |
| L12 | Omit whitespace skipping between tokens | `tape-walk` exact sequence | Rejected: `tape-walk` returns-then-left-eq0 |
| L13 | Append each token twice | `tape-walk` loop preservation | Rejected: `tape-walk` build-preserved |
| L14 | Coordinated change giving every token a zero-width range in code and executable specification | Independent `position_sound` in `TapeGrammar.antt` | Rejected only at `TapeGrammar.antt:319:6` and `320:6` (`position_sound`; omega counterexample total=1, text length 1, end=0) |

L14 changes both executable offset calculations consistently. The
independent grammar still requires the exclusive end offset plus the
remaining source length to equal the total source length. It also
requires every token range to have positive width.

For example, the source `true` must produce a token spanning [0, 4).
The coordinated mutation would produce [0, 0).

The existing J, S and E mutation catalogs remain applicable; all 35 were
rerun after this change and rejected again, with the baseline restored
(rc 0) after each catalog.

## JSON document recognition — session 5

The document parser validates the complete bounded lexical tape with
an iterative structural recognizer.

The active frame records the required next token. Each open container
has one saved continuation in a vector. The machine distinguishes the
first position in a collection from the position after a comma.

Accepted documents retain the original input bytes and complete token
sequence, including duplicate object members.

The executable specification covers successful and unsuccessful
recognition, the exact stack transitions and the complete document
returned by the public parser.

Separate contracts bound successful collection-slot reservation and
the actual stack length after each transition. The recognition loop
also preserves the stack-length bound.

Mutation definitions are in `tests/mutations/json-document.json`.

| ID | Change | Intended check | Result |
|---|---|---|---|
| D01 | Permit another value after a complete root | `document-choose` exact transition | Rejected: `document-choose returns` |
| D02 | Enter object state on an opening square bracket | `document-value` exact transition | Rejected: `document-value returns-then-b-eq91` |
| D03 | Permit a closing square bracket immediately after an array comma | `document-choose` required array item | Rejected: `document-choose returns` |
| D04 | Use a closing brace to terminate a nonempty array | `document-choose` matching delimiter | Rejected: `document-choose returns` |
| D05 | Accept primitive tokens in place of string keys | `document-key` exact transition | Rejected: `document-key returns` |
| D06 | Require a semicolon in place of an object colon | `document-choose` colon transition | Rejected: `document-choose returns` |
| D07 | Request another key immediately after a member value | `document-choose` object continuation | Rejected: `document-choose returns` |
| D08 | Permit a closing brace immediately after an object comma | `document-choose` required object key | Rejected: `document-choose returns` |
| D09 | Use a colon in place of a collection comma | `document-separator` exact transition | Rejected: `document-separator returns-then-mark-2` |
| D10 | Reduce the collection bound to 16383 | `document-slot` exact result | Rejected: `document-slot returns-clause-exact` |
| D11 | Omit the array element-count increment | `document-item` exact continuation | Rejected: `document-item returns` |
| D12 | Exchange the saved parent and active child states | `document-execute` next frame and saved stack | Rejected: `document-execute returns-clause-next/saved` |
| D13 | Report success on a rejected transition | `document-accepts` exact result | Rejected: `document-accepts returns-else-execute` |
| D14 | Accept at EOF whenever either the root is complete or the stack is empty | `document-accepts` final condition | Rejected: `document-accepts returns` |
| D15 | Invert the structural acceptance check before constructing a document | `document-parse` exact result and document invariant | Rejected: `document-parse returns-then-accepts` |
| D16 | Coordinated increase of the collection limit to 16385 in code and executable specification | Separate `document-slot` fits clause | Rejected: `document-slot returns-clause-fits (only)` |
| D17 | Coordinated increase of the nesting limit to 65 in code and executable specification | Separate `document-execute` depth clause | Rejected: `document-execute returns-clause-depth (only)` |

D16 permits an additional slot when the current collection already
contains 16384 entries. The separate slot contract requires every
successful reservation to produce a count of at most 16384.

D17 permits a push when 64 continuations are already stored. The
separate stack contract requires every transition starting at a depth
of at most 64 to leave a depth of at most 64.

Both coordinated mutations preserve agreement between the changed
executable definitions and their implementations.

The token cap also constrains reachable object sizes. An object with
16384 scalar-valued members requires at least 65537 tokens, exceeding
the 65536-token cap. The object-count guard is therefore exercised
directly as well as through complete document fixtures.

The independent document-grammar soundness proof is a separate
verification stage.

Run 2026-12-19 on the pinned compiler (`--config=recheck`, `checked=off`):
all 17 rejected at the goals listed, baseline restored and rebuilt (rc 0);
the 49 earlier J/S/E/L changes were rerun and rejected again. D16 and D17
change the code and the executable specification together, so every
exact-agreement goal still held; only the separate `fits` and `depth`
clauses failed (`16384 + 1 ≤ 16384` and `64 ≤ 64 → 65 ≤ 64`).

## JSON independent document grammar

The structural soundness theorem relates the executable document
recognizer to an independently defined inductive grammar over the
lexical tape. The grammar requires one complete root value, balanced
containers, the correct separators, a maximum enclosing depth of 64,
and at most 16384 entries per collection.

G01 and G02 change the executable Rattle implementation and its
executable AnTT specification together. The independent grammar
continues to require an actual element or member after a comma.

G03–G06 change only the independently stated grammar. They test the
correspondence proof's dependence on punctuation and bounds.

The mutation catalog is `tests/mutations/json-grammar.json`.

| ID | Mutation | Expected detection | Result |
|---|---|---|---|
| G01 | Accept `[1,]` in both recognizers | `DocumentSound.choose_sound`, required array element | Rejected: `DocumentSound.antt:247:61` (expected `Effect fs ts (item t.kind n)`) |
| G02 | Accept `{"a":1,}` in both recognizers | `DocumentSound.choose_sound`, required object member | Rejected: `DocumentSound.antt:250:60` |
| G03 | Require byte 59 instead of colon in the independent object grammar | `DocumentSound.colon_sound` | Rejected: `DocumentSound.antt:212:9` |
| G04 | Reduce the independent array entry limit to 16383 | `DocumentSound.item_sound` | Rejected: `DocumentSound.antt:142:9` |
| G05 | Reduce the independent object nesting limit to 63 | `DocumentSound.value_sound` | Rejected: `DocumentSound.antt:126:56` |
| G06 | Require byte 59 instead of comma between array elements | `DocumentSound.array_end` | Rejected: `DocumentSound.antt:166:54` |

### Coordinated-mutation controls

The same G01 and G02 edits were built against the round-12 proof set
(the three grammar modules and their registrations removed) in an
isolated copy of the workspace.

| ID | Round-12 control build | Independent grammar build |
|---|---|---|
| G01 | Built and proved (rc 0) | Rejected |
| G02 | Built and proved (rc 0) | Rejected |

So before this proof, a trailing comma accepted consistently by the
code and its executable specification passed every proof; only tests
could catch it (we did not run the test suite against these two
mutations).

These checks concern structural soundness. Grammar completeness and
decoded-key lookup semantics are separate proof obligations.

Run 2026-12-19 on the pinned compiler (`--config=recheck`, `checked=off`):
G01–G06 rejected at the locations listed, baseline restored and rebuilt
(rc 0). The 66 earlier D/L/E/S/J changes were rerun and rejected again.
D16 now fails first in `DocumentSound.antt:66:59` (`count_bound`) and D17
in `DocumentStack.antt:114:51` (`nest_sound`): the grammar's
independent limits catch the coordinated limit changes too.

## JSON Boolean member lookup

`lookup_bool` validates the complete JSON document before selecting
a decoded root object key. A successful lookup requires exactly one
matching member and a literal Boolean value.

The independent interpretation of the document grammar accumulates
one entry per matching root member, including non-Boolean values.
Its traversal of the root member list excludes nested matches.

The mutation catalog is `tests/mutations/json-lookup.json`.

| ID | Mutation | Expected detection | Result |
|---|---|---|---|
| B01 | Compare the raw key spelling instead of its decoded bytes | `lookup-matches` | Rejected: `lookup-matches` returns, line 31 |
| B02 | Invert a Boolean literal | `lookup-flag` | Rejected: `lookup-flag` returns, line 41 |
| B03 | Inspect the colon instead of the value | `lookup-peek` | Rejected: `lookup-peek` returns, line 68 |
| B04 | Discard the first matching member | `lookup-note` | Rejected: `lookup-note` returns, line 80 |
| B05 | Allow a third match to restore uniqueness | `lookup-note` | Rejected: `lookup-note` returns, line 80 |
| B06 | Discard the unique candidate | `lookup-answer` | Rejected: `lookup-answer` returns, line 90 |
| B07 | Permit nested keys at depth two | `lookup-visit` | Rejected: `lookup-visit` returns-then-matches, line 110 |
| B08 | Treat root string values as prospective keys | `lookup-visit` | Rejected: `lookup-visit` returns-then-matches, line 110 |
| B09 | Stop incrementing depth at 63 | `lookup-level` | Rejected: `lookup-level` returns, line 130 |
| B10 | Decrement depth twice on a closing delimiter | `lookup-level` | Rejected: `lookup-level` returns, line 133 |
| B11 | Expect a key after a colon instead of a comma | `lookup-walk` | Rejected: `lookup-walk` search-preserved, line 171 |
| B12 | Require an array root instead of an object root | `lookup-select` | Rejected: `lookup-select` returns-then-not-mark, line 181 |
| B13 | Keep the first match on a duplicate in both implementation and executable specification | `LookupSound.note_exact` | Rejected: `LookupSound.antt:41:27` |

### Coordinated duplicate-mutation control

B13 changes both the executable Rattle implementation and the
executable AnTT specification. The semantic interpretation of the
document grammar still counts every matching member.

The mutation was built in an isolated copy with only the lookup
correspondence proof (`LookupSound.antt` and its registration)
removed, then with the proof present.

| ID | Control build | Independent lookup semantics build |
|---|---|---|
| B13 | Built and proved (rc 0) | Rejected |

So without the semantic proof, "first duplicate wins" agreed with its
own executable specification and passed every proof; we did not run
the test suite against this mutation.

The semantic theorem concerns accepted bounded documents.
Completeness of document recognition remains a separate question.

Run 2026-12-19 on the pinned compiler (`--config=recheck`, `checked=off`):
B01–B13 rejected at the locations listed, baseline restored and rebuilt
(rc 0). The 72 earlier G/D/L/E/S/J changes were rerun and rejected
again. Total: 85 JSON mutations, all rejected.

## GitHub GET demo

The FFI-free `//demo:demo` library checks endpoint selection, request
construction, interpretation of a complete HTTP response, exit codes
and the exact intended stdout bytes.

The independent `demo/specs/Safety.antt` theorem requires that a
successful plan correspond to an accepted HTTP 200 response with one
matching decoded root Boolean `merged`. Interpretation failures select
empty output.

Mutation definitions live in `tests/mutations/demo.json`.

| ID | Change | Expected rejection | Result |
|---|---|---|---|
| M01 | Select the other compiled URL for the first endpoint | `endpoint` | Rejected: `endpoint` returns-then-same, line 36 |
| M02 | Change the GitHub API version by one day | `headers` | Rejected: `headers` returns, line 60 |
| M03 | Negate the decoded Boolean | `classify` | Rejected: `classify` returns, line 102 |
| M04 | Treat a missing or invalid field as successful false | `classify` | Rejected: `classify` returns, line 102 |
| M05 | Use the parser without authenticated-close completion | `interpret` | Rejected: `demo/proofs/Lib.antt:33:42` (the parse fact no longer matches) and `interpret` |
| M06 | Report a framing failure as an HTTP status failure | `interpret` | Rejected: `interpret` returns-else-parse_closed, line 120 |
| M07 | Reverse the status acceptance branch | `interpret` | Rejected: `demo/proofs/Lib.antt:41:41` (status-200 fact) and `interpret` |
| M08 | Look up `draft` instead of `merged` | `field` | Rejected: `field` returns, line 110 |
| M09 | Return exit zero for an invalid field | `code` | Rejected: `code` returns-clause-exact, line 138 |
| M10 | Return exit one for a successful Boolean | `code` | Rejected: `code` returns-clause-exact, line 138 |
| M11 | Remove the final LF from the false output | `line` | Rejected: `line` returns, line 154 |
| M12 | Coordinated implementation and executable-spec change accepting 201 | Independent `status_exact` | Rejected: `demo/specs/Safety.antt:43:48` |

### Coordinated status-mutation control

M12 changes both the Rattle code (`status == 201`) and the executable
specification (`ok n = eqb n 201`), so the two still agree. It was
built in an isolated copy with only `demo/specs/Safety.antt` and its
registration removed: it **built and proved** (rc 0). With the
independent safety theorem present it is rejected at
`Safety.antt:43:48`, where the theorem needs the accepted status to be
exactly 200. That is the location Codex predicted before the run.

Run 2026-12-19 on the pinned compiler (`--config=recheck`, `checked=off`):
M01–M12 rejected at the locations listed, baseline restored and rebuilt
(rc 0). No earlier crate changed in this round, so earlier catalogs
were not rerun.

The network test checks actual stdout and process exit status for both
public GitHub endpoints. TLS authentication, authenticated closure and
the linked executable remain subject to the documented trust boundary.
Runtime observations are recorded separately from proof mutations.

## JSON decoded string equality

`json::lookup_string_eq` parses the complete document, selects a unique
decoded root key and compares its decoded string value with the supplied
expected string.

Every matching key occupies a slot, including a key with a non-string
value. Nested members do not contribute. Equality compares complete UTF-8
byte sequences without normalization or case folding.

`StringEqSound.antt` relates the tape walk to an independent fold over
the document grammar. A successful result supplies a unique matching
string spelling, a decoding witness and either equality or inequality
with the expected byte sequence.

Mutation definitions live in `tests/mutations/json-string-eq.json`.

| ID | Change | Expected rejection | Result |
|---|---|---|---|
| V01 | Discard every string spelling | `string_eq-spelling` returns, string_eq.rt:31 | Rejected |
| V02 | Inspect the colon as the value | `string_eq-peek` returns, string_eq.rt:49 | Rejected |
| V03 | Lose the first matching member | `string_eq-note` returns, string_eq.rt:58 | Rejected |
| V04 | Keep the first of two matching members | `string_eq-note` returns, string_eq.rt:59 | Rejected |
| V05 | Recover uniqueness after multiple matches | `string_eq-note` returns, string_eq.rt:60 | Rejected |
| V06 | Discard the unique candidate | `string_eq-answer` returns, string_eq.rt:69 | Rejected |
| V07 | Count matches inside a nested container | `string_eq-visit` returns, string_eq.rt:87–89 | Rejected |
| V08 | Compare the raw key spelling | `string_eq-visit` returns, string_eq.rt:88–89 | Rejected |
| V09 | Treat the position after a colon as a possible key | `string_eq-walk` search-preserved, string_eq.rt:107–116 | Rejected |
| V10 | Select array roots instead of object roots | `string_eq-select` returns, string_eq.rt:125–128 | Rejected |
| V11 | Compare the raw value spelling | `string_eq-compare` returns, string_eq.rt:136 | Rejected |
| V12 | Use the member name as the expected value | `string_eq-lookup_string_eq` returns, string_eq.rt:155 | Rejected |
| V13 | Coordinated implementation and executable-spec reversal of equality | Independent `compared_exact`, StringEqSound.antt:36:35 | Rejected |

V13 was rejected exactly at `StringEqSound.antt:36:35`: "the two types
differ only where one has `list_eq eqb decoded expected` (expected) and
the other has `not (list_eq eqb decoded expected)` (found)". The control
removed only `StringEqSound.antt` and its registration in an isolated
copy; with V13 applied that library **built and proved** (rc 0), so the
independent theorem is what catches it. V01–V12 were each rejected at
the named function's goals; the baseline was restored and rebuilt (rc 0).
All 85 earlier JSON mutations (J, S, E, L, D, G, B) were rerun after this
change and rejected again: 98 JSON mutations in total.

The reverse direction of the semantic theorem is relative to the
accepted document and string decoder. Decoder soundness supplies the
independent `StringGrammar.Content` witness.

## POST echo demo

The FFI-free `//demo:demo` library constructs a fixed POST request and
interprets a complete HTTP response. Successful output requires a final
HTTP 200 response and exactly one decoded root string member named
`data`, equal to `rattle-ok`.

`demo/specs/PostSafety.antt` relates the output plan to the independent
HTTP response safety theorem and JSON string lookup meaning. An unequal
string selects exit 71 with empty output. An unsuccessful lookup selects
exit 69 with empty output.

Mutation definitions live in `tests/mutations/demo-post.json`.

| ID | Change | Expected rejection | Result |
|---|---|---|---|
| Q01 | Change the fixed destination path | `post-endpoint` returns, post.rt:16 | Rejected |
| Q02 | Change the generated caller Content-Type | `post-headers` returns, post.rt:23 | Rejected |
| Q03 | Change a payload byte | `post-echo_post` returns, post.rt:31 | Rejected |
| Q04 | Construct a GET instead of a POST | `post-echo_post` returns, post.rt:31 | Rejected |
| Q05 | Accept status 201 instead of 200 | `post-ok` returns, post.rt:56 | Rejected |
| Q06 | Reverse the decoded equality result | `post-classify` returns, post.rt:66–72 | Rejected |
| Q07 | Classify an absent or invalid field as a mismatch | `post-classify` returns, post.rt:64–72 | Rejected |
| Q08 | Look up `json` instead of `data` | `post-field` returns, post.rt:79 | Rejected |
| Q09 | Compare against the wrong expected value | `post-field` returns, post.rt:79 | Rejected |
| Q10 | Report malformed framing as a status error | `post-interpret` returns-else-parse_closed, post.rt:88 | Rejected |
| Q11 | Report a non-200 response as malformed framing | `post-interpret` returns-then-not-ok, post.rt:91 | Rejected |
| Q12 | Return success for an invalid field | `post-code` returns-clause-exact, post.rt:104–107 | Rejected |
| Q13 | Collapse a different decoded string into field failure | `post-code` returns-clause-exact, post.rt:105–107 | Rejected |
| Q14 | Remove the final LF from successful output | `post-line` returns, post.rt:115–117 | Rejected |
| Q15 | Coordinated implementation and executable-spec acceptance of any unique string | Independent `field_safe`, PostSafety.antt:51:15 | Rejected |

Q15 was rejected exactly at `PostSafety.antt:51:15`: "expected type
`code (classify (Some false)) ≡ 71`, but this has type
`code (classify (Some false)) ≡ code (classify (Some false))`". The
control removed only `PostSafety.antt` and its registration in an
isolated copy; with Q15 applied that library **built and proved**
(rc 0), so the independent theorem is what catches it. Q01–Q14 were each
rejected at the named function's goals. M01–M12 were rerun after this
change and rejected again (M05/M07 now at `demo/proofs/Lib.antt:34`/`42`,
M12 at `Safety.antt:43:48`). The baseline was restored and rebuilt (rc 0).

The manual network test checks actual process exit and exact stdout
bytes. TLS authentication, authenticated closure, descriptor IO and the
linked executable remain within the documented runtime trust boundary.
