# Rattle HTTPS & TLS

**HTTPS and TLS for [Rattle](https://github.com/anthropics/rattle), Anthropic's verified programming language.**
The goal is to make HTTPS requests from Rattle programs, with formally verified HTTP/1.1 and JSON parsing and TLS handled by [BearSSL](https://bearssl.org/).

> **Status: early work in progress.** The HTTPS client and parser proofs are not yet implemented. Rattle itself is an unaudited research preview. See [Milestones](#milestones) for progress.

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
| URL parsing, GET and POST request construction (validated headers, bounded POST bodies) | Planned: proven in Rattle |
| HTTP/1.1 response parsing (status line, headers, Content-Length, chunked bodies) | Planned: proven in Rattle |
| JSON parsing | Planned: proven in Rattle |
| TLS 1.2, certificate and hostname validation | Trusted BearSSL implementation and configuration |
| Socket I/O and TLS integration | Trusted C wrapper |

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

## Milestones

1. Bootstrap Rattle and obtain a verdict for a C call with an explicit axiom. *(in progress)*
2. Fetch a bounded response through BearSSL and test certificate failures.
3. Prove the URL, request and HTTP/1.1 response contracts, including
   Content-Length and chunked response framing. Support GET and POST with
   validated caller-supplied headers and bounded POST bodies. Reject header
   injection and caller overrides of Host, Content-Length and Transfer-Encoding.
4. Specify and prove a bounded JSON parser.
5. Demonstrate a public API request and automate independent proof checks.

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

The current VM runs Linux 7.2.12-orbstack. Rosetta executes AVX2
instructions despite `/proc/cpuinfo` omitting the AVX2 flag.
Compatibility with Rattle's full machine model, which assumes x86-64-v3
and Linux 6.18 behavior, remains unconfirmed.

A fresh bootstrap removes previous compiler stages. Do not run two
bootstraps in the same workspace.

## License

Copyright 2026 Shane Martin

Licensed under the [Apache License, Version 2.0](LICENSE).

This is an independent project and is not affiliated with or endorsed by Anthropic.
