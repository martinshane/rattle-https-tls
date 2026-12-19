# Trust boundary

This project separates proved Rattle code from explicitly named
foreign assumptions.

## Current status

The URL parser is FFI-free.

The FFI smoke test exercises the external-module C linking path.
On 2026-12-19 it compiled, linked and ran on x86-64 (upstream
`3237c149`, `--define=checked=off`). The consumer `//ffi_smoke/check:smoke`
and both test harnesses produced a conditional verdict whose axiom file
is byte-identical to `ffi_smoke/expected.verdict.axioms`: exactly one
axiom, `ffi_smoke::ffi::smoke_exchange`. Removing the `axioms`
attribute, or naming a different function, makes the build fail
(`scripts/check-axiom-rejection.sh`).

BearSSL, sockets, certificate validation and HTTPS transport are
outside the scope of this smoke test.

## Upstream baseline

- Rattle revision `3237c1496bb7566637d2bacf51c67d8c984d4e56`
- Bazel `9.3.1`
- Rust `nightly/2026-08-15` for foreign linking
- Compiler SHA-256
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`

The external toolchain archives and their hashes are specified in
`MODULE.bazel`.

## Foreign axiom inventory

| Axiom | C symbol | Implementation | Purpose |
|---|---|---|---|
| `ffi_smoke::ffi::smoke_exchange` | `smoke_exchange` | `ffi_smoke/smoke.c` | Exercise the C ABI and bounded output adapter |

The declaration is in `ffi_smoke/src/ffi.rt`.

### Preconditions

The caller supplies a valid shared input slice, a valid exclusive
initialized output slice and a 16-bit port.

The input length is between 1 and 253 bytes. The port is nonzero.

### Assumptions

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

### Conditional theorem

A successful conditional verdict establishes the program's MIR
contract under its listed assumptions.

The executable additionally relies on the backend, generated
adapters and shims, foreign code, hosted runtime, linker, libc,
loader and other code in the linked image.

A false foreign assumption invalidates the conditional guarantee,
including its memory-safety guarantee.

See the upstream [threat model](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL_DETAILS.md#with-foreign-code)
and [foreign ABI documentation](https://github.com/anthropics/rattle/blob/3237c149/rattle/compiler/backend/abi/ffi/README.md).

## Inventory verification

The expected complete verdict text is stored in
`ffi_smoke/expected.verdict.axioms`.

After building the consumer and both test harnesses, run
`bash scripts/check-axioms.sh`.

The checker requires the exact function allowlist and compares the
complete emitted text for each executable. Missing, empty or changed
files fail the check.

Any change to the inventory requires review of the declaration,
the resolved type, the implementation and all affected callers.
Never automatically refresh the expected file during a build.

Run `bash scripts/check-axiom-rejection.sh` to exercise the missing
and incorrect allowlist cases.

## Planned TLS boundary

The production transport will have its own reviewed inventory,
headed by `tls::ffi::https_exchange`.

The smoke function is a development dependency. The production demo
must have no dependency on it.

Before declaring the transport complete, record the BearSSL source
and digest, the trust-anchor sources and digests, the C wrapper,
its complete contract, resource limits, error policy and certificate
validation tests.
