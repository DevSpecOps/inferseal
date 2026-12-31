# InferSeal CLI Specification

Status: implemented commands are backed by the package's current `--help`; future capabilities remain explicitly outside this specification.

## Global commands

```text
inferseal --help
inferseal --version
```

All commands use stable exit codes: `0` success/PASS, `1` verification FAIL, `2` invalid arguments or configuration, `3` execution ERROR, `4` evidence/archive integrity failure, `5` unexpected internal error.

## Discovery

```text
inferseal discover --target target.json [--contract-out contract-draft.json]
```

Read-only KServe V2 discovery. Uses GET requests only. Optional draft contract output uses exclusive-create and does not issue inference POST requests.

## Contract lock

```text
inferseal contract freeze --target target.json --out contract.lock.json
inferseal contract diff --target target.json --lock contract.lock.json
```

`freeze` explicitly creates a reviewed lock and refuses overwrite. `diff` is read-only. Compatible/additive drift returns PASS, breaking drift returns FAIL, and unclassified identity drift returns ERROR.

## Golden testing

```text
inferseal test --target target.json --suite golden.jsonl
```

Runs test cases sequentially, validates inputs/responses against model metadata and compares optional expected outputs. A case without expected outputs performs response validation only and explicitly does not claim numeric comparison. Each inference POST is sent once with no automatic retry.

## Benchmark

```text
inferseal benchmark --target target.json --suite golden.jsonl [--case-id CASE_ID] [--requests 100] [--warmup 10] [--max-duration-seconds 300]
```

Runs one selected case (first suite case by default) sequentially. Warm-ups are excluded from samples. Reports client-observed end-to-end inference latency, min/max/mean/median and nearest-rank p95/p99, with a low-sample warning below 30 samples. It is not a distributed load generator and does not measure pure server-side compute time.

## Differential comparison

```text
inferseal compare --baseline-target baseline.json --candidate-target candidate.json --suite golden.jsonl [--atol 0] [--rtol 0] [--report comparison.json] [--max-mismatch-examples 10]
```

Discovers both endpoints and sends each case to baseline first, candidate second, with the same request ID and serialized input tensors. The report includes contract drift, model identity/version, response status, output structure and numeric differences. `--report` writes complete JSON evidence using exclusive-create semantics; `--max-mismatch-examples` limits terminal detail only and requires `--report`. Numeric comparison does not imply causal root-cause attribution.

## Policy gate

```text
inferseal gate --target target.json --policy policy.json [--suite golden.jsonl] [--contract-lock contract.lock.json] [--baseline-target baseline.json] [--skip-check CHECK_ID] [--benchmark-requests 100] [--benchmark-warmups 10] [--benchmark-max-duration-seconds 300] --report gate-receipt.json
```

Executes the policy's required checks in declared order and writes a versioned receipt for PASS, FAIL or ERROR. Every required check appears in the coverage ledger. Skipped/unsupported required checks cannot silently become PASS; policy controls each behavior as `ERROR` or `FAIL`, defaulting to `ERROR`. The receipt is self-hashed and records fingerprints of redacted input artifacts.

Supported check IDs: `endpoint.discovery`, `contract.lock`, `golden.suite`, `latency.benchmark`, `differential.comparison`.

## Offline receipt verification

```text
inferseal verify --receipt gate-receipt.json [--policy policy.json] [--target target.json] [--suite golden.jsonl] [--contract-lock contract.lock.json] [--baseline-target baseline.json]
```

Verifies receipt structure, coverage semantics, self-hash and any supplied original artifact fingerprints. It is offline and performs no endpoint/network requests. Verification PASS means integrity is valid; it does not change a receipt's recorded gate outcome and does not attest to model accuracy or correctness. SHA-256 is not a digital signature.

## Replay capsule export

```text
inferseal capsule export --suite golden.jsonl --case-id CASE_ID [--case-id CASE_ID ...] --policy policy.json --contract-lock contract.lock.json --out failure.iscapsule
```

Exports only explicitly selected golden cases, the validated policy and contract lock. The output path must use `.iscapsule`; an existing file is never overwritten. The archive has a deterministic four-member ZIP profile and contains no target configuration, credentials, environment-variable values or live HTTP traffic.

## Replay capsule verification

```text
inferseal capsule verify failure.iscapsule
```

Validates the archive profile, fixed member allowlist, canonical manifest/self-hash, member sizes/hashes and embedded strict configuration formats offline. It performs no network access and does not authenticate the capsule creator.

## Replay against an explicit target

```text
inferseal replay --capsule failure.iscapsule --target target.json [--report replay.json]
```

Uses only the separately supplied target. Discovery and contract lock diff occur before inference requests. Breaking or unclassified contract changes stop before POST; compatible/additive changes permit sequential golden replay. Each case POST is sent once without retry. A saved report uses exclusive-create semantics and omits raw tensor values.

## Output and safety guarantees

Human-readable help is available on every command. Reports use versioned JSON schemas. Machine output never relies on ANSI colour or decorative glyphs. Capsule ZIP contents are untrusted: the parser uses a fixed member allowlist, rejects path traversal/duplicates/symlinks/oversized members/hash mismatches and never extracts archive-controlled paths. Hashes provide content consistency, not creator authenticity.
