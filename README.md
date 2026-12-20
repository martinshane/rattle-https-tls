# Rattle HTTPS & TLS

An HTTPS client library for [Rattle](https://github.com/anthropics/rattle), with HTTP/1.1 and JSON processing written in Rattle and TLS handled by [BearSSL](https://bearssl.org/).
It supports bounded GET and POST requests, including responses with chunked bodies.
Two working demos read the merge status of public GitHub pull requests and check a POST response from an echo service.

**Verification status.** The FFI-free URL, request, response, JSON and demo policy libraries have passed their Rattle proofs, including separately stated safety and grammar theorems. The linked HTTPS programs have conditional verdicts with one named foreign axiom, `tls::ffi::https_exchange`. TLS, certificate validation, socket I/O and actual network behavior have been tested at runtime.

**Trust boundary.** The HTTPS programs rely on the C wrapper, BearSSL 0.6, three selected trust anchors, libc, the operating system, the backend and linker, and the Rattle toolchain itself. Rattle is an unaudited research preview. See [TRUST.md](TRUST.md) before relying on these results.

## What you can build

The library provides building blocks for applications that fit its restricted protocol profile.

- Fetch a public JSON API response and read a Boolean member of its root object.
- Check that a service returned an expected string, including strings written with JSON escapes.
- Send a small webhook, alert or caller-serialized JSON request to a compatible endpoint.
- Experiment with non-streaming model API requests where the endpoint, certificate chain, authentication requirements and response size permit.
- Download a bounded file, or use the HTTP and JSON parsers independently of the network.
- Study how a verified language can call a foreign library through an explicit, reviewable contract.

The client uses TLS 1.2 and HTTP/1.1, with one synchronous request per connection. It has three trust anchors, a 1 MiB response-body limit and a restricted JSON profile. It provides no JSON encoder, streaming interface, automatic redirects, content decompression or certificate revocation checking.

## What is proven

Rattle checks contracts expressed in AnTT against its intermediate representation, **MIR**. The executable specifications describe both successful results and rejection behavior. Separately written theorems establish additional properties that can expose errors shared by the implementation and its executable specification.

| Layer | Level | Evidence |
|---|---|---|
| HTTPS URL parsing | Proven with safety and grammar equivalence theorems | [url/](url/), [Grammar.antt](url/specs/Grammar.antt) |
| GET and POST request bytes | Proven with an independent head-framing theorem | [request/](request/), [Safety.antt](request/specs/Safety.antt) |
| HTTP/1.1 response parsing | Proven with independent body-framing and chunk-decoding theorems | [response/](response/), [ChunkGrammar.antt](response/specs/ChunkGrammar.antt) |
| JSON atoms, strings and Unicode escapes | Proven with independent spelling and decoding relations | [json/specs/](json/specs/) |
| JSON token offsets and whole documents | Proven with independent grammar soundness theorems | [TapeGrammar.antt](json/specs/TapeGrammar.antt), [DocumentSound.antt](json/specs/DocumentSound.antt) |
| Boolean lookup and string equality | Proven with independent meanings over accepted document derivations | [LookupSound.antt](json/specs/LookupSound.antt), [StringEqSound.antt](json/specs/StringEqSound.antt) |
| Demo request and output plans | Proven with independent success and silence properties | [demo/](demo/), [Safety.antt](demo/specs/Safety.antt), [PostSafety.antt](demo/specs/PostSafety.antt) |
| Rattle TLS adapter, probe and demo executables | Conditional MIR proofs and verdicts | [tls/](tls/), [GET](demo/get/), [POST](demo/post/) |
| C wrapper, BearSSL, certificate checks and network behavior | Runtime-tested only | [Transport validation](TRUST.md#transport-validation) |
| Separate C linking smoke test | Conditional verdict with its own smoke axiom | [ffi_smoke/](ffi_smoke/) |

The URL decomposition theorem establishes both soundness and completeness for its stated profile. The JSON grammar theorems establish soundness. Completeness against the independent JSON grammar remains unproved.

A library build alone does not establish an executable-level guarantee. Rattle's backend theorem applies to verified programs without foreign code under its stated assumptions. With foreign code, verification stops at MIR. A false foreign axiom can invalidate every guarantee, including memory safety.

See upstream's [threat model](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL.md), [known limitations](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL_DETAILS.md) and [foreign ABI documentation](https://github.com/anthropics/rattle/blob/3237c149/rattle/compiler/backend/abi/ffi/README.md).

## The demos

Both demos use the same sequence of operations.

1. Select the destination and parse its HTTPS URL.
2. Construct the exact HTTP/1.1 request bytes.
3. Call `tls::fetch` with a 1,179,648-byte receive buffer.
4. On transport success, call `response::parse_closed`.
5. Require a final HTTP status of 200.
6. Parse the complete JSON document and check the requested root member.
7. Select a fixed output line or an error code.

The programs never print the complete response, a pull request title, an arbitrary JSON value or an HTTP error body.

### GitHub GET

After [building the foreign programs](#build-and-check-the-foreign-programs), run:

```bash
bazel-bin/demo/get/get \
  https://api.github.com/repos/mikamika06/awesome-rattle/pulls/8

bazel-bin/demo/get/get \
  https://api.github.com/repos/anthropics/rattle/pulls/14
```

These are the only two URL arguments the GET program accepts. It sends the following caller headers in addition to the request builder's generated fields.

```http
User-Agent: rattle-https-tls-demo
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
```

On 2026-12-19 at 23:10 UTC, the first request returned a merged pull request and the second returned a pull request closed without merging. The programs exited 0 and produced exactly these lines, respectively.

```text
merged=true
merged=false
```

The GET binary's SHA-256 at that run was `3f46c433…6b7e`; after the POST code was added to the shared demo library, the rebuilt GET binary is `4301744b3c54ee4e992c10dbf36a13de440b05572418258adcddff26316030c2`, and that binary passed the live test again. Four invalid-argument runs exited 64 with empty stdout. The live test passed both cases again during the POST session.

### POST echo

```bash
bazel-bin/demo/post/post
```

The POST program takes no arguments. It sends one fixed 147-byte request to `https://postman-echo.com/post`, with `Content-Type: text/plain`, `Content-Length: 9` and the body `rattle-ok`.

It checks that the response has exactly one root member named `data` whose decoded JSON string equals `rattle-ok`.

The live run on 2026-12-20 at 00:17:20 UTC (2026-12-19 at 16:17 PT) exited 0 and produced exactly 15 bytes, including the final LF.

```text
echo=rattle-ok
```

The POST binary's SHA-256 was `0da855be1f33376ce86f0962b27f60363f0a171d533c27d574d4634891a32484`. Four invalid-argument runs exited 64 with empty stdout.

The demo requests contain no credentials. Public API data, rate limits, server configuration and certificate chains can change.

### Exit codes

| Exit | Meaning |
|---|---|
| 0 | Successful lookup and output write |
| 1–13 | Transport failure, as detailed in [TRUST.md](TRUST.md#transport-status-policy) |
| 14 | Defensive rejection of an invalid foreign result |
| 64 | Wrong arguments or an unrecognized GET destination |
| 65 | URL parsing failed |
| 66 | Request construction failed |
| 67 | HTTP response framing rejected |
| 68 | Final HTTP status other than 200 |
| 69 | Invalid JSON or no unique root member of the required type |
| 70 | Stdout write failed |
| 71 | POST found a unique string whose decoded bytes differed from `rattle-ok` |

Failures before the output operation select empty stdout. A write failure can leave a partial line.

The FFI-free `demo::plan` and `demo::post::plan` functions specify the intended exit code and complete output bytes for a supplied response. The linked programs perform the actual network and descriptor operations.

## Reproduce the checks

### Toolchain

The verification baseline uses:

| Component | Version or pin |
|---|---|
| Rattle | [`3237c1496bb7566637d2bacf51c67d8c984d4e56`](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) |
| Compiler SHA-256 | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Bazel | `9.3.1` |
| Rust toolchain | `nightly/2026-08-15` |
| Proof configuration | `--config=recheck`, which sets `--define=checked=off` |

The recheck configuration checks the logic and standard library from source. The alternative `--config=prechecked` uses the trusted published proof pack.

Rattle targets x86-64 Linux with AVX2. Upstream's machine assumptions include x86-64-v3 and Linux 6.18 behavior. See the [upstream build instructions](https://github.com/anthropics/rattle/blob/3237c149/rattle/README.md).

### FFI-free proofs and tests

The [GitHub Actions workflow](.github/workflows/check.yml) uses a public, digest-pinned toolchain image on `ubuntu-24.04`. It runs [scripts/check.sh](scripts/check.sh) with one Bazel job and a 60-minute job timeout.

To reproduce the workflow from a checkout on an x86-64 Linux host with Docker and GNU `time` installed at `/usr/bin/time`:

```bash
IMAGE=ghcr.io/martinshane/rattle-toolchain@sha256:31c9d8ccd5b2340cdeeaab08a767a8aa426a063632bd0c123c2c7d358234e137

docker run --rm --platform linux/amd64 \
  --mount "type=bind,src=$PWD,dst=/source,readonly" \
  --mount type=bind,src=/usr/bin/time,dst=/usr/bin/time,readonly \
  --workdir /opt/site "$IMAGE" bash -euo pipefail -c '
    test "$(cat /opt/rattle-revision)" = 3237c1496bb7566637d2bacf51c67d8c984d4e56
    test "$RATTLE_HOME" = /opt/rattle/rattle
    test -x ../rattle/rattle/build/rattle
    echo "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0  ../rattle/rattle/build/rattle" | sha256sum -c -
    test "$(bazel --version)" = "bazel 9.3.1"

    cp /source/MODULE.bazel* /source/.bazelrc /source/.bazelversion ./
    cp -R /source/url /source/request /source/response /source/json /source/demo /source/tests ./
    mkdir -p scripts
    cp /source/scripts/check.sh scripts/

    bash scripts/check.sh
  '
```

For an existing Linux development environment, [MODULE.bazel](MODULE.bazel) expects a built upstream checkout at `../rattle/rattle`, relative to this repository. The compiler should be at `../rattle/rattle/build/rattle`.

```bash
bash scripts/check.sh
```

Set `JOBS` to override the one-job default. A warm run with `JOBS=3` passed on the development pod.

The script runs five Python fixture checks, builds the following six targets and runs the five Rattle test targets.

| Build target | Test target | Test functions passed |
|---|---|---:|
| `//url:url` | `//url:url_test` | 12 |
| `//url/grammar:url_grammar` | Separate grammar proof | — |
| `//request:request` | `//request:request_test` | 9 |
| `//response:response` | `//response:response_test` | 11 |
| `//json:json` | `//json:json_test` | 27 |
| `//demo:demo` | `//demo:demo_test` | 13 |
| **Total** | | **72** |

The Python scripts check expected answers independently of executing Rattle. The Bazel builds check the proofs, and the Rattle test targets exercise the implementations.

The script records GNU `time -v` statistics for the build and test invocations. Where available it also prints the cgroup's `memory.peak`, which can include earlier work in that cgroup.

**Recorded verification runs**

- Earlier one-job Actions runs completed in 14 minutes 33 seconds for URL alone and about 12 minutes for URL plus request.
- Final one-job Actions run [50559491373](https://github.com/martinshane/rattle-https-tls/actions/runs/50559491373) on commit `75296bd`: success, job 15 minutes 24 seconds including the image pull. The proof build took 13 minutes 1 second (GNU time maximum RSS 9.0 GB) and the five test targets 1 minute 24 seconds (maximum RSS 2.3 GB); the runner cgroup's `memory.peak` was 14.0 GB of the runner's 16 GB.
- Clean checkout on the 64 GB development pod, 2026-12-20 00:29–00:32 UTC: a fresh `git clone` of `75296bd` with a cold Bazel output base. `JOBS=4 bash scripts/check.sh` passed (all five fixture checkers, proof build 1 minute 44 seconds, maximum RSS 9.0 GB, 5/5 test targets), then all foreign programs built, `ffi_smoke_test` and `tls_test` passed, each demo and probe verdict compared equal to its binary, and `check-axioms.sh`, `check-axiom-rejection.sh` and `check-tls-axioms.sh` passed (3 + 5 inventories, all four rejection checks). The GET, POST and probe binaries were bit-identical to the ones built in the development workspace. This is the same machine and toolchain, not an independent rebuild.

CI excludes live endpoint tests and foreign binaries. Pulling the image and resolving build dependencies can require network access.

### Build and check the foreign programs

Run these commands from the full repository in the Linux development layout described above. The manual checks also use `curl`, OpenSSL, a C compiler, GNU Make, `tar` and GNU coreutils.

```bash
set -euo pipefail

dist=$(mktemp -d)
JOBS=12 bash scripts/check-anchors.sh "$dist"

bazel build --config=recheck --jobs=12 \
  //ffi_smoke:ffi_smoke //ffi_smoke/check:smoke \
  //tls:tls //tls/check:probe //demo/get:get //demo/post:post

bazel test --config=recheck --jobs=12 --test_output=errors \
  //ffi_smoke:ffi_smoke_test //tls:tls_test

bazel-bin/ffi_smoke/check/smoke

cmp bazel-bin/demo/get/get.verdict bazel-bin/demo/get/get
cmp bazel-bin/demo/post/post.verdict bazel-bin/demo/post/post

bash scripts/check-axioms.sh
bash scripts/check-axiom-rejection.sh
bash scripts/check-tls-axioms.sh
```

The anchor script downloads and verifies the pinned source and certificate inputs, generates the BearSSL trust anchors and checks the generated key types and count.

The smoke checks compare three verdict inventories. The TLS checks compare five, covering the probe, both TLS test harnesses and both demos. The rejection scripts also build temporary consumer copies with missing and incorrect axiom declarations and require the expected build failures.

The tests cover 10 smoke test functions and 8 TLS test functions.

### Manual transport and live checks

Using the download directory from the preceding commands:

```bash
python3 -B tests/tls-loopback.py "$dist/bearssl-0.6.tar.gz"

bash tests/tls-network.sh
bash tests/demo-network.sh
bash tests/post-network.sh
```

The loopback test creates an isolated C build with a temporary private CA. The three shell scripts require outbound DNS and HTTPS access. Each live invocation has a separate process timeout.

The recorded public-host test passed all five certificate cases. The demo scripts reported:

```text
PASS: demo-network 2 cases
PASS: post-network 1 case
```

[TRUST.md](TRUST.md#transport-validation) records the certificate test outputs, binary digests and anchor history.

## Library contracts and limits

### `url` — restricted HTTPS URLs

`url::parse(&str)` and `url::parse_bytes(&[u8])` return `Option<Url>`. The URL borrows its components from the input.

- The entire URL is limited to 2,048 bytes. The `https://` scheme is case-insensitive.
- ASCII DNS hostnames contain 1–253 bytes with labels of 1–63 bytes. Labels cannot start or end with a hyphen. The final label must start with a letter.
- Raw non-ASCII hostnames, IP literals, trailing dots, userinfo, fragments, control bytes and spaces are rejected. ASCII `xn--` labels receive ordinary label validation without IDNA processing.
- The default port is 443. Explicit ports must be decimal 1–65,535 without leading zeros. An explicit `:443` remains in the authority.
- An absent path becomes `/`. Paths and queries preserve valid raw `%XX` escapes. An absent query and an empty query remain distinct.

The [executable specification](url/specs/Lib.antt) determines the exact result. [`parse_safe`](url/specs/Safety.antt) establishes host and port bounds, an authority of at most 259 bytes, and a request target starting with `/` of at most 2,048 bytes. The authority and target contain only visible ASCII, bytes 33–126. The host and target exclude NUL, CR, LF and space.

The separate [`parse_exact`](url/specs/Grammar.antt) theorem proves equivalence with a concatenation-based decomposition grammar using the profile's component checks. Bazel checks that theorem in `//url/grammar:url_grammar`.

The 126 distinct fixture inputs comprise 118 literals and eight generated boundaries. The catalog expects 37 acceptances and 89 rejections. The original 125-input suite gained `https://x?+` after mutation U06 exposed a missing one-byte query regression case.

### `request` — exact GET and POST bytes

`request::get(&Url, &[Header])` and `request::post(&Url, &[Header], &[u8])` return `Option<Vec<u8>>`. A `Header` is a pair of borrowed name and value byte slices.

The builder emits the method, origin-form target and `HTTP/1.1`, followed by `Host` using the original authority, `Connection: close` and `Accept-Encoding: identity`.

POST adds exactly one decimal `Content-Length`, including for an empty body. GET has neither a body nor a `Content-Length`.

Caller headers retain their spelling and order. Names must be nonempty HTTP tokens. Values may contain visible ASCII, space and horizontal tab. The builder rejects case-insensitive overrides of `Host`, `Content-Length`, `Transfer-Encoding`, `Connection`, `Expect`, `Upgrade` and `Accept-Encoding`.

The limits are 32 caller headers, an 8,192-byte head including its terminating blank line, and a 1 MiB body. The builder checks syntax and size before allocating the output.

Both functions agree exactly with the [executable specification](request/specs/Lib.antt). The independent [`build_safe`](request/specs/Safety.antt) theorem decomposes every accepted head into nonempty lines without embedded CR or LF, each followed by CRLF, then a blank line. It establishes the head bound and preservation of the body bytes.

The fixture checker covers 33 literal expectations and 12 boundary calculations, including injection attempts, mixed-case overrides and limit boundaries.

### `response` — HTTP/1.1 framing and chunked decoding

`response::parse_head` returns the final head and its ending offset, including any preceding informational heads in that offset.

`response::parse` accepts a complete independently framed response. `response::parse_closed` additionally accepts a body delimited by connection closure. Its caller must establish that all application bytes were received through authenticated TLS closure. A receive buffer by itself cannot establish this fact.

The result contains the status, borrowed reason phrase and original header lines, plus a body accessible through `body.as_ref()`. Direct bodies borrow their bytes. Decoded chunked bodies own their bytes.

| Limit | Value |
|---|---:|
| Complete HTTP wire input | 1,179,648 bytes |
| Informational responses preceding the final response | 8 |
| Combined head bytes, including informational heads | 16,384 |
| Header fields per head | 100 |
| Returned body | 1,048,576 bytes |
| Positive-size chunks | 4,096 |
| Hexadecimal digits in a chunk size | 1–8 |

The accepted profile has the following rules.

- Status lines use exactly `HTTP/1.1`, a three-digit status from 100 to 599, and a reason phrase that may be empty. Status 101 is rejected.
- Names are HTTP tokens. Values and reason phrases use visible ASCII, space and horizontal tab. Folded lines and bare LF are rejected.
- `Content-Length` is unsigned decimal, with leading zeros permitted and a maximum value of 1 MiB. Duplicate lengths, comma lists and signed lengths are rejected.
- `Transfer-Encoding` must contain exactly `chunked`, compared case-insensitively after trimming surrounding whitespace. Duplicate transfer codings and any combination with `Content-Length` are rejected.
- Informational and 204 responses cannot carry either framing declaration. A 304 may carry framing metadata but has no body. A 205 must produce an empty body.
- An ordinary fixed-length body must occupy exactly the declared number of bytes. Both truncation and surplus bytes cause rejection.
- A chunked body requires hexadecimal sizes, exact CRLF delimiters, a zero-size last chunk and an empty trailer section. There can be no remaining bytes.

Rejecting chunk extensions and nonempty trailers is a deliberate interoperability restriction relative to [RFC 9112 §7.1](https://www.rfc-editor.org/rfc/rfc9112.html#section-7.1).

The [executable specification](response/specs/Lib.antt) covers head parsing and both completion policies. The independent [`parse_safe`](response/specs/Safety.antt) theorem splits the input into the consumed heads and a wire suffix. A direct body equals that suffix and satisfies the applicable length rules. For an ordinary chunked response, [`parse_chunked`](response/specs/Safety.antt) establishes that the returned bytes are exactly the ordered concatenation of the payloads under a [separately written chunk grammar](response/specs/ChunkGrammar.antt), including its own hexadecimal arithmetic.

The independent theorem bounds the head and returned body and establishes the empty-body requirements. Header syntax is specified by the executable parser. There is no separate proof of the complete RFC header grammar.

The fixture checker covers 100 distinct literal cases and 21 boundary checks. The original head and framing stage covered 75 literals and 12 boundaries.

The scanner and field-processing patterns were adapted from [rattle-web](https://github.com/martinshane/rattle-web).

### `json` — bounded JSON documents

`json::parse(&[u8]) -> Option<Document>` recognizes a complete JSON document in a bounded [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) profile. A `Document` retains the original input and its validated token list in source order. The `input()` and `tokens()` getters expose those views.

| Limit | Value |
|---|---:|
| Input | 1,048,576 bytes |
| Number spelling | 1,024 bytes |
| String spelling between quotation marks | 262,144 bytes |
| Tokens | 65,536 |
| Enclosing array/object depth | 64 |
| Entries per collection | 16,384 |

The limits apply together. An object with 16,384 scalar-valued members would require at least 65,537 tokens, so the token limit rejects it. A 16,384-element array of scalars can fit.

#### Atoms, strings and Unicode

`json::parse_atom` accepts one `null`, Boolean or number with optional surrounding JSON whitespace. It preserves number spellings exactly, without conversion to floating-point or integer values. A leading `+`, leading zeros such as `01`, incomplete fractions or exponents, `NaN` and `Infinity` are rejected.

`json::parse_string` returns a decoded `String`. It checks UTF-8, rejects raw control bytes below 0x20 and supports all eight short escapes, `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r` and `\t`.

A `\uXXXX` escape accepts four hexadecimal digits in either case. A high-surrogate escape must be immediately followed by a low-surrogate escape. Lone, reversed and malformed pairs are rejected. For example, `\uD834\uDD1E` decodes to U+1D11E. Decoded bytes are never scanned again, so `"\u005cu0041"` produces the six characters `\u0041`.

The parser accepts the four JSON whitespace bytes, space, tab, LF and CR. A leading byte-order mark is rejected.

The exact specifications are in [Lib.antt](json/specs/Lib.antt), [Strings.antt](json/specs/Strings.antt) and [Unicode.antt](json/specs/Unicode.antt). The implementation uses the standard library's UTF-8 checks, `char::from_u32` and `encode_utf8`.

The independent [`parse_atom_sound`](json/specs/AtomGrammar.antt) theorem relates accepted spellings to a grammar for numbers and literals. [`parse_string_sound`](json/specs/StringGrammar.antt) relates raw spellings to decoded UTF-8 through `Decodes`, with a separate short-escape table. [UnicodeGrammar.antt](json/specs/UnicodeGrammar.antt) adds scalar and surrogate-pair cases using upstream's `Utf16.joined` formula. The decoded string is no longer in bytes than its raw spelling.

#### Tokens and whole-document structure

`json::lex` records punctuation, validated string spellings and non-string primitives with zero-based, half-open byte offsets. It accounts for all input bytes through tokens and whitespace.

Lexical success alone permits sequences such as `1:2` and `[1,]`. The document recognizer adds the structural checks. It uses an explicit stack with one saved state per open container and distinguishes the first position in a collection from the position following a comma.

The document parser accepts exactly one complete value under its executable specification. It rejects missing separators, non-string keys, trailing commas, an empty document and extra values. Duplicate object members remain present in the token list.

- [Tape.antt](json/specs/Tape.antt) specifies tokenization. [`lex_sound`](json/specs/TapeGrammar.antt) establishes source coverage and positive-width token ranges with independently stated offset equations.
- [Document.antt](json/specs/Document.antt) specifies the structural recognizer. Separate contracts bound collection-slot reservation and stack depth.
- [DocumentGrammar.antt](json/specs/DocumentGrammar.antt) defines an inductive grammar without using the recognizer's stack or transitions.
- [`parse_sound` and `result_sound`](json/specs/DocumentSound.antt) establish that an accepted document keeps the original input, has a token list satisfying the lexical grammar and consumes that whole list as one grammatical value. [DocumentStack.antt](json/specs/DocumentStack.antt) supplies the stack correspondence.

These theorems establish that acceptance implies a grammar derivation. The converse remains open.

#### Root-member lookup

```rust
json::lookup_bool(input: &[u8], key: &str) -> Option<bool>
json::lookup_string_eq(input: &[u8], key: &str, expected: &str) -> Option<bool>
```

Both functions parse the complete document first. They require an object root and exactly one matching decoded root key. All matching keys count, regardless of their value type. Nested matches are ignored.

`lookup_bool` requires a literal Boolean and returns its value. `lookup_string_eq` requires a string and returns whether its decoded bytes equal the expected string.

Both return `None` for invalid documents, non-object roots, missing or duplicate matches, and values of the wrong type. Comparisons use complete UTF-8 byte sequences without case folding or Unicode normalization.

For example:

| Input | Operation | Result |
|---|---|---|
| `{"mer\u0067ed":true}` | `lookup_bool` for `merged` | `Some(true)` |
| `{"merged":true,"mer\u0067ed":null}` | `lookup_bool` for `merged` | `None` |
| `{"nested":{"merged":true}}` | `lookup_bool` for `merged` | `None` |
| `{"data":"rattle\u002dok"}` | Compare `data` with `rattle-ok` | `Some(true)` |
| `{"data":"rattle-ok "}` | Compare `data` with `rattle-ok` | `Some(false)` |
| `{"data":"e\u0301"}` | Compare `data` with `é` | `Some(false)` |

[Lookup.antt](json/specs/Lookup.antt) and [StringEq.antt](json/specs/StringEq.antt) specify the exact executable results.

The separate lookup proofs interpret a document grammar derivation by collecting one entry per matching root member. [LookupMeaning.antt](json/specs/LookupMeaning.antt) and [LookupSkip.antt](json/specs/LookupSkip.antt) establish the Boolean lookup machinery. The `result_iff` theorems in [LookupSound.antt](json/specs/LookupSound.antt) and [StringEqSound.antt](json/specs/StringEqSound.antt) establish both directions between a successful lookup and its unique-member meaning.

Those equivalences include successful document recognition. The string-equality witness also retains the executable decoder result alongside the independent decoding relation. They do not establish grammar or decoder completeness.

#### JSON fixtures

[json_cases.py](tests/fixtures/json_cases.py) checks the embedded catalogs with a separate Python model and explicit policies for numeric spellings, Unicode, duplicate members and bounds.

| Catalog | Recorded checks |
|---|---|
| Atoms | 69 distinct cases |
| Strings | 100 cases, 39 decoded and 61 rejected |
| Tokenization | 80 cases, 44 tokenized and 36 rejected, plus 12 boundaries |
| Documents | 100 cases, 40 accepted and 60 rejected, plus 15 boundaries |
| Boolean lookup | 28 literals, 9 hits and 19 misses, plus 1 large object |
| String equality | 28 literals, 6 equal, 6 unequal and 16 returning `None` |
| Additional oracle checks | 21 boundaries and policy checks |

The Rattle tests include 7 Boolean key-argument checks, 5 string-equality argument checks, a 16,384-element array inside an object, the 65,535/65,536/65,537-token boundaries and nesting at depths 64 and 65.

The fixture set includes 62 files from [JSONTestSuite at `1ef36fa01286573e846ac449e8683f8833c5b26a`](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a). Each is stored as hex with a SHA-256 and was compared against the upstream archive. The [upstream MIT license](tests/fixtures/JSONTestSuite.LICENSE) is included.

The selected files comprise 28 `y_`, 27 `n_` and 7 `i_` cases. The complete-document expectations are 31 accepted and 31 rejected. The implementation-dependent cases accept the selected large numeric spellings and reject the selected BOM and invalid-surrogate cases.

To compare the fixture bytes with a checkout of that upstream revision:

```bash
python3 -B tests/fixtures/json_cases.py /path/to/JSONTestSuite
```

<details>
<summary>Earlier JSON verification runs</summary>

The atom stage passed 5 Rattle test functions with 28 pinned upstream fixtures. The initial string stage passed 11 functions, with 75 string cases comprising 25 decodes, 46 rejections and 4 deliberately deferred Unicode cases. Adding Unicode kept 11 functions and extended the catalog by 25 cases to its current 100, with none deferred.

The first 44 pinned upstream fixtures comprised 9 complete and 15 projected atom cases, 5 complete and 14 projected string cases, and one BOM object. The tokenizer model accepted 24 of those complete inputs and rejected 20. The document stage added 18 structural fixtures.

The tokenizer, document, independent grammar, Boolean lookup and string-equality stages passed 16, 22, 22, 25 and 27 Rattle test functions respectively.

</details>

### `demo` — FFI-free request and output policies

The [GET specification](demo/specs/Lib.antt) and [POST specification](demo/specs/Post.antt) cover endpoint selection, request construction and interpretation of supplied response bytes.

The [GET safety theorem](demo/specs/Safety.antt) requires a successful plan to contain an accepted response with status 200 and a unique decoded root Boolean `merged` matching the output line. Interpretation errors select exit 67, 68 or 69 and empty output.

The [POST safety theorem](demo/specs/PostSafety.antt) requires a successful plan to contain an accepted HTTP 200 response with one matching decoded string `data` equal to `rattle-ok`. Exit 71 requires a decoded inequality witness. All interpretation failures select empty output.

Both theorems incorporate the response parser's framing theorem and the JSON lookup meaning.

| Offline demo tests | GET | POST |
|---|---:|---:|
| Rattle test functions | 7 | 6 |
| Exact request fixtures | 2 | 1 |
| Response fixtures | 23 | 24 |
| Successful plans | 6 | 5 |
| Framing failures | 6 | 5 |
| Status failures | 4 | 4 |
| Field failures | 7 | 7 |
| Different-string failures | — | 3 |

The GET tests also reject six destinations. The POST fixtures include the exact 286-byte JSON body captured from the echo service. [demo.py](tests/fixtures/demo.py) checks the request bytes and response expectations separately.

The linked `run` functions are marked `#[never_panics]` and have conditional exit-code bounds of 69 for GET and 71 for POST. Their `main` functions also handle the stdout write. The actual write and network operations remain within the executable's trust boundary.

### `tls` — conditional adapter and trusted transport

`tls::fetch(&Url, request, buffer)` invokes one synchronous C function. [https_exchange.c](tls/c/https_exchange.c) owns DNS resolution, TCP sockets, the TLS handshake, request transmission, response reception and cleanup for the duration of the call.

The [foreign declaration](tls/src/ffi.rt) borrows a host slice, a request slice and a mutable initialized output slice, plus a nonzero port. The corresponding C ABI has seven parameters.

The explicit postconditions preserve the output slice length and constrain the signed result to the inclusive interval from -13 to the original capacity. The declaration makes no termination promise and leaves the output bytes unspecified.

Under that contract, the Rattle adapter returns exactly the reported prefix of the final buffer on success. An error exposes no prefix through its return value. The adapter reserves -14 for an invalid foreign result.

The contract itself says nothing about the peer's identity, certificate validity, the origin of the bytes or receipt of a TLS closure alert. These are responsibilities of the trusted implementation.

The transport configuration includes:

- SHA-256-pinned [BearSSL 0.6](https://bearssl.org/), TLS 1.2 only and six ECDHE AEAD cipher suites.
- BearSSL's minimal X.509 verifier, chain and hostname checks, the same hostname for SNI, SHA-1 disabled and no renegotiation.
- Three [pinned trust anchors](TRUST.md#trust-anchors), ISRG Root X1, ISRG Root X2 and USERTrust ECC Certification Authority. The generated header contains one RSA and two P-384 EC anchors.
- A 1,056,768-byte request limit and a wire-response limit of the smaller of the supplied capacity and 1,179,648 bytes.
- A 20-second elapsed-time budget and 4 seconds per TCP attempt within that budget. Synchronous `getaddrinfo` can block beyond the budget.
- A requirement for authenticated TLS `close_notify`. Bare TCP EOF, capacity overflow and incomplete shutdown are errors. A response exactly filling the buffer can succeed if closure follows without further application bytes.

There is no system CA fallback, general certificate path builder or revocation checker. USERTrust ECC was added for the GitHub chain observed during development. It expands trust for every eligible hostname. Applications remain responsible for deciding which destinations to permit.

The probe and demos have conditional verdicts naming exactly [`tls::ffi::https_exchange`](tls/expected.verdict.axioms). The emitted TLS axiom inventory has SHA-256 `7fffd1071aacd7c01c9168048c3150a74d84ad602545f0f99b3e56c8b6cfc07a`.

#### Runtime transport evidence

On 2026-12-19, the public certificate tests observed these exit codes.

| Host | Exit | Observation |
|---|---:|---|
| `badssl.com` | 0 | HTTP 200 after clean TLS closure |
| `expired.badssl.com` | 11 | Certificate dates rejected |
| `wrong.host.badssl.com` | 12 | Hostname rejected |
| `self-signed.badssl.com` | 13 | Untrusted chain |
| `untrusted-root.badssl.com` | 13 | Untrusted chain |

The original run at 17:52 UTC passed all five cases. The runs after chunked decoding at 18:38 UTC and after installing the third trust anchor at 19:48 UTC returned the same results. Let's Encrypt's X1 test host also exited 0.

The six loopback cases checked SNI, a 41-byte reply with capacities 41 and 42, bare TCP closure, overflow at capacities 40 and 0, and hostname mismatch.

A deliberate C change passed `NULL` to `br_ssl_client_reset`, disabling SNI and server-name checking. The conditional probe build still succeeded. The loopback server detected the missing SNI on the first case. Restoring the host argument returned the loopback suite to 6/6.

This is an observed runtime detection of a change outside the Rattle proof.

### `ffi_smoke` — C linking and verdict enforcement

The separate [smoke test](ffi_smoke/) exercises the external-module C linking path with a small five-parameter C function. It writes the port bytes followed by the input bytes when capacity permits. Its Rattle adapter proves the reported-prefix contract.

The smoke consumer and its two test harnesses list only [`ffi_smoke::ffi::smoke_exchange`](ffi_smoke/expected.verdict.axioms). Neither HTTPS demo depends on this library.

Rattle links even C-only foreign programs through a generated Rust image. The root module registers the pinned Rust nightly toolchain, and [.bazelrc](.bazelrc) selects it for all builds because the prover also resolves a Rust toolchain.

## Mutation checks

[MUTATIONS.md](MUTATIONS.md) records the individual edits, failed proof obligations, controls and runtime observations.

The recorded runs contain **173 distinct proof-detected mutations**, including 98 in JSON and 27 in the demo policies. Four additional checks establish that missing or incorrect foreign axiom declarations are rejected. Ten numbered TLS runtime observations are recorded separately.

| Prefix | Scope | Count | Result |
|---|---|---:|---|
| U | URL parser | 8 | Rejected by proofs |
| F | Smoke adapter | 3 | Rejected by proofs |
| R | Request builder | 10 | Rejected by proofs |
| P | Response head and framing | 10 | Rejected by proofs |
| K | Chunked decoding | 9 | Rejected by proofs |
| T | TLS adapter and probe | 8 | Rejected by proofs |
| J | JSON atoms | 10 | Rejected by proofs |
| S | JSON strings and short escapes | 11 | Rejected by proofs |
| E | Unicode escapes | 14 | Rejected by proofs |
| L | JSON lexical tape | 14 | Rejected by proofs |
| D | JSON document recognizer | 17 | Rejected by proofs |
| G | Independent document grammar | 6 | Rejected by proofs |
| B | Boolean lookup | 13 | Rejected by proofs |
| V | String equality | 13 | Rejected by proofs |
| M | GET policy | 12 | Rejected by proofs |
| Q | POST policy | 15 | Rejected by proofs |
| **Proof subtotal** | | **173** | |
| A | Foreign axiom enforcement | 4 | Rejected by build or verdict checks |
| C | TLS runtime behavior | 10 | Expected behavior observed |
| **Distinct IDs** | | **187** | |

Each proof mutation was applied separately to a working baseline. A syntax error, missing dependency, timeout or resource failure does not count as a proof rejection. The baseline was restored and rechecked after the runs.

### Why the independent theorems matter

A coordinated mutation changes both the implementation and its executable specification in the same way. Exact agreement can survive that change.

Six recorded controls compiled and proved in isolated copies with the relevant independent proof removed. Restoring that proof rejected the same mutation.

| IDs | Coordinated error | Proof that rejected it |
|---|---|---|
| G01, G02 | Accept a trailing comma in an array or object | `DocumentSound.antt:247:61` and `250:60` |
| B13 | Keep the first duplicate root key | `LookupSound.antt:41:27` |
| M12 | Treat HTTP 201 as GET success | `Safety.antt:43:48` |
| V13 | Reverse string equality | `StringEqSound.antt:36:35` |
| Q15 | Accept any unique echo string | `PostSafety.antt:51:15` |

Other coordinated changes rejected by separately stated properties include U08, R10, P10, K09, J10, S11, E14, L14, D16 and D17. They cover raw CR acceptance, truncated bodies, trailing chunk bytes, numeric and string decoding errors, zero-width tokens and raised collection or nesting limits.

D16 and D17 originally failed the explicit collection and stack bound contracts. After the independent document grammar was added, its correspondence proofs also rejected them.

These are selected checks of what the contracts and theorems detect. They do not establish that the specifications capture every intended behavior.

## How the AI collaboration was checked

Shane Martin chose HTTPS as the next project in his Rattle series and kept the repository public. Claude and Codex contributed to the design, implementation, proofs, fixtures and verification work.

Generated files were checked against the pinned compiler, executable specifications, additional theorems and runtime fixtures. The following issues were found during that process.

| Issue | Detection and correction |
|---|---|
| A generated URL test rejected the valid `https://example.com/` | The [Python reference](tests/fixtures/urls.py) flagged it. The intended invalid input was `https://example.com:/`, with an empty explicit port. A correction outside the generated code block had been missed during extraction. |
| Missing `Bool` import in the request proof | The omission was identified in the accompanying prose and corrected before compilation. |
| A request test called `split_at` without establishing the required length | The compiler rejected the proof obligation. The test now asserts the length first. |
| Chunk grammar annotations | The first check required explicit types for two tuple bindings and an empty byte list. |
| The `Token` struct model used `model.pack` directly | The compiler required a field lambda. The model now uses `λ kind start end. model.pack kind start end`. |
| The two `Document` getters failed their validity proofs | Two explicit substitution proofs carry the stored struct invariant to the getter contracts. |
| The Boolean lookup loop lacked an invariant | `json.dev` reported unanswered initialization, preservation and termination goals. The invariant and its `true` import were added in [Invariants.antt](json/proofs/Invariants.antt). |
| The GET interpretation proof could not finish its success branch | The field lookup was separated into `field`, and [a handwritten proof](demo/proofs/Lib.antt) connected the parsed HTTP 200 response to that lookup. |
| A proposed full-file update for the third anchor changed the x86-64 Rust compiler hash and rearranged the C record-I/O loop | Reviewing the diff caught both unrelated changes. They were rejected. The anchor update preserved the working compiler pin and C loop. |
| A file extractor overwrote `MUTATIONS.md` with a single new section | The previous file was restored from Git and the section appended. Subsequent changes used staged copies and baseline hash checks. |

The C hostname mutation described above also demonstrated a limit of the verification process. A successful conditional proof can coexist with a broken trusted implementation.

The Python fixture checks can be run separately.

```bash
python3 -B tests/fixtures/urls.py
python3 -B tests/fixtures/requests.py
python3 -B tests/fixtures/responses.py
python3 -B tests/fixtures/json_cases.py
python3 -B tests/fixtures/demo.py
```

## Building the compiler from source

Upstream estimates four to six hours on 12 native cores with 32 GiB of memory to bootstrap the compiler.

The experimental [OrbStack bootstrap script](scripts/bootstrap-toolchain-orbstack.sh) targets a dedicated x86-64 Ubuntu 24.04 VM under Rosetta on Apple Silicon. Run it with Bash as root inside the VM. It pins the Rattle revision and checksums the rustup and Bazelisk installers.

The experimental VM ran Linux 7.2.12-orbstack. Rosetta executed AVX2 instructions despite `/proc/cpuinfo` omitting the AVX2 flag. Compatibility with Rattle's full machine model and the bootstrap time in that environment remain unconfirmed.

A fresh bootstrap removes previous compiler stages. Do not run two bootstraps in the same workspace.

## Possible future work

- Check a dedicated FFI-free whole-program consumer of the parser and request libraries.
- Prove completeness against the independent JSON grammars.
- Extend the HTTP interoperability profile and JSON access APIs.
- Re-evaluate Rustls through `extern "Rust"` for TLS 1.3 and a different transport integration.

## License

Copyright 2026 Shane Martin

Licensed under the [Apache License, Version 2.0](LICENSE).

This is an independent project. It has no affiliation with or endorsement from Anthropic.
