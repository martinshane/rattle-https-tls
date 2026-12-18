# rattle-https

Work in progress: an HTTPS client for [Rattle](https://github.com/anthropics/rattle), Anthropic's verified Rust-like language.

## Plan

Rattle's standard library has TCP but no TLS, JSON or HTTP. This project splits the problem the way Rattle itself does:

- **Trusted:** TLS via [BearSSL](https://bearssl.org/), called over Rattle's FFI. Foreign calls take their contracts as axioms, so this layer is stated, not proven.
- **Proven in Rattle:** URL parsing, request building, HTTP/1.1 response parsing (status line, headers, chunked bodies) and JSON.

## Milestones

1. Toolchain builds; a Rattle program calls a C function
2. HTTPS fetch through BearSSL (unproven)
3. Proven HTTP/1.1 response parser
4. Proven JSON parser
5. Demo: call a public API, proofs checked in CI

## Status

Milestone 1 in progress. `scripts/bootstrap-toolchain-orbstack.sh` builds the Rattle toolchain inside an x86-64 Ubuntu VM (OrbStack + Rosetta) on Apple Silicon.
