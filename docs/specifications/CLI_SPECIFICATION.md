# InferSeal CLI Specification

- Owner ratification date: 2027-01-01
- Release status: `1.0.0` published 2027-01-01

Status: 1.0.0 COMMAND CONTRACT FROZEN. Phase 11 profile options below are additive development-only extensions and are not included in the published PyPI 1.0.0 wheel. The exact command paths, aliases, option names/defaults, format choices and exit-code semantics are snapshot-tested by `tests/test_public_contract.py`; argparse help whitespace/layout is not frozen.

## Global commands

```text
inferseal --help
inferseal --version
```

Every leaf command defaults to human-readable terminal output. Add `--format json` to request the versioned machine-readable result. In JSON mode, errors are emitted to stderr using `inferseal.cli-error.v1` with a stable category and exit code. The top-level `--help` and `--version` flags are argparse-managed and retain their standard text output.

All commands use stable exit codes: `0` success/PASS, `1` verification FAIL, `2` invalid arguments or configuration, `3` execution ERROR, `4` evidence/archive integrity failure, `5` unexpected internal error.

## Discovery

```text
inferseal discover --target target.json [--contract-out contract-draft.json] [--format human|json]
inferseal inspect --target target.json [--contract-out contract-draft.json] [--format human|json]
```

Read-only KServe V2 discovery. Uses GET requests only. `inspect` is an alias of `discover` and accepts the same options, including `--contract-out`. Optional draft contract output uses exclusive-create and does not issue inference POST requests. Human output lists each check and coverage; JSON emits the full versioned discovery report.

## Contract lock

```text
inferseal contract freeze --target target.json --out contract.lock.json [--format human|json]
inferseal contract diff --target target.json --lock contract.lock.json [--format human|json]
```

`freeze` explicitly creates a reviewed lock and refuses overwrite. `diff` is read-only. Compatible/additive drift returns PASS, breaking drift returns FAIL, and unclassified identity drift returns ERROR.

## Golden testing

```text
inferseal test --target target.json --suite golden.jsonl [--profile smoke|standard|deep|profile.json] [--report result.json] [--format human|json]
```

Without `--profile`, runs the complete test suite exactly as in the published 1.0.0 CLI contract. Phase 11 adds optional `--profile` selection and an optional exclusive-create `--report`. Built-ins are `smoke` (label `smoke`), `standard` (labels `smoke` or `standard`) and `deep` (all cases); a path may name a strict `inferseal.verification-profile.v1` JSON file. It validates inputs/responses against model metadata and compares optional expected outputs. A case without expected outputs performs response validation only and explicitly does not claim numeric comparison. Each inference POST is sent once with no automatic retry. A profile report records selected and omitted cases, reasons, coverage, profile fingerprint and request/time budget. A complete selected subset may PASS only for that explicit scope; the report never presents it as full-suite coverage when cases were omitted. Budget-limited execution, deadline overrun or selected cases left `NOT_RUN` cannot produce PASS.

## Benchmark

```text
inferseal benchmark --target target.json --suite golden.jsonl [--case-id CASE_ID] [--requests 100] [--warmup 10] [--max-duration-seconds 300] [--format human|json]
```

Runs one selected case (first suite case by default) sequentially. Warm-ups are excluded from samples. Reports client-observed end-to-end inference latency, min/max/mean/median and nearest-rank p95/p99, with a low-sample warning below 30 samples. It is not a distributed load generator and does not measure pure server-side compute time.

## Differential comparison

```text
inferseal compare --baseline-target baseline.json --candidate-target candidate.json --suite golden.jsonl [--atol 0] [--rtol 0] [--profile smoke|standard|deep|profile.json] [--report comparison.json] [--max-mismatch-examples 10] [--format human|json]
```

With no `--profile`, runs all cases as before. Optional `--profile` applies the same deterministic selection rules and counts two inference request attempts per selected case (baseline and candidate). The saved/stdout JSON document becomes `inferseal.profiled-execution-report.v1` and embeds the unchanged `inferseal.comparison-report.v1`. `--max-mismatch-examples` is not accepted with `--profile`; the profile JSON evidence preserves full details. Discovers both endpoints and sends each selected case to baseline first, candidate second, with the same request ID and serialized input tensors. The report includes contract drift, model identity/version, response status, output structure and numeric differences. `--report` writes complete JSON evidence using exclusive-create semantics; `--max-mismatch-examples` limits terminal detail only and requires `--report`. Numeric comparison does not imply causal root-cause attribution.



## N-way Runtime Parity — Phase 10 main development extension

This command is present on the Phase 10 development branch and is **not included in the published PyPI `1.0.0` package**. It is an additive 1.x capability; all existing 1.0.0 command paths and semantics remain unchanged.

```text
inferseal parity --capsule verified.iscapsule --target cpu=cpu-target.json --target cuda=cuda-target.json [--target NAME=PATH ...] [--profile smoke|standard|deep|profile.json] [--report parity-report.json] [--format human|json]
```

Provide 2–8 unique named target configurations. The capsule is loaded and fully verified offline; target configuration and credentials are supplied separately and are never read from the archive. Every target is discovered in caller order, its signature is compared with the capsule contract, and every case input/expected-output tensor is validated against that signature. The command then re-fetches metadata from every discovery-eligible target and confirms that the contract fingerprint has not changed. If any target fails discovery, contract, case-input or metadata-freshness preflight, the command sends **zero** inference POST requests to all targets and reports target/case IDs or diagnostic codes for the failed preflight.

An optional `--profile` selects a deterministic subset from the verified capsule. Its request budget is multiplied by the number of named targets (2–8). The output becomes `inferseal.profiled-execution-report.v1` with the original capsule digest, selected/omitted case ledger and the unchanged nested parity matrix report. Time budget checks apply between cases; preflight and an active network operation complete under configured endpoint timeouts. Any resulting time overrun or unstarted selected case yields top-level ERROR, never PASS. A complete selected subset may PASS only for its explicit profile scope; omitted cases remain visible and the report does not call it full-suite coverage. Without `--profile`, the current parity command behavior is unchanged.

After successful preflight, cases run in capsule order and targets in insertion order. Each endpoint receives exactly one explicit POST per case, with identical request IDs and input serialization; no concurrency or automatic retry is used. Responses are validated against the refreshed endpoint metadata, then compared across every unordered pair in memory. Pair order is deterministic; the left endpoint is the reference side for relative tolerance. Endpoint-specific request errors affect only pairs containing that endpoint for the case; the other endpoint requests are still attempted once.

Hard bounds: at most 8 targets, 2,000 inference POST attempts and 10,000 pair-case comparison records. Exceeding a bound is rejected before network access. Reports include endpoint metadata, fingerprints, pairwise diffs and bounded numeric diagnostics, but no raw tensor values or credential values. This command is a golden-output parity check, not a full policy gate, traffic replay, load test, model-accuracy claim or causal root-cause analysis. Optional `--report` output uses exclusive-create semantics and refuses to overwrite an existing file.

## Policy gate

```text
inferseal gate --target target.json --policy policy.json [--suite golden.jsonl] [--contract-lock contract.lock.json] [--baseline-target baseline.json] [--skip-check CHECK_ID] [--benchmark-requests 100] [--benchmark-warmups 10] [--benchmark-max-duration-seconds 300] [--profile smoke|standard|deep|profile.json] --report gate-receipt.json [--format human|json]
```

Without `--profile`, executes the policy's required checks in declared order and writes the unchanged `inferseal.gate-receipt.v1` for PASS, FAIL or ERROR. With `--profile`, `--suite` is required and the policy must require `golden.suite` or `differential.comparison`. The deterministic selected cases are shared by these policy checks; the request multiplier is 1 for golden suite plus 2 for differential comparison when required. `max_requests` covers only those selected-case inference attempts; benchmark samples retain their separate request budget. The profile wall-clock budget is best-effort at policy-check/case boundaries; an active request completes under endpoint timeout and any overrun becomes ERROR. The required `--report` then stores `inferseal.profiled-execution-report.v1`, embedding the original gate receipt without changing its schema. Gate profile mode reports exact selected, omitted and NOT_RUN coverage; partial execution never passes. Every required check appears in the coverage ledger. Skipped/unsupported required checks cannot silently become PASS; policy controls each behavior as `ERROR` or `FAIL`, defaulting to `ERROR`. The receipt is self-hashed and records fingerprints of redacted input artifacts.

Supported check IDs: `endpoint.discovery`, `contract.lock`, `golden.suite`, `latency.benchmark`, `differential.comparison`.

## Offline receipt verification

```text
inferseal verify --receipt gate-receipt.json [--policy policy.json] [--target target.json] [--suite golden.jsonl] [--contract-lock contract.lock.json] [--baseline-target baseline.json] [--format human|json]
```

Verifies receipt structure, coverage semantics, self-hash and any supplied original artifact fingerprints. It is offline and performs no endpoint/network requests. Verification PASS means integrity is valid; it does not change a receipt's recorded gate outcome and does not attest to model accuracy or correctness. SHA-256 is not a digital signature.

## Replay capsule export

```text
inferseal capsule export --suite golden.jsonl --case-id CASE_ID [--case-id CASE_ID ...] --policy policy.json --contract-lock contract.lock.json --out failure.iscapsule [--format human|json]
```

Exports only explicitly selected golden cases, the validated policy and contract lock. The output path must use `.iscapsule`; an existing file is never overwritten. The archive has a deterministic four-member ZIP profile and contains no target configuration, credentials, environment-variable values or live HTTP traffic.

## Replay capsule verification

```text
inferseal capsule verify failure.iscapsule [--format human|json]
```

Validates the archive profile, fixed member allowlist, canonical manifest/self-hash, member sizes/hashes and embedded strict configuration formats offline. It performs no network access and does not authenticate the capsule creator.

## Replay against an explicit target

```text
inferseal replay --capsule failure.iscapsule --target target.json [--report replay.json] [--format human|json]
```

Uses only the separately supplied target. Discovery and contract lock diff occur before inference requests. Breaking or unclassified contract changes stop before POST; compatible/additive changes permit sequential golden replay. Each case POST is sent once without retry. A saved report uses exclusive-create semantics and omits raw tensor values.

## Versioned command result documents

| Command | Successful JSON document schema |
|---|---|
| `discover`, `inspect` | `inferseal.discovery.v1` |
| `contract freeze` | `inferseal.contract-freeze-result.v1` |
| `contract diff` | `inferseal.contract-diff.v1` |
| `test` | `inferseal.golden-test-report.v1` |
| `benchmark` | `inferseal.benchmark-report.v1` |
| `compare` | `inferseal.comparison-report.v1` |
| `gate` | `inferseal.gate-command-result.v1`; persisted receipt is `inferseal.gate-receipt.v1` |
| `verify` | `inferseal.receipt-verification.v1` |
| `capsule export` | `inferseal.capsule-export-result.v1` |
| `capsule verify` | `inferseal.capsule-verification.v1` |
| `replay` | `inferseal.capsule-replay-report.v1` |
| `parity` (Phase 10 main only) | `inferseal.parity-matrix-report.v1` |
| `test`, `compare`, `parity`, `gate` with `--profile` (Phase 11 main only) | `inferseal.profiled-execution-report.v1` |
| Errors in JSON mode | `inferseal.cli-error.v1` on stderr |

The published 1.0.0 package contains the 19 schemas listed in its release catalogue. The Phase 10 development branch adds the parity command and its twentieth result schema. Phase 11 adds two profile schemas and optional profile-aware execution; these development additions are not included in PyPI 1.0.0. All schemas are Draft 2020-12 resources and are listed in [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md).

## Output and safety guarantees

Human-readable help is available on every command. Reports use versioned JSON schemas. Machine output never relies on ANSI colour or decorative glyphs. Capsule ZIP contents are untrusted: the parser uses a fixed member allowlist, rejects path traversal/duplicates/symlinks/oversized members/hash mismatches and never extracts archive-controlled paths. Hashes provide content consistency, not creator authenticity.

Human mode prints the command outcome and the most useful bounded summary (including every gate check disposition). JSON mode writes the command's full versioned document to stdout; machine-readable errors use the CLI error schema on stderr. If `--report` is supplied for comparison, gate or replay, the complete report is persisted with exclusive-create semantics independently of terminal presentation. Argument-parser failures are converted to the same JSON error envelope when `--format json` appears on the command line; top-level `--help`/`--version` keep standard argparse output.


## Phase 12 binary target support (development-only)

The existing target-v1 JSON configuration remains the default. The profile-aware transport loader also accepts an explicit `inferseal.target.v2` document containing `tensor_data_format: "binary"`; the same `--target`/`--baseline-target`/`--candidate-target` flags are used. Target v2 does not create a new command and does not change the default content type. Supply a suite-v2 JSONL file for FP16 or raw BYTES values. The binary path sends KServe V2 REST octet-stream framing; a target-v1 plus binary-only tensor is rejected before inference. See [BINARY_TENSOR_REST.md](BINARY_TENSOR_REST.md).


## Phase 13 transport target loading (additive)

CLI commands that accept a target path use the transport-aware loader: existing `target.v1` REST JSON and `target.v2` REST binary remain unchanged, while `target.v3` explicitly selects the KServe V2 gRPC adapter. The command surface and exit-code contract do not change. The gRPC optional extra must be installed before a gRPC target is executed; an absent extra produces a safe capability diagnostic rather than a fallback to REST.


## Phase 14 detached signature commands (additive)

- `inferseal sign --artifact PATH --artifact-kind gate-receipt|capsule --private-key PEM [--private-key PEM ...] --out SIDECAR.dsse.json [--password-env ENV]` creates a detached DSSE/in-toto envelope. Existing sidecars are never overwritten.
- `inferseal verify-signature --artifact PATH --artifact-kind gate-receipt|capsule --signature SIDECAR.dsse.json --trust-policy TRUST.json` verifies exact artifact bytes and an explicit offline threshold policy without contacting any external service.
- `--password-env` names the environment variable holding a PEM passphrase; literal passphrases are not accepted as CLI arguments.
- Both commands support `--format human|json`; secret values, private key bytes and artifact payload data are never emitted. A missing optional extra produces an install-extra diagnostic. Existing `verify`, gate and capsule command behavior remains unchanged.
