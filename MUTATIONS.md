# Mutation checks

These checks deliberately change implementation behavior and verify
that the applicable proof rejects the change.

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
