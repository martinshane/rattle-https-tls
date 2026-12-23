# Trust boundary

This project separates proved Rattle code from explicitly named
foreign assumptions.

## Current status

The URL, request, response (including chunked decoding), JSON and
demo policy libraries are FFI-free. Their MIR proofs have passed on
upstream `3237c149`. The GET and POST executables also link the TLS
transport and have conditional verdicts.

The FFI smoke test exercises the external-module C linking path.
On 2026-12-19 it compiled, linked and ran on x86-64 (upstream
`3237c149`, `--define=checked=off`). The consumer `//ffi_smoke/check:smoke`
and both test harnesses produced a conditional verdict whose axiom file
is byte-identical to `ffi_smoke/expected.verdict.axioms`. It contains
exactly one axiom, `ffi_smoke::ffi::smoke_exchange`. Removing the
`axioms` attribute, or naming a different function, makes the build
fail (`scripts/check-axiom-rejection.sh`).

On 2026-12-19 the TLS adapter and probe passed their conditional
proof checks with the same revision and flags. The probe, both TLS
test harnesses and both demos each emitted an inventory byte-identical
to `tls/expected.verdict.axioms`. The dated runs below record the
separate runtime evidence.

## Upstream baseline

- Rattle revision `3237c1496bb7566637d2bacf51c67d8c984d4e56`
- Bazel `9.3.1`
- Rust `nightly/2026-08-15` for prover targets and foreign linking
- Compiler SHA-256
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`

The external toolchain archives and their hashes are specified in
`MODULE.bazel`.

## Foreign axiom inventory

| Axiom | C symbol | Implementation | Purpose |
|---|---|---|---|
| `ffi_smoke::ffi::smoke_exchange` | `smoke_exchange` | `ffi_smoke/smoke.c` | Exercise the C ABI and bounded output adapter |
| `tls::ffi::https_exchange` | `https_exchange` | `tls/c/https_exchange.c` | Resolve, connect, authenticate, exchange application bytes and check TLS closure |

The probe, two TLS test harnesses and GET and POST demos must each
list only `tls::ffi::https_exchange`. Neither demo depends on the smoke
library. The smoke consumer and its two test harnesses must each list
only `ffi_smoke::ffi::smoke_exchange`.

## Meaning of a conditional verdict

A successful conditional verdict establishes the program's MIR
contract under its listed assumptions.

The executable additionally relies on the backend, generated
adapters and shims, foreign code, hosted runtime, linker, libc,
loader and other code in the linked image.

A false foreign assumption invalidates the conditional guarantee,
including its memory-safety guarantee.

See the upstream [threat model](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL_DETAILS.md#with-foreign-code)
and [foreign ABI documentation](https://github.com/anthropics/rattle/blob/3237c149/rattle/compiler/backend/abi/ffi/README.md).

## Smoke contract

The declaration is in `ffi_smoke/src/ffi.rt`.

The caller supplies a valid shared input slice, a valid exclusive
initialized output slice and a 16-bit port. The input length is
between 1 and 253 bytes. The port is nonzero.

The foreign function respects the Rattle types, borrow permissions
and C ABI. It retains no pointers, performs no callback, does not
panic and does not exit the process.

If it returns, the output slice retains its original length and the
signed result is at most that length.

The contract permits negative results and makes no promise about
the contents of the output buffer. It makes no termination claim.

The implementation is intended to write two port bytes in network
byte order followed by the input bytes. Runtime tests exercise this
behavior, including insufficient output capacity.

## TLS contract

The declaration is in `tls/src/ffi.rt`. The private module contains
one safe foreign declaration within an unsafe C extern block.

The ABI is equivalent to the following declaration.

```c
int64_t https_exchange(const uint8_t *host, size_t host_len,
                       uint16_t port,
                       const uint8_t *request, size_t request_len,
                       uint8_t *out, size_t out_len);
```

Each Rattle slice supplies an address and a length. All three slices
are borrowed for the duration of the call.

### Preconditions

- The host and request are valid shared byte slices.
- The output is a valid exclusive initialized byte slice.
- The host has between 1 and 253 bytes.
- The port is nonzero.

The Rattle URL parser supplies a DNS hostname and an effective port.
The public low-level transport accepts arbitrary request bytes.
Applications should construct those bytes with the verified request
builder using the same URL.

### Foreign assumptions

The declaration is marked `#[never_panics]`.

The function respects its calling convention, the validity of the
Rattle argument and result types, and the permissions represented by
its borrowed slices.

It does not retain pointers, call Rattle code, unwind across the ABI,
exit the process or write outside its permitted output slice.

If it returns, it preserves the output slice length and returns an
integer in the inclusive interval from -13 to the original output
length.

The only explicit postconditions are:

```text
(length out.new ≡ length out.old)
× (pos 0 -ℤ pos 13 ≤ℤ result)
× (result ≤ℤ pos (length out.old))
```

No termination assumption is made.

The contents of the output slice are unspecified, on both success
and failure. The contract makes no claim that the bytes came from
a particular network peer, that a certificate was valid, or that
the transport actually received a closure alert.

### Adapter guarantee

Subject to the foreign assumptions, the Rattle adapter preserves
the length of the supplied output slice.

A negative status exposes no response prefix through the returned
option. The caller still owns the buffer and must disregard its
contents after an error.

A successful result exposes exactly the prefix of the final output
whose length equals the signed count. Its length cannot exceed the
original capacity.

Status -14 is reserved for defensive rejection of an invalid result.
Such a result contradicts the specified foreign contract. A defensive
check cannot repair arbitrary foreign memory corruption.

### Transport status policy

The following meanings are obligations of the trusted implementation.
Runtime tests and source review check them.

| Signed result | Meaning |
|---|---|
| `0..out_len` | Complete application-byte count after clean TLS closure |
| `-1` | Invalid argument or request size |
| `-2` | DNS resolution failed |
| `-3` | TCP connection failed |
| `-4` | Deadline elapsed |
| `-5` | Socket or polling failure |
| `-6` | TCP EOF without successful TLS closure |
| `-7` | Application data exceeded the response capacity |
| `-8` | Other TLS protocol or handshake failure |
| `-9` | Local resource, clock or random source failure |
| `-10` | Other certificate validation failure |
| `-11` | Certificate expired or not yet valid |
| `-12` | Certificate hostname mismatch |
| `-13` | Chain did not terminate at a trusted anchor |
| `-14` | Invalid foreign result detected by the Rattle adapter |

The transport does not return a partial response on an error.

## Pinned TLS implementation

The source archive is
[BearSSL 0.6](https://bearssl.org/bearssl-0.6.tar.gz).

- Archive size 765,094 bytes.
- SHA-256 `6705bba1714961b41a728dfc5debbe348d2966c117649392f8c8139efc83ff14`.
- Repository rule in `MODULE.bazel`.
- BUILD overlay in `tls/bearssl.BUILD.bazel`.
- Upstream license in the archive's `LICENSE.txt`.

The overlay compiles the upstream C library and its command-line
tool separately. The tool generates the anchor header during the
build. It is absent from the runtime dependency graph of the HTTPS
consumer.

The C build selects GNU C11, `-O2`, `-fno-strict-aliasing`,
`BR_RDRAND=0`, `BR_USE_URANDOM=1`, `BR_USE_UNIX_TIME=1`,
`BR_LE_UNALIGNED=0` and `BR_BE_UNALIGNED=0`.

The project supplies no `-march=native` option.

The source pin establishes which bytes a build accepts. It does not
establish the security or correctness of the pinned implementation.

Review upstream fixes, compiler compatibility and the suitability
of the TLS implementation before relying on it for sensitive data.

## Trust anchors

The transport trusts three explicitly selected self-signed roots.

The following SHA-256 hashes identify the exact downloaded artifacts.

| Root | Source | Download SHA-256 |
|---|---|---|
| ISRG Root X1 | [DER](https://letsencrypt.org/certs/isrgrootx1.der) | `96bcec06264976f37460779acf28c5a7cfe8a3c0aae11a8ffcee05c0bddf08c6` |
| ISRG Root X2 | [DER](https://letsencrypt.org/certs/isrg-root-x2.der) | `69729b8e15a86efc177a57afb7171dfc64add28c2fca8cf1507e34453ccb1470` |
| USERTrust ECC Certification Authority | [NetBSD PEM](https://github.com/NetBSD/src/blob/3cf8a36492e6dcdda09649894e1d0f8c6465579f/external/mpl/mozilla-certdata/share/certs/USERTrust_ECC_Certification_Authority.pem), [crt.sh fallback](https://crt.sh/?d=2841410) | `08fb40ba4144166f6ae80c7ab60be23e97e5083836d45fa85a33a5d0bfec10f8` |

The ISRG fingerprints are independently listed in the
[ISRG 2025 WebTrust report, page 5](https://letsencrypt.org/audits/ISRG-2025-WTCA.pdf#page=5).

See the issuer's [certificate directory](https://letsencrypt.org/certificates/)
for chain information and trust periods.

The primary USERTrust ECC source is the Mozilla certificate-data
copy in NetBSD at commit
`3cf8a36492e6dcdda09649894e1d0f8c6465579f`; crt.sh is the fallback
(Bazel tries the URLs in order and applies the same SHA-256 pin to
either). Both were checked as byte-identical 948-byte PEM files.
Its normalized DER certificate has SHA-256 fingerprint
`4ff460d54b9c86dabfbcfc5712e0400d2bed3fbc4d4fbdaa86e06adcd2a9ad7a`.

Its public key uses P-384 and its encoded expiration date is
2038-01-18.

[Sectigo's root migration documentation](https://www.sectigo.com/sectigo-public-root-cas-migration)
identifies the source. The DER fingerprint and key information
can be checked against
[Apple's certificate inventory](https://support.apple.com/en-us/121672).

USERTrust ECC was selected to support the GitHub API certificate
chain observed during development. The chain included a Sectigo
Public Server Authentication Root E46 certificate cross-signed
by USERTrust ECC.

This expands trust for all eligible DNS hostnames. The transport
does not restrict this CA to GitHub.

The Bazel target `//tls:anchors` invokes the equivalent of

```bash
brssl ta -q \
    isrgrootx1.der \
    isrg-root-x2.der \
    usertrust-ecc.pem \
    > anchors.h
```

The pinned BearSSL 0.6 tool accepts both DER and PEM certificate
inputs through `tools/certs.c:116–139` and `tools/files.c:274–298`.

The generated header contains BearSSL distinguished names, public
keys and trust flags. The C wrapper checks that exactly three
anchors were generated.

The manual verification script downloads the pinned inputs,
checks the normalized USERTrust ECC fingerprint and verifies the
generated anchor count, CA flags and key types.

```bash
JOBS=12 bash scripts/check-anchors.sh /root/tlsdist
```

There is no system CA fallback, downloaded runtime trust store or
environment-variable override.

The accepted CA set deliberately limits the servers this client can
authenticate. A certificate chain rooted elsewhere must fail.

Anchor changes require explicit review of the source, DER fingerprint,
CA identity, trust policy and affected endpoints. Review continued
trust independently of the root certificate's encoded expiration
date. The generated trust-anchor structures do not preserve the
root certificate's full validity policy.

Adding or removing an anchor changes runtime authentication policy.
It does not change the Rattle foreign declaration or its axiom.

## TLS and X.509 configuration

- TLS 1.2 exclusively.
- ECDHE with RSA or ECDSA authentication.
- ChaCha20-Poly1305 or AES-GCM.
- SHA-1 disabled for TLS and certificate signature verification.
- Minimum RSA certificate key length of 256 bytes.
- No session resumption.
- No renegotiation.
- No client certificate.
- SNI and certificate identity checking receive the same nonempty
  hostname, excluding the port.
- No application-layer protocol negotiation. The caller sends
  HTTP/1.1.
- OS-provided randomness from `/dev/urandom`.

`br_ssl_client_init_full` installs the minimal X.509 verifier. The
wrapper then restricts the protocol versions, cipher suites and
verification configuration.

The verifier checks the supplied path against the pinned anchors,
the identity of the requested host and certificate validity dates.

BearSSL's minimal verifier has a restricted certificate profile.
It depends on the received certificate sequence, does not perform
general certificate path building, and does not implement revocation
checking. Unsupported noncritical extensions can be ignored. Its
identity matching includes common-name fallback when appropriate
under its own certificate profile.

This client does not provide a browser-equivalent certificate policy.

See the [BearSSL API overview](https://www.bearssl.org/api1.html)
and [X.509 documentation](https://www.bearssl.org/x509.html).

## Resource and closure policy

The C wrapper owns resolution, connection, TLS state, request
transmission, response reception and cleanup for one synchronous call.

| Resource | Limit |
|---|---|
| Host | 253 bytes |
| Request | 1,056,768 bytes |
| Response wire bytes | Smaller of caller capacity and 1,179,648 bytes |
| Overall elapsed budget | 20 seconds |
| Individual TCP attempt | 4 seconds within the overall budget |
| Foreign stack reserve | 1 MiB for the consumer and test harnesses |

The wrapper uses nonblocking Linux sockets, a monotonic clock and
`poll`. It checks `SO_ERROR` on asynchronous connection completion
and uses `MSG_NOSIGNAL` for writes.

Synchronous `getaddrinfo` can block beyond the elapsed budget.
The wrapper checks the budget after resolution. The manual network
script supplies a separate process timeout.

BearSSL contexts and record buffers are allocated for one exchange,
cleared and released before returning. No socket or TLS handle is
returned to Rattle. The transport owns no persistent session cache.

The wrapper submits a nonempty request, flushes the final application
record and processes incoming application records until TLS closure.
It never initiates successful shutdown itself.

Success requires the BearSSL engine to reach `BR_SSL_CLOSED` with
`BR_ERR_OK` after the complete request has been submitted.

A full response buffer may still be exactly large enough. The engine
continues processing TLS records. Any additional application bytes
produce a capacity error. This permits an exact-capacity response
followed by a valid closure alert.

TCP EOF, an elapsed deadline, a capacity error and a failed
reciprocal closure are failures. This strict policy can reject
otherwise usable HTTP responses from servers that close TCP without
completing TLS shutdown.

The probe and both demos use `response::parse_closed` only after
`tls::fetch` returns a response prefix. They rely on the C implementation
for the meaning of a successful status, including authenticated closure.

The HTTP parser accepts the restricted chunked profile as well as
fixed-length and authenticated-close-delimited responses.

## Additional trusted components

The complete executable depends on:

- The pinned BearSSL source and configuration.
- The three trust anchors and continued trust in their issuing CAs.
- The anchor conversion program and the integrity of its build.
- The C wrapper and its ABI correspondence with `tls/src/ffi.rt`.
- The C and Rust compilers, Bazel rules, linker and loader.
- The Rattle compiler, generated adapters, backend and hosted runtime.
- The C library, including the resolver and any configured name
  service modules.
- The operating system, kernel, network stack, clocks and randomness.
- The integrity of the build host and runtime environment.

DNS supplies candidate addresses. The received certificate is checked
against the original hostname. Callers are responsible for deciding
which URLs and destinations they permit. The client does not enforce
an outbound network access policy.

## Not covered

No proof or test here covers timing or other side channels, or the
bytes that stay in memory after an exchange. BearSSL's own claims about
constant-time code are its authors'. The programs assume that
descriptors 0, 1 and 2 are open at the start.

## Inventory verification

The expected complete verdict texts are stored in:

- `ffi_smoke/expected.verdict.axioms`
- `tls/expected.verdict.axioms`

After building the corresponding consumers and test harnesses, run:

```bash
bash scripts/check-axioms.sh
bash scripts/check-axiom-rejection.sh
bash scripts/check-tls-axioms.sh
```

The inventory checks require the exact function allowlist and compare
the complete emitted text for each executable. Missing, empty or
changed files fail the check.

The rejection checks require a successful baseline, failure after
removing the foreign allowlist and failure after naming the wrong
function. They check the expected diagnostics.

Any change to an inventory requires review of the declaration, the
resolved type, the implementation and all affected callers. Never
automatically refresh an expected inventory during a build.

## Transport validation

The following are separate forms of evidence.

| Check | Scope | Status |
|---|---|---|
| `//tls:tls` | Conditional adapter library proof | Passed (`bazel build`, rc 0) |
| `//tls:tls_test` | Offline adapter and C argument tests | Passed |
| `//tls/check:probe` | Conditional consumer verdict and linking | Passed with the one TLS axiom |
| `//demo/get:get` | Same conditional verdict inventory, `tests/demo-network.sh` | 2/2 passed at 2026-12-19 23:10 UTC, exit 0 with `merged=true\n` and `merged=false\n` respectively for awesome-rattle#8 and anthropics/rattle#14. Both passed again during the POST session. |
| `//demo/post:post` | Same conditional verdict inventory, `tests/post-network.sh` | 1/1 passed at 2026-12-20 00:17:20 UTC, exit 0 with exactly `echo=rattle-ok\n` (15 bytes). |
| `scripts/check-tls-axioms.sh` | Exact inventory and negative allowlist checks | Passed (5 inventories: probe, 2 TLS test harnesses, GET demo, POST demo; both negative checks) |
| `tests/tls-loopback.py` | Isolated C transport, SNI, closure and capacity behavior | 6/6 PASS |
| `tests/tls-network.sh` | Real linked consumer and public certificate fixtures | 5/5 PASS at 2026-12-19 17:52 UTC |

The demo scripts compare stdout byte for byte. The GET run used a
binary with SHA-256 `3f46c433…6b7e` (abbreviated). The POST binary had
SHA-256 `0da855be1f33376ce86f0962b27f60363f0a171d533c27d574d4634891a32484`.
The allowlist rejection checks use temporary copies of the probe and
smoke consumer. No demo source is changed by those checks.

The loopback test generates a private test CA and temporary server
certificates. It builds an isolated copy of the wrapper against the
same pinned BearSSL source. Those test credentials never enter the
production Bazel graph.

The public network test expects successful TLS and HTTP 200 from
`badssl.com`. It requires certificate-date rejection for
`expired.badssl.com`, hostname rejection for `wrong.host.badssl.com`,
and trust rejection for `self-signed.badssl.com` and
`untrusted-root.badssl.com`.

A generic network failure cannot satisfy an expected certificate
error. Public fixtures can change. Record the date, repository
revision, toolchain revision, executable digest, generated anchor
digest and observed result for every host.

Run the network test manually on a machine with outbound connectivity.
The FFI-free CI workflow does not run it.

Observed 2026-12-19 17:52 UTC on an x86-64 RunPod pod (consumer
SHA-256 `a9371a40365e915547f8a332b94fa7ca227e2aaa67cb52051824adff5ed4fec1`,
`anchors.h` SHA-256
`0e90427a39452b98cbad6dabd70c0126bdb44744b39a15cc424aa0e2d5795a65`):

```text
PASS badssl.com expected=0(clean-http-200) observed=0(clean-http-200)
PASS expired.badssl.com expected=11(certificate-dates) observed=11(certificate-dates)
PASS wrong.host.badssl.com expected=12(hostname) observed=12(hostname)
PASS self-signed.badssl.com expected=13(untrusted) observed=13(untrusted)
PASS untrusted-root.badssl.com expected=13(untrusted) observed=13(untrusted)
```

`https://valid.x1.test-certs.letsencrypt.org/` (Let's Encrypt's X1
test host) also exited 0.

After chunked decoding was added, the rebuilt consumer (SHA-256
`0596a6ec0938556607621640eac85f25c611f2a10a5ee57f0977600fc84e140b`)
gave the same five PASS lines at 2026-12-19 18:38 UTC, and its axiom
inventory was unchanged.

After the third anchor (USERTrust ECC) was added, `scripts/check-anchors.sh`
verified the downloads and the generated header (`TAs_NUM` 3, three CA
entries: one RSA, two P-384 EC; `anchors.h` SHA-256
`f3e56830b9017e90bee2639e8acaf7eb3f3681abf85e89ea6db1bdec98e886d4`).
The rebuilt consumer (SHA-256
`37a1c11d7f69edba10c8481c93e21b0032d1579612fcfe0e6a5871358835054b`)
gave the same five PASS lines at 2026-12-19 19:48 UTC, the loopback
test passed 6/6 and the three TLS inventories checked at that time
(the probe and both test harnesses) were unchanged. The same probe
then fetched
`https://api.github.com/repos/mikamika06/awesome-rattle/pulls/8` and
`https://api.github.com/repos/anthropics/rattle/pulls/14` with exit 68:
the TLS exchange, certificate chain and response framing were accepted,
and the HTTP status was not 200. The probe sends no `User-Agent`, which
the GitHub API requires; a separate `curl` with the intended headers got
200 with `Content-Length` framing for both URLs. The chain observed with
`openssl s_client` was `*.github.com` ← Sectigo DV E36 ← Sectigo Root
E46 ← USERTrust ECC.

A deliberate change to the trusted C code shows the boundary: passing
`NULL` instead of the host name to `br_ssl_client_reset` (which in
BearSSL disables both SNI and server-name checking) still built and
proved `//tls/check:probe` (rc 0), because no proof covers C. The
loopback test caught it on its first case: the server saw no server
name. Restoring the line brought the loopback test back to 6/6.

Passing the runtime tests supplies evidence about the tested
implementation and environment. It does not prove the C implementation,
certificate validation or TLS protocol.
