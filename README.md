# rattle-https

An experimental HTTPS client for [Rattle](https://github.com/anthropics/rattle),
Anthropic's verified Rust-like systems language.

## Status

Milestone 1 is in progress. No HTTPS implementation or parser proofs
have been completed yet.

## Plan

Rattle's standard library provides TCP and DNS but lacks TLS, HTTP and JSON.

- **Trusted transport.** Start with [BearSSL](https://bearssl.org/)
  behind a small C wrapper. Keep TLS state and I/O callbacks in C.
  The initial target is TLS 1.2 with certificate and hostname validation.
- **Verification goals.** Specify and prove a bounded subset of HTTPS
  URL parsing, GET request construction, HTTP/1.1 response parsing
  and JSON parsing in Rattle.

Foreign function contracts are axioms. A false axiom invalidates the
program's guarantees, including memory safety. With foreign code,
Rattle's proofs stop at its intermediate representation (MIR). The
backend theorem that carries them to machine code applies only to
programs without foreign code. The linked executable also depends on
trusted foreign code and build tools.

We plan to check the parser contracts in separate programs without FFI.

**Alternative considered.** Re-evaluate Rustls via `extern "Rust"` before
targeting general-purpose use, particularly for TLS 1.3 and opaque Rust types.

See Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c149/rattle/docs/THREAT_MODEL.md)
and [FFI documentation](https://github.com/anthropics/rattle/blob/3237c149/rattle/compiler/backend/abi/ffi/README.md).

## Milestones

1. Bootstrap Rattle and obtain a verdict for a C call with an explicit axiom.
2. Fetch a bounded response through BearSSL and test certificate failures.
3. Prove the URL, request and HTTP/1.1 response contracts, including
   Content-Length and chunked framing.
4. Specify and prove a bounded JSON parser.
5. Demonstrate a public API request and automate independent proof checks.

## Toolchain

The experimental [bootstrap script](scripts/bootstrap-toolchain-orbstack.sh)
targets a dedicated x86-64 Ubuntu 24.04 VM under OrbStack and Rosetta
on Apple Silicon. Run it with Bash as root inside the VM. It pins the
upstream Rattle revision and checksums the rustup and Bazelisk installers.

Upstream estimates four to six hours on 12 native cores with 32 GiB
of memory. Rosetta compatibility and build time remain unconfirmed.

The current VM runs Linux 7.2.12-orbstack. Rosetta executes AVX2
instructions despite `/proc/cpuinfo` omitting the AVX2 flag.
Compatibility with Rattle's full machine model, which assumes x86-64-v3
and Linux 6.18 behavior, remains unconfirmed.

A fresh bootstrap removes previous compiler stages. Do not run two
bootstraps in the same workspace.

## License

Copyright 2026 Shane Martin

Licensed under the [Apache License, Version 2.0](LICENSE).
