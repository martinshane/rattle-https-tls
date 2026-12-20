# Rattle HTTPS & TLS

**HTTPS and TLS for [Rattle](https://github.com/anthropics/rattle), Anthropic's verified programming language.**
The goal is to make HTTPS requests from Rattle programs, with formally verified HTTP/1.1 and JSON parsing and TLS handled by [BearSSL](https://bearssl.org/).

> **Status: early work in progress.** The URL parser, the GET/POST request builder and the HTTP/1.1 response parser (including chunked bodies) are proven, and a BearSSL-based TLS transport works in a test program whose verdict is conditional on one named foreign axiom (see [What is proven so far](#what-is-proven-so-far)). It has fetched `https://badssl.com/` and correctly refused expired, wrong-host, self-signed and untrusted-root certificates. The JSON parser is partly done: `null`, `true`, `false`, numbers and strings (short escapes like `\n`, and `\uXXXX` escapes including surrogate pairs) are proven, and so are a bounded tokenizer that splits a whole JSON text into exact source ranges and a bounded document recognizer (`json::parse`) that checks arrays and objects are well formed, with a separate proof that everything it accepts fits an independent grammar for whole documents. Looking up one Boolean member of a root object (`json::lookup_bool`) and checking that one string member equals an expected value (`json::lookup_string_eq`) are proven against both executable specifications and independent meanings defined on that grammar. A GitHub GET demo program (`//demo/get:get`) now works end to end: it fetched two real pull requests over HTTPS and printed `merged=true` and `merged=false`; its verdict is conditional on the same one TLS axiom. A POST demo program (`//demo/post:post`) also works end to end: it sent `rattle-ok` to `https://postman-echo.com/post` and printed `echo=rattle-ok` after checking the echoed `data` string; same single axiom. Rattle itself is an unaudited research preview.

## Why this exists

Rattle's standard library provides TCP and DNS but lacks built-in support for TLS, HTTP and JSON. This project aims to fill that gap by proving the application-layer parsing contracts in Rattle and explicitly documenting the trusted transport layer.

## Use cases

What this is meant to make possible in Rattle:

- **Call web APIs.** Fetch a bounded JSON response from a compatible HTTPS GET endpoint, such as a public weather or service-status API.
- **Call AI model APIs.** Send a JSON request by HTTPS POST to a compatible LLM API (such as Anthropic's) and parse a bounded, non-streaming JSON response.
- **Send webhooks and alerts.** POST a JSON payload to a Slack, Discord or monitoring webhook.
- **Download small files.** Fetch bounded files over HTTPS. The planned HTTP proofs cover message framing, including Content-Length, chunked decoding and rejection of truncated bodies.
- **Parse untrusted input offline.** Use the planned HTTP/1.1 and JSON parsers independently of the network layer.
- **Learn how verified code interacts with foreign libraries.** Explore a Rattle FFI wrapper with explicitly named foreign function axioms.

The current scope assumes caller-supplied serialized JSON. JSON encoding and streaming responses are outside the current milestones.

## Verification goals and trusted components

| Layer | How it is handled |
|---|---|
| URL parsing (`https://` only, DNS hostnames, port, path, query) | **Proven** in Rattle, FFI-free (`url/`) |
| GET and POST request construction (validated headers, bounded POST bodies) | **Proven** in Rattle, FFI-free (`request/`) |
| HTTP/1.1 response parsing (status line, headers, Content-Length, chunked bodies) | **Proven** in Rattle, FFI-free (`response/`) |
| JSON parsing | **In progress:** non-string values (`null`, `true`, `false`, numbers) and strings (short and `\uXXXX` escapes) a bounded tokenizer with exact source offsets, and a bounded document recognizer (arrays/objects, depth ≤ 64) proven equal to its executable specification and sound against an independent document grammar, plus Boolean root-member lookup (`lookup_bool`) and string-member equality (`lookup_string_eq`) proven against independent meanings on that grammar, FFI-free (`json/`) |
| TLS 1.2, certificate and hostname validation | Trusted BearSSL 0.6 (sha256-pinned) and configuration; runtime-tested, not proven |
| Socket I/O and TLS integration | Trusted C wrapper (`tls/c/`), one named axiom; runtime-tested, not proven |

Foreign function contracts are axioms. A false axiom invalidates the
program's guarantees, including memory safety. With foreign code,
Rattle's proofs stop at its intermediate representation (MIR). The
backend theorem that carries them to machine code applies only to
programs without foreign code. The linked executable also depends on
trusted foreign code and build tools.

We plan to check the parsers in separate programs without FFI, so that
Rattle's backend theorem can apply under its stated assumptions.

**Alternative considered.** Re-evaluate Rustls via `extern "Rust"` before
targeting general-purpose use, particularly for TLS 1.3 and opaque Rust types.

See Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL.md)
and [FFI documentation](https://github.com/anthropics/rattle/blob/3237c149/rattle/compiler/backend/abi/ffi/README.md).

## What is proven so far

### `url`: restricted `https://` URL parser

`url::parse(&str)` and `url::parse_bytes(&[u8])` return `Option<Url>`.
The **entire input** is limited to 2,048 bytes, including `https://`.

- The scheme is case-insensitive. The ASCII hostname is 1–253 bytes long,
  with labels of 1–63 bytes. The last label must start with a letter.
  Non-ASCII host bytes are rejected. The parser checks ASCII `xn--` labels
  [like other labels](url/src/fields.rt#L10-L62), without IDNA conversion
  or validation. See the [accepted example](url/src/tests.rt#L93).
- The default port is 443. An explicit port must be decimal, from 1 to
  65535, with no leading zeros. An empty port is invalid.
- A missing path becomes `/`. Explicit paths and queries keep their raw
  bytes, including well-formed `%XX` escapes. The parser does not decode
  them. It distinguishes an absent query from an empty query (`?`).
- Userinfo, fragments, IP literals, raw control bytes and spaces are rejected.

What the compiler checked (upstream rev `3237c149`, `--define=checked=off`):

- **Exact result.** The [parser's return contract](url/src/lib.rt#L142-L144)
  matches the [executable AnTT specification](url/specs/Lib.antt).
  `bazel build //url:url` passes.
- **Independent safety theorem** (`url/specs/Safety.antt`, `parse_safe`):
  for any accepted URL, the host is 1–253 bytes, the port is 1–65535, the
  request target starts with `/` and is at most 2048 bytes, and neither
  the host nor the raw target contains a NUL, CR, LF or space byte.
  This property applies before any decoding by the caller. The same
  theorem also states that the authority (host plus any explicit port)
  is at most 259 bytes and that the authority and request target contain
  only visible ASCII (bytes 33–126), which the request builder relies on.
- **Independent grammar** (`url/specs/Grammar.antt`, separate target
  `//url/grammar:url_grammar`): the parser accepts an input exactly when a
  concatenation-based decomposition grammar describes every byte of it
  (soundness and completeness).
- **Tests and mutations.** All 12 test functions passed (`bazel test
  //url:url_test`). The 126 byte-input cases include 118 literals and
  eight generated boundary cases. Eight deliberate changes, including a
  coordinated change to both code and reference that lets CR through, are
  each rejected by a named proof goal: see [MUTATIONS.md](MUTATIONS.md).
  The proofs caught all eight before the tests were extended; afterwards a
  one-byte query test (`https://x?+`) was added so the test suite alone
  also distinguishes mutation U06.

These are library proofs about Rattle's intermediate representation (MIR).
The `url` crate has no foreign code, but a library build alone does not
establish an executable-level guarantee. That requires a verified whole
program under [Rattle's threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md#L57).

### `request`: GET and POST request bytes

`request::get(&Url, &[Header])` and `request::post(&Url, &[Header], &[u8])`
return `Option<Vec<u8>>`, where `Header` is a borrowed `(name, value)` pair
of byte slices.

- The request line is `GET`/`POST`, the URL's target and `HTTP/1.1`. The
  builder writes `Host` (the URL's authority, keeping an explicit port),
  `Connection: close` and `Accept-Encoding: identity` itself.
- POST always gets exactly one decimal `Content-Length`, including `0`.
  GET has no body and no `Content-Length`.
- Caller headers keep their order and spelling. Names must be nonempty
  HTTP tokens; values may contain only visible ASCII, space and tab, so no
  CR, LF, NUL or DEL. Caller headers named `Host`, `Content-Length`,
  `Transfer-Encoding`, `Connection`, `Expect`, `Upgrade` or
  `Accept-Encoding` (any letter case) are rejected.
- At most 32 caller headers, a body of at most 1 MiB and a head of at
  most 8,192 bytes, all checked before the output is allocated. Anything
  else returns `None`.

What the compiler checked (same revision and flags):

- **Exact result.** `get` and `post` return exactly what the executable
  specification ([`request/specs/Lib.antt`](request/specs/Lib.antt))
  returns, including every rejection. `bazel build //request:request`
  passes.
- **Independent framing theorem** (`request/specs/Safety.antt`,
  `build_safe`): for any accepted request, the head is a list of nonempty
  lines with no CR or LF inside them, each followed by the CRLF the builder
  writes, then the blank line; the head is at most 8,192 bytes; and the
  caller's body follows unchanged. A caller cannot inject a header line.
- **Tests and mutations.** All 9 test functions passed (`bazel test
  //request:request_test`), including injection attempts, mixed-case
  overrides and every limit ±1. Ten deliberate changes were each rejected
  by a named proof goal ([MUTATIONS.md](MUTATIONS.md)). R10 changes code
  and reference together to let CR into header values; only the
  independent framing theorem catches it.

As with `url`, these are library proofs at the MIR level, not yet an
executable-level guarantee.

### `response`: HTTP/1.1 response head and framing

`response::parse(&[u8])` takes a complete received response and returns
`Option<Response>`: status code, reason phrase and the original header
block, borrowed from the input, and the body (borrowed, or an owned
decoded copy for chunked responses). `response::parse_closed` also
accepts a response whose body runs until the connection closes; the
caller may use it only after the TLS layer has confirmed a proper close,
because a byte buffer cannot show why the connection ended
([RFC 9112 §9.8](https://www.rfc-editor.org/rfc/rfc9112.html#section-9.8)).

The accepted profile is deliberately strict:

- Exactly `HTTP/1.1`, a three-digit status 100–599 and a reason phrase
  (possibly empty). Up to eight informational (1xx) responses are skipped;
  `101` is rejected.
- At most 100 header fields and 16 KiB of head. Field names are HTTP
  tokens; values are visible ASCII, space and tab. Folded lines and bare
  LF are rejected.
- `Content-Length` is plain decimal. Two `Content-Length` fields are
  rejected even when equal, as are comma lists, `Transfer-Encoding`
  together with `Content-Length`, and any transfer coding other than
  exactly `chunked`. The body must be exactly the declared length: a
  truncated body or extra bytes after it are rejected. Bodies are capped
  at 1 MiB. 204 and 304 have no body; 205 must be empty.
- Chunked bodies: sizes of 1–8 hex digits (no `+`, `0x` or spaces),
  exact CRLFs, at most 4,096 data chunks and 1 MiB decoded. Chunk
  extensions, trailers and any bytes after the final chunk are rejected.
  (RFC 9112 asks general recipients to ignore unknown chunk extensions;
  this stricter profile is a deliberate interoperability limit.)

What the compiler checked (same revision and flags):

- **Exact result.** `parse_head`, `parse` and `parse_closed` return exactly
  what the executable specification
  ([`response/specs/Lib.antt`](response/specs/Lib.antt)) returns.
  `bazel build //response:response` passes.
- **Independent framing theorem** (`response/specs/Safety.antt`,
  `parse_safe`): for any accepted response, the input is exactly the head
  bytes followed by the returned body, the head is at most 16 KiB, the body
  at most 1 MiB, 204/304/205 bodies are empty, and otherwise a body framed
  by `Content-Length` has exactly that many bytes (stated with ordinary
  equality, not with the parser's own length check). For chunked
  responses, `parse_chunked` adds that the decoded body is exactly the
  in-order concatenation of the chunk payloads under a separately written
  chunk grammar (`response/specs/ChunkGrammar.antt`, with its own hex
  arithmetic), and at most 1 MiB. Header syntax itself
  is specified only by the executable parser; there is no separate proof
  against the RFC grammar.
- **Tests and mutations.** All 11 test functions passed (`bazel test
  //response:response_test`). Nineteen deliberate changes (P01–P10 for
  the head and framing, K01–K09 for chunked decoding) were each rejected
  by a named proof goal. P10 and K09 change code and reference together
  (accepting truncated bodies; accepting bytes after the last chunk);
  only the independent theorems catch them.

The scanner is adapted from the proven HTTP head parser in
[rattle-web](https://github.com/martinshane/rattle-web).

### `json`: first piece, non-string values only

`json::parse_atom(&[u8])` accepts an input that holds exactly one JSON
`null`, `true`, `false` or number, optionally surrounded by the four JSON
whitespace bytes (space, tab, LF, CR), and returns `Option<Atom>`. A number
is returned as the exact bytes it was written with; nothing is converted to
a float or integer. Strings, arrays and objects are **not** handled yet:
for them `parse_atom` returns `None`, which only means "outside this entry
point". The full document parser (`json::parse`) is the next part of this
milestone.

Limits in this piece: the whole input is at most 1 MiB and a number's
spelling at most 1,024 bytes. A byte-order mark, a leading `+`, leading
zeros (`01`), `1.`, `.5`, `NaN` and `Infinity` are rejected, following
[RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) §6.

What the compiler checked (upstream `3237c149`, `--config=recheck`, which
sets `checked=off`):

- **Exact result.** `parse_atom` and every helper return exactly what the
  executable specification ([`json/specs/Lib.antt`](json/specs/Lib.antt))
  returns. `bazel build //json:json` passes.
- **Independent grammar theorem** (`json/specs/AtomGrammar.antt`,
  `parse_atom_sound`): whenever `parse_atom` accepts an input, that input is
  exactly whitespace, then a spelling derivable from a separately written
  grammar (minus sign, integer part, optional fraction, optional exponent,
  or one of the three literals) that matches the returned value, then
  whitespace, and it is at most 1 MiB. The grammar does not call the
  parser's own scanners. This is soundness only: that every grammatical
  input is accepted is stated by the executable specification, not by a
  second theorem.
- **Tests and mutations.** All 5 test functions passed
  (`bazel test //json:json_test`). Ten deliberate changes (J01–J10, see
  [MUTATIONS.md](MUTATIONS.md)) were each rejected by a named proof goal.
  J10 changes code and specification together (allowing a leading `+`);
  only the independent grammar catches it.
- **Fixtures.** [`tests/fixtures/json_cases.py`](tests/fixtures/json_cases.py)
  checks 69 literal cases, 21 boundary and policy checks and 28 files from
  [JSONTestSuite](https://github.com/nst/JSONTestSuite) at commit `1ef36fa`
  (MIT, license copied in `tests/fixtures/`). Each file is stored as
  hex with its SHA-256 and was compared against the upstream archive.
  Only 9 of those files are whole non-string documents that the Rattle
  parser itself is tested on; 15 are one-element arrays whose inner value
  is tested, and 4 (BOM and string cases) wait for the document parser.
  The Python script checks the expected answers; it does not run the Rattle
  code.

### `json`: second piece, strings with short escapes

`json::parse_string(&[u8]) -> Option<String>` accepts an input that holds
exactly one JSON string, optionally surrounded by JSON whitespace, and
returns the decoded text. The bytes between the quotation marks must be
valid UTF-8 (checked strictly) with no raw control bytes below 0x20. The
eight short escapes `\" \\ \/ \b \f \n \r \t` are decoded, and (since the third piece,
below) so are `\uXXXX` escapes. Limits: at most 262,144 bytes between
the quotation marks and 1 MiB of input in total.

What the compiler checked (same setup as above):

- **Exact result.** `parse_string` and its helpers return exactly what
  the executable specification ([`json/specs/Strings.antt`](json/specs/Strings.antt))
  returns. The UTF-8 checks reuse the standard library's own UTF-8
  specification and its checked `String::from_utf8`.
- **Independent theorem** ([`json/specs/StringGrammar.antt`](json/specs/StringGrammar.antt),
  `parse_string_sound`): whenever `parse_string` returns some text, the
  input is exactly whitespace, a quotation mark, a raw spelling, a
  quotation mark and whitespace; the raw spelling and the returned text
  are both valid UTF-8; the returned text is no longer than the spelling;
  and the two are related by a separately written decoding relation
  (`Decodes`) in which every ordinary byte stands for itself and every
  escape stands for the one byte listed in its own eight-row table
  (`Escape`). That table does not reuse the parser's escape function.
  As with the first piece, this is soundness only.
- **Tests and mutations.** All 11 JSON test functions passed (5 earlier,
  6 new). Eleven deliberate changes (S01–S11, [MUTATIONS.md](MUTATIONS.md))
  were each rejected by a named proof goal. S11 changes the code and the
  executable specification together so that `\n` decodes to a carriage
  return; only the independent escape table catches it.
- **Fixtures.** `json_cases.py` now also checks 75 string cases (25
  decoded, 46 rejected, 4 valid `\u` spellings marked deferred) and 16
  more JSONTestSuite files (44 in total), each stored as hex with its
  SHA-256 and compared byte for byte against the upstream archive. The
  Python script checks expected answers only; it does not run the Rattle
  code.

### `json`: third piece, `\uXXXX` escapes and surrogate pairs

`parse_string` now also decodes `\u` followed by exactly four hexadecimal
digits (either case) into the UTF-8 bytes of that character, and an
immediately adjacent pair such as `\uD834\uDD1E` into one supplementary
character (here U+1D11E). A lone or reversed surrogate (`\uDC00`,
`\uD800\uD800`), anything between the two halves of a pair (even a
space), a non-hexadecimal digit and a short spelling like `\u000` are
rejected. Decoded bytes are never read again: `"\u005cu0041"` gives the
six characters `\u0041`, not `A`.

What the compiler checked (same setup as above):

- **Exact result.** The new hexadecimal reader, the pair handling and
  the changed decoder loop return exactly what the executable
  specification ([`json/specs/Unicode.antt`](json/specs/Unicode.antt))
  returns. Turning a number into a character uses the standard library's
  checked `char::from_u32`, and the UTF-8 bytes come from its
  `encode_utf8`, whose contract is upstream's UTF-8 specification.
- **Independent theorem.** The same `parse_string_sound` statement still
  holds. Its decoding relation gained two separately written cases
  ([`json/specs/UnicodeGrammar.antt`](json/specs/UnicodeGrammar.antt)):
  one escaped non-surrogate character, and one surrogate pair whose value
  is computed with upstream's own UTF-16 formula
  (`Rattle.core.specs.Text.Utf16.joined`), not the parser's arithmetic.
  Still soundness only.
- **Tests and mutations.** All 11 JSON test functions passed; the string
  catalog test holds 25 more cases. Fourteen deliberate changes (E01–E14,
  [MUTATIONS.md](MUTATIONS.md)) were each rejected by a named proof goal,
  and S01–S11 and J01–J10 were rerun and rejected again. E14 changes the
  pair arithmetic in the code and the executable specification together
  (so `\uD800\uDC00` would give U+FFFF instead of U+10000); only the
  comparison with upstream's formula catches it.
- **Fixtures.** `json_cases.py` now checks 100 string cases (39 decoded,
  61 rejected, none deferred). The JSONTestSuite surrogate-pair file is
  now an ordinary accepted case (44 upstream files, hashes unchanged).
  The extra Unicode boundary cases are written by us, not taken from
  JSONTestSuite.
- **How it was written.** Codex wrote the files in one round as an edit
  script that checks the SHA-256 of every file it changes; they compiled
  and proved on the first build with no edits.

### `json`: fourth piece, a bounded tokenizer (no structure check yet)

`json::lex(&[u8]) -> Option<Vec<Token>>` splits a whole JSON text into
tokens: the six punctuation bytes `{ } [ ] : ,`, strings (kept as their
original, still-escaped spelling, after being fully validated), and
`null`/`true`/`false`/numbers (kept as their exact spelling). Each token
records its zero-based start and end byte offset in the input. Input is
limited to 1,048,576 bytes and 65,536 tokens. A bare value must be
followed by whitespace, punctuation, a quote or the end, so `01`,
`truefalse` and `1e` are rejected. This step does **not** check structure:
`1:2` and `[1,]` tokenize, and an empty or whitespace-only input gives an
empty token list. The next piece rejects those.

What the compiler checked (same setup as above):

- **Exact result.** Each scanning step and the token loop return exactly
  what the executable specification
  ([`json/specs/Tape.antt`](json/specs/Tape.antt)) returns.
- **Independent theorem** (`lex_sound` in
  [`json/specs/TapeGrammar.antt`](json/specs/TapeGrammar.antt)): every
  successful result accounts for every input byte as either JSON
  whitespace or the spelling of one token, each token range is non-empty,
  and its offsets are tied to the input by addition (the code uses
  subtraction). It reuses the earlier atom and string theorems. Still
  soundness only, and only lexical.
- **Tests and mutations.** 16 JSON test functions passed (5 new).
  Fourteen deliberate changes (L01–L14, [MUTATIONS.md](MUTATIONS.md))
  were each rejected by a named goal, and the 35 earlier J/S/E changes
  were rerun and rejected again. L14 makes every token zero-width in both
  the code and the executable specification, so they still agree (the
  input `true` would get range [0, 0) instead of [0, 4)); only the
  independent `position_sound` caught it.
- **Fixtures.** `json_cases.py` adds 80 tokenizer cases (44 accepted,
  36 rejected), 12 boundary cases, and runs the complete bytes of all 44
  pinned JSONTestSuite files through its own tokenizer model (24
  tokenized, 20 rejected). Two of those (`n_single_space`,
  `n_structure_no_data`) tokenize to an empty list but are invalid
  documents; the document parser must reject them.
- **How it was written.** Codex wrote the files in one round as a
  hash-checked edit script. One line needed fixing before it compiled:
  the struct model for `Token` had to name its fields
  (`λ kind start end. model.pack kind start end`), which the compiler
  reported at `json/src/tape.rt:29`. After that it proved on the first
  build.

### `json`: fifth piece, whole documents (arrays and objects)

`json::parse(&[u8]) -> Option<Document>` accepts an input holding exactly
one complete JSON value, with arrays and objects nested at most 64 deep
and at most 16,384 entries per array or object, on top of the
tokenizer's limits (1,048,576 bytes, 65,536 tokens). It rejects what the
tokenizer let through: `1:2`, `[1,]`, `{"a":1,}`, a missing colon, a
non-string key, an empty input, or a second value after the first. A
successful `Document` keeps the original bytes and the full token list in
source order; keys are not decoded or deduplicated yet, so
`{"a":1,"a":2}` is accepted with both members. The check is a loop over
the tokens with an explicit stack (one saved state per open container),
not recursion.

What the compiler checked (same setup as above):

- **Exact result.** Every transition, the token loop and `parse` itself
  return exactly what the executable specification
  ([`json/specs/Document.antt`](json/specs/Document.antt)) returns, and a
  returned `Document` carries a proof that its token list is the
  tokenizer's output for its bytes and was accepted.
- **Separate bounds.** Two contracts independent of that agreement: a
  successful slot reservation never yields more than 16,384 entries, and
  no transition takes the stack from at most 64 saved states to more.
- **Independent grammar:** added in the sixth piece below (soundness
  only).
- **Tests and mutations.** 22 JSON test functions passed (6 new,
  including 65,535/65,536/65,537-token and 64/65-deep boundaries).
  Seventeen deliberate changes (D01–D17, [MUTATIONS.md](MUTATIONS.md))
  were each rejected by a named goal, and the 49 earlier J/S/E/L changes
  were rerun and rejected again. D16 raises the entry limit to 16,385 and
  D17 the depth limit to 65 in both the code and the executable
  specification, so they still agree; only the separate bound contracts
  caught them.
- **Fixtures.** `json_cases.py` adds 100 document cases (40 accepted,
  60 rejected) and 15 boundary cases, and runs 62 pinned JSONTestSuite
  files (18 new, each re-hashed against the upstream archive) through its
  own model: 31 accepted, 31 rejected.
- **How it was written.** Codex wrote the files in one round as a
  hash-checked edit script. The two getters (`input()`, `tokens()`) did
  not prove automatically: the tactic did not use the struct's stored
  invariant. Claude added two short proofs in `json/proofs/Lib.antt`
  that carry that invariant across the struct's model; nothing in the code or
  contracts changed.

### `json`: sixth piece, independent grammar for whole documents

[`json/specs/DocumentGrammar.antt`](json/specs/DocumentGrammar.antt)
defines JSON documents over the token list as an inductive grammar that
never mentions the recognizer, its stack or its transitions: a value is
an atom, a string, or a bracketed array/object; a comma must be followed
by a real element or member; a member is a string key, a colon and a
value; opening a container needs depth + 1 ≤ 64, and each entry needs
its position + 1 ≤ 16,384. `Complete` means one value uses the whole
token list.

What the compiler checked:

- **Soundness** ([`json/specs/DocumentSound.antt`](json/specs/DocumentSound.antt),
  `parse_sound`): if the executable specification accepts an input, the
  stored bytes are that input, the token list is what the independent
  tokenizer grammar describes, and the token list is `Complete` under the
  document grammar. `result_sound` connects this to what `json::parse`
  returns through its existing contract. The proof walks a successful
  run backwards, rebuilding grammar evidence from the stack
  ([`DocumentStack.antt`](json/specs/DocumentStack.antt)). No code,
  contract or test changed; the 22 JSON tests still pass.
- **Not proven:** completeness (that every document the grammar allows
  is accepted). The fixtures check acceptance in practice.
- **Mutations.** G01 and G02 make both the code and the executable
  specification accept a trailing comma (`[1,]`, `{"a":1,}`). Built
  against the previous proofs, both **compiled and proved** (we ran that
  control); with the grammar proof present, both are rejected at
  `DocumentSound.antt:247` / `:250`. G03–G06 change the grammar alone
  (colon byte, comma byte, entry limit, depth limit) and are each
  rejected. All 66 earlier JSON mutations were rerun and rejected again;
  D16 and D17 (the coordinated limit changes) now fail first in the
  grammar proof (round 12 had them failing only at the separate bounds). Total: 72 JSON
  mutations, all rejected ([MUTATIONS.md](MUTATIONS.md)).
- **How it was written.** Codex wrote the three grammar/proof files and
  the mutation list in one round and predicted each failure location;
  all six matched on the first build, and the files needed no edits.

### `json`: seventh piece, Boolean member lookup

`json::lookup_bool(input: &[u8], key: &str) -> Option<bool>` first runs
`json::parse` on the whole input, then walks the token list once more.
It returns `Some(b)` only when the root is an object with **exactly one**
member whose decoded key equals `key` byte for byte (escapes such as
`mer\u0067ed` decoded; no Unicode normalization or case folding) and
that member's value is the literal `true` or `false`. A nested match
does not count, two matching keys give `None` even if one holds a
non-Boolean value, and any input `json::parse` rejects gives `None`.
This is the piece the GitHub demo needs (`"merged"`).

What the compiler checked:

- **Exact result.** Every helper, the token loop and `lookup_bool`
  return exactly what the executable specification
  ([`json/specs/Lookup.antt`](json/specs/Lookup.antt)) returns.
- **Independent meaning** ([`LookupMeaning.antt`](json/specs/LookupMeaning.antt),
  [`LookupSkip.antt`](json/specs/LookupSkip.antt),
  [`LookupSound.antt`](json/specs/LookupSound.antt)): on a grammar
  derivation of the accepted token list (sixth piece), `report` lists one
  entry per root member whose decoded key matches, using the string
  decoder's own grammar, and never looks inside nested values. The
  theorem `result_iff` states both directions: `lookup_bool` returns
  `Some b` if and only if the input parses and that list is exactly
  `[Some b]`. It makes no claim about inputs `json::parse` rejects
  (grammar completeness is still not proven).
- **Tests and mutations.** 25 JSON test functions passed (3 new; the
  catalog has 28 literal cases, 9 hits and 19 misses; 7 key-argument
  checks such as the empty key, `\uD834\uDD1E` and an unnormalized `e\u0301`;
  and an object holding a 16,384-element array). Thirteen deliberate changes (B01–B13,
  [MUTATIONS.md](MUTATIONS.md)) were each rejected at the predicted
  goal. B13 makes both the code and the executable specification keep
  the first of two duplicate keys: with `LookupSound.antt` removed it
  **compiled and proved** (we ran that control), and with it present it
  is rejected at `LookupSound.antt:41`. All 72 earlier JSON mutations
  were rerun and rejected again. Total: 85 JSON mutations, all rejected.
- **Fixtures.** `json_cases.py` checks the same 28-case catalog against
  its own Python model (decode, then count matching keys).
- **How it was written.** Codex wrote the implementation, the four
  specification/proof files, the tests and the mutation list in one round.
  Its files left out the loop invariant for the token loop, so the first
  `json.dev` run stopped with "`lookup-walk` has goals that proofs/
  doesn't answer". Claude added the invariant (finishing the unread tokens
  with the current state gives the original result; measure = tokens left)
  in [`json/proofs/Invariants.antt`](json/proofs/Invariants.antt), plus a
  missing `true` import. Everything else, including the mutual-induction
  proofs, built unchanged on the first full build.

### `json`: eighth piece, string member equality

`json::lookup_string_eq(input: &[u8], key: &str, expected: &str) -> Option<bool>`
uses the same rules as `lookup_bool` to find exactly one root member
whose decoded key equals `key`. If that member's value is a JSON string,
it decodes the value and returns `Some(true)` when the decoded bytes
equal `expected` byte for byte and `Some(false)` when they differ. It
returns `None` for anything `json::parse` rejects, a non-object root, a
missing key, two or more matching keys (even if only one holds a
string) or a non-string value. `"rattle\u002dok"` therefore equals
`rattle-ok`; `"e\u0301"` does not equal `é` (no Unicode normalization).
This is the piece the POST demo needs (`"data"` in the echo reply).

What the compiler checked:

- **Exact result.** Every helper, the token loop and `lookup_string_eq`
  return exactly what the executable specification
  ([`json/specs/StringEq.antt`](json/specs/StringEq.antt)) returns.
- **Independent meaning** ([`StringEqSound.antt`](json/specs/StringEqSound.antt)):
  on the grammar derivation of the accepted input, `report` lists one
  entry per matching root member (the raw string spelling, or nothing for
  a non-string value). The theorem `result_iff` states both directions:
  `lookup_string_eq` returns `Some b` if and only if the input parses,
  that list has exactly one string entry, the string decoder's own grammar
  gives its decoded bytes, and those bytes equal `expected` (`b = true`)
  or differ from it (`b = false`). The reverse direction also keeps the
  fact that the executable decoder produced those bytes, because decoder
  completeness is not proven; as before, nothing is claimed about inputs
  `json::parse` rejects.
- **Tests and mutations.** 27 JSON test functions passed (2 new: a
  28-case catalog with 6 equal, 6 unequal and 16 `None` results, including
  the exact 286-byte reply postman-echo.com sent us; and 5 argument checks
  such as the empty key, a surrogate pair and `e\u0301`). Thirteen
  deliberate changes (V01–V13, [MUTATIONS.md](MUTATIONS.md)) were each
  rejected. V13 flips the final comparison in both the code and the
  executable specification, so those two still agree; it is rejected
  only at `StringEqSound.antt:36:35` ("the two types differ only where one
  has `list_eq eqb decoded expected` and the other has
  `not (list_eq eqb decoded expected)`"), and with `StringEqSound.antt`
  removed it **compiled and proved** (we ran that control). All 85
  earlier JSON mutations were rerun and rejected again. Total: 98 JSON
  mutations, all rejected.
- **Fixtures.** `json_cases.py` checks the same 28 cases against its own
  Python model (decode, count matching keys, then compare only real JSON
  strings: its `Number` type is a `str` subclass, so it uses an exact type
  check).
- **How it was written.** Codex wrote the implementation, both
  specification files, the proof, the tests and the mutation list in one
  round, as new files plus a hash-checked edit script for six existing
  files. This time it included the loop invariant, and everything built
  and proved on the first try with no edits by Claude.

### `tls`: HTTPS transport (trusted C, conditional verdict)

`tls::fetch(&Url, request, buffer)` sends request bytes to the URL's
host and port over TLS and returns a status plus, on success, exactly
the received prefix of the buffer. One synchronous C function,
`https_exchange` ([`tls/c/`](tls/c/)), does DNS, TCP, the TLS handshake
and I/O with [BearSSL 0.6](https://bearssl.org/) (archive pinned by
SHA-256). Settings: TLS 1.2 only, six ECDHE AEAD cipher suites, chain
and hostname validation by BearSSL's minimal X.509 verifier, no SHA-1,
no renegotiation, a 20-second overall budget. A response counts only
if the server ends with an authenticated TLS `close_notify`; a bare TCP
close is an error.

**Trust anchors are deliberately minimal:** three self-signed roots,
Let's Encrypt's ISRG Root X1 and X2 and Sectigo's USERTrust ECC (files
pinned by SHA-256, which we checked against the downloaded files; see
[TRUST.md](TRUST.md#trust-anchors)). USERTrust ECC was added so the demo
can reach `api.github.com`; it widens trust for every host, not just
GitHub. Sites that chain to other roots fail with "untrusted". There is
no revocation checking.

What the compiler checked:

- The Rattle adapter (`//tls:tls`) and a consumer program
  (`//tls/check:probe`: URL parse → GET request → TLS → response parse)
  prove their contracts, **assuming** the C function honors its
  declared contract (output buffer length unchanged, status within a
  fixed range, count no larger than the buffer). The verdict names
  exactly that one axiom, byte-identical to
  [`tls/expected.verdict.axioms`](tls/expected.verdict.axioms);
  builds without the allowlist, or with a wrong name, are refused.
- Eight deliberate changes to the Rattle adapter and consumer were
  each rejected by a named proof goal (T01–T08 in
  [MUTATIONS.md](MUTATIONS.md)).

What was only tested (no proof covers the C code, BearSSL or TLS):

- Public hosts, 2026-12-19: `badssl.com` returned HTTP 200 over a
  clean TLS close; `expired.badssl.com`, `wrong.host.badssl.com`,
  `self-signed.badssl.com` and `untrusted-root.badssl.com` each failed
  with the matching certificate error, not a generic network error.
  Recorded output is in [TRUST.md](TRUST.md#transport-validation).
- A local loopback test (6 cases) checks SNI, exact-capacity responses,
  rejection of a bare TCP close, overflow and a hostname mismatch.
- We broke the C code on purpose (no host name passed to BearSSL, which
  disables SNI and the name check). Every Rattle proof still passed; the
  loopback test caught it. That is what "trusted" means here.

The network test is run by hand; CI does not depend on the network.

### `demo`: GitHub GET demo (conditional verdict, run live)

`bazel-bin/demo/get/get URL` accepts exactly two compiled-in URLs,
`https://api.github.com/repos/mikamika06/awesome-rattle/pulls/8` and
`https://api.github.com/repos/anthropics/rattle/pulls/14` (any other
argument exits 64 with no output). It builds the GET request with
three fixed headers (`User-Agent`, `Accept`,
`X-GitHub-Api-Version: 2022-11-28`), fetches it through `tls::fetch`,
parses the reply with `response::parse_closed`, and looks up the root
`merged` member with `json::lookup_bool`. It prints `merged=true` or
`merged=false` plus a newline and exits 0, or prints nothing and exits
67 (framing rejected), 68 (status other than 200), 69 (no unique
Boolean `merged`) or 1–14 (transport error). No byte from the response
is ever copied to stdout.

What the compiler checked (`//demo:demo`, FFI-free):

- **Exact plan.** `plan(wire)` returns exactly the exit code and the
  whole stdout byte string that the executable specification
  ([`demo/specs/Lib.antt`](demo/specs/Lib.antt)) gives for those bytes.
- **Independent safety** ([`demo/specs/Safety.antt`](demo/specs/Safety.antt)):
  for every input, either the output is a success line and there is an
  accepted complete response (with the response parser's own safety
  theorem), status exactly 200 and a unique decoded root Boolean
  `merged` (the JSON lookup's independent meaning) matching the line,
  or the exit code is 67/68/69 and the output is empty.
- **The executable** `//demo/get:get` proves no panics and an exit-code
  bound for its `run`, and its verdict names exactly one axiom,
  `tls::ffi::https_exchange`, byte-identical to
  [`tls/expected.verdict.axioms`](tls/expected.verdict.axioms)
  (checked by `scripts/check-tls-axioms.sh` with the other three
  inventories).
- **Tests and mutations.** 7 test functions passed (2 request byte
  checks, 6 rejected destinations, 23 canned responses: 6 successes,
  6 framing, 4 status and 7 field failures, checked separately by
  `tests/fixtures/demo.py`). Twelve deliberate changes (M01–M12,
  [MUTATIONS.md](MUTATIONS.md)) were each rejected. M12 changes the
  code and its executable specification together to accept status
  201: with `Safety.antt` removed it **compiled and proved** (we ran
  that control); with it present it is rejected at `Safety.antt:43`.

What was only run (no proof covers TLS, the C code, GitHub or the
network): on 2026-12-19 at 23:10 UTC, `tests/demo-network.sh` on the
build machine printed `PASS: demo-network 2 cases`: exit 0 with exactly
`merged=true\n` for awesome-rattle#8 (merged) and `merged=false\n` for
anthropics/rattle#14 (closed without merge). The binary's SHA-256 was
`3f46c433…6b7e`. Four bad-argument runs of the real binary exited 64
with empty output. These are live public facts that can change.

How it was written: Codex wrote all the demo files in one round.
The first `demo.dev` run proved every function except `interpret`,
whose success branch the default tactic could not finish. Claude split
the field lookup into its own function `field` (same behavior; the
executable specification gained a matching `field` abbreviation) and
wrote the remaining step by hand in
[`demo/proofs/Lib.antt`](demo/proofs/Lib.antt): rewrite the parse
result with the matched `Some` value, then show an accepted
status-200 reply selects the lookup. No contract was weakened. Codex's
predicted location for M12 matched the run.

### `demo`: postman-echo POST demo (conditional verdict, run live)

`bazel-bin/demo/post/post` takes no arguments (any argument exits 64
with no output). It sends one fixed 147-byte request,
`POST /post` to `postman-echo.com` with `Content-Type: text/plain` and
the 9-byte body `rattle-ok`, through `tls::fetch`, parses the reply
with `response::parse_closed`, and checks with
`json::lookup_string_eq` that the root object has exactly one member
`data` whose decoded string equals `rattle-ok`. It prints
`echo=rattle-ok` plus a newline and exits 0, or prints nothing and
exits 67 (framing rejected), 68 (status other than 200), 69 (no unique
string `data`), 71 (a unique `data` string with different decoded
bytes) or 1–14 (transport error). No byte from the response is copied
to stdout.

What the compiler checked (`//demo:demo`, FFI-free):

- **Exact plan.** `demo::post::plan(wire)` returns exactly the exit
  code and stdout bytes that [`demo/specs/Post.antt`](demo/specs/Post.antt)
  gives; `echo_post` returns exactly the request builder's bytes for
  the fixed header and body.
- **Independent safety** ([`demo/specs/PostSafety.antt`](demo/specs/PostSafety.antt)):
  for every input, exit 0 with the success line only when there is an
  accepted complete response (with the response parser's safety
  theorem), status exactly 200 and a unique root string `data` equal
  to `rattle-ok` under the JSON lookup's independent meaning; exit 71
  only with a decoded inequality witness; otherwise 67/68/69 with
  empty output.
- **The executable** `//demo/post:post` proves no panics and an
  exit-code bound for `run`; its verdict is byte-identical to the
  binary and names exactly one axiom, `tls::ffi::https_exchange`,
  byte-identical to [`tls/expected.verdict.axioms`](tls/expected.verdict.axioms)
  (now five inventories checked by `scripts/check-tls-axioms.sh`).
- **Tests and mutations.** The demo test target now has 13 test
  functions, all passed (the POST part: the exact request bytes and 24
  canned responses: 5 successes, 5 framing, 4 status, 7 field and 3
  different-string failures, checked separately by
  `tests/fixtures/demo.py`). Fifteen deliberate changes (Q01–Q15,
  [MUTATIONS.md](MUTATIONS.md)) were each rejected, and M01–M12 were
  rerun and rejected again. Q15 changes the code and its executable
  specification together to accept any unique string: with
  `PostSafety.antt` removed it **compiled and proved** (control run);
  with it present it is rejected at `PostSafety.antt:51:15`, the
  location Codex predicted.

What was only run (no proof covers TLS, the C code, postman-echo or
the network): on 2026-12-20 at 00:17 UTC (2026-12-19 16:17 PT),
`tests/post-network.sh` on the build machine printed
`PASS: post-network 1 case`: exit 0 and exactly the 15 bytes
`echo=rattle-ok\n`. The binary's SHA-256 was `0da855be…2484`. The GET
demo's live test was rerun in the same session and passed both cases
again. Four bad-argument runs of the POST binary exited 64 with empty
output. postman-echo is a third-party service and can change.

How it was written: Codex wrote all the POST files and the edit script
in one round, and its files compiled, proved and passed their tests on
the first compiler run with no edits.

### `ffi_smoke`: C call with a named axiom (toolchain check, not TLS)

Before any TLS code, `ffi_smoke/` checks the foreign-code path the TLS
layer will use: a 20-line C function with the same argument shape as the
planned `https_exchange` (input slice, port, output buffer, signed count),
declared in Rattle with a contract, behind a proven safe adapter that
returns only the written prefix. The consumer binary's verdict is
**conditional**: it holds only if the C function honors its contract,
and the verdict file names exactly that one axiom
([`ffi_smoke/expected.verdict.axioms`](ffi_smoke/expected.verdict.axioms),
compared by `scripts/check-axioms.sh`). A build without the `axioms`
attribute, or naming a different function, is refused. Three adapter
mutations are rejected by proofs. Changing the C code alone is not caught
by any proof; that is what "trusted" means here. See [TRUST.md](TRUST.md).

Linking C from a module outside the Rattle repository needed one setup
step the URL crate did not: the root `MODULE.bazel` must register Rattle's
pinned Rust nightly toolchain itself, because Rattle links even C-only
programs through a generated Rust image.

### How the AI collaboration was checked

Shane Martin chose HTTPS as the next project in this Rattle series.
Claude and Codex contributed to the design, code, proofs and tests.

The first generated test file incorrectly rejected `https://example.com/`.
Codex noted the correction outside the code block. Extracting the file
missed that note, but the [Python reference](tests/fixtures/urls.py)
flagged the mismatch. The corrected test rejects `https://example.com:/`
instead: the colon introduces a port with no digits.

In the request builder round, Codex's proposed files compiled and proved
on the first compiler run except for two things: a missing `Bool` import,
which Codex itself flagged in prose after the code block and which was
applied before compiling, and one test helper whose `split_at` call the
compiler could not show was in bounds. That test now asserts the length
first; no library contract changed. The response parser's files
compiled, proved and passed their tests on the first compiler run with
no changes. The TLS round's files (C wrapper, Bazel rules for BearSSL,
adapter, consumer, scripts) also built and passed on the first run, and
all five public-host results matched what Codex predicted before any
run. The chunked decoder's new chunk-grammar proof needed three small
fixes from the first compiler run (two tuple `let`s needed type
annotations and one empty list needed an explicit type); nothing in the
contracts changed. The C-side break described above was added by Claude to show
the limit of the proofs. The first JSON piece (number grammar, scanners and the
independent grammar theorem) compiled, proved and passed its tests on
the first compiler run with no changes to Codex's files, and its ten
planned mutations were all rejected at the goals Codex predicted. The string piece did the same: Codex's
files compiled and proved on the first run with no edits, and all eleven
string mutations were rejected at the goals it predicted.

Run `python3 -B tests/fixtures/urls.py`, `requests.py`, `responses.py`, `json_cases.py` and `demo.py`
to check the expected answers.
Those commands do not execute the Rattle code. The Rattle test target
and proof builds above check the implementation.

## Milestones

1. Bootstrap Rattle and obtain a verdict for a C call with an explicit axiom. *(done)*
2. Fetch a bounded response through BearSSL and test certificate failures. *(done)*
3. Prove the URL *(done)*, request *(done)* and HTTP/1.1 response contracts *(done,
   including chunked decoding)*, including
   Content-Length and chunked response framing. Support GET and POST with
   validated caller-supplied headers and bounded POST bodies. Reject header
   injection and caller overrides of Host, Content-Length and Transfer-Encoding.
4. Specify and prove a bounded JSON parser. *(in progress: non-string values and
   strings with short and `\uXXXX` escapes, a bounded tokenizer, array/object
   structure, Boolean root-member lookup and string-member equality done; grammar completeness not proven)*
5. Demonstrate a public API request and automate independent proof checks.
   *(GET and POST demos done: live runs recorded above.)*
   *(CI started: [GitHub Actions](.github/workflows/check.yml) rechecks the
   FFI-free crates from source with the public toolchain image on a free
   runner; the URL-only run took 14.5 minutes and URL plus request took
   12 minutes, with one job.)*

## Requirements

Rattle itself runs only on x86-64 Linux with AVX2. Upstream estimates
four to six hours on 12 native cores with 32 GiB of memory to build
the compiler from source.

### Building the toolchain on Apple Silicon

The experimental [bootstrap script](scripts/bootstrap-toolchain-orbstack.sh)
targets a dedicated x86-64 Ubuntu 24.04 VM under OrbStack and Rosetta
on Apple Silicon. Run it with Bash as root inside the VM. It pins the
upstream Rattle revision and checksums the rustup and Bazelisk installers.
Rosetta compatibility and build time remain unconfirmed.

The experimental VM ran Linux 7.2.12-orbstack. Rosetta executed AVX2
instructions despite `/proc/cpuinfo` omitting the AVX2 flag.
Compatibility with Rattle's full machine model, which assumes x86-64-v3
and Linux 6.18 behavior, remains unconfirmed.

A fresh bootstrap removes previous compiler stages. Do not run two
bootstraps in the same workspace.

## License

Copyright 2026 Shane Martin

Licensed under the [Apache License, Version 2.0](LICENSE).

This is an independent project and is not affiliated with or endorsed by Anthropic.
