# InferSeal N-way Runtime Parity Matrix

- Status: IMPLEMENTED ON PHASE 10 DEVELOPMENT LINE; LOCAL GATES PASS (314 TESTS / 449 SUBTESTS); HOSTED PR VALIDATION PENDING
- Public command: `inferseal parity` (not included in published PyPI `1.0.0`)
- Python API: `inferseal.public_api.compare_capsule_matrix`
- Report schema: `inferseal.parity-matrix-report.v1` (development-only twentieth resource)
- Decision: [ADR-0021](../adr/ADR-0021-runtime-parity-matrix.md)

## Purpose

Compare one reviewed golden suite across multiple inference runtimes, hardware targets or environments. A verified `.iscapsule` supplies the test cases, contract lock and numeric tolerances. Target endpoints and credentials are supplied separately.

## Invocation

```console
inferseal parity --capsule release.iscapsule \
  --target cpu=cpu-target.json \
  --target cuda=cuda-target.json \
  --target onnx=onnx-target.json \
  --report parity-report.json --format json
```

The operation accepts 2–8 unique endpoint identifiers. The order of repeated `--target` arguments defines the request order and pairwise orientation. The first target of each pair is the left/reference endpoint. Relative tolerance is evaluated left-to-right as `abs(right-left) <= atol + rtol*abs(left)`; this directional reference is recorded in the report.

## Execution contract

1. Validate names, target count, capsule format and deterministic work budgets before any inference request.
2. Fully verify the capsule offline. Its self-hashes establish internal integrity, not creator authenticity. The archive is never treated as a target/credential configuration source.
3. Run read-only discovery sequentially against every target, compare each signature to the capsule contract, and validate every capsule input (and any expected-output tensor metadata) against each target signature. **No inference POST is sent unless every discovery, capsule-contract comparison and case-input validation passes** (compatible/additive contract and valid tensors). A single failed/error preflight prevents all POSTs. Case-input preflight is explicitly `NOT_RUN` (not PASS) for a target whose discovery did not yield a usable signature.
4. Re-fetch model metadata using a read-only GET for every target with successful discovery, then compare the refreshed normalized contract signature fingerprint with the discovery fingerprint. A metadata GET failure or any signature change blocks all POSTs; remaining eligible targets are still rechecked. This detects changes observed between discovery and the refresh GET, narrowing the time-of-check/time-of-use window. It does not provide an atomic deployment snapshot or server-side lock; a model may still change after its last GET. Pin `model_version` when the test requires a fixed served version.
5. Process cases in capsule order. Send one explicit POST per target per case, in target insertion order, with the same request ID and identical input serialization. Validate each successful inference response against that endpoint's live output metadata and the selected output names. Malformed responses are endpoint-local ERROR results. Do not retry, follow inference POST redirects or parallelize.
6. Retain the current case's responses in memory and then compare every unordered target pair. Never rerun inference for a pair. A request failure affects only pairs containing the failed endpoint for that case; other endpoints still receive their one attempt.
7. Write only metadata, fingerprints, dispositions, bounded differences and aggregate counts. No raw inputs, raw outputs, credential values or arbitrary response bodies are emitted. An optional report is created exclusively and never overwrites an existing file.

## Hard limits

| Limit | Value |
|---|---:|
| Named targets | 2–8 |
| Total inference POST attempts | 2,000 |
| Pair-case comparison records | 10,000 |
| Concurrency | 1 (sequential) |

The budgets are checked before network access. A request-count bound is `target_count × case_count`; a pair-case bound is `N × (N−1) / 2 × case_count`.

## Outcome semantics and limits

- Target preflight: FAIL for breaking contract drift or discovery FAIL; ERROR for discovery errors, unclassified identity drift, invalid case/expected-output tensors or failed metadata freshness checks. Any non-PASS target blocks every inference POST. Case-input/metadata freshness checks on an endpoint with failed discovery are `NOT_RUN`, never PASS.
- Pairwise contract: directional left-to-right. Breaking drift is FAIL; unclassified drift is ERROR.
- Pairwise golden outputs: reuses Differential Failure Atlas structure/numeric rules. Response validation occurs before pair comparison; a response with wrong names, datatype, rank or fixed shape is an endpoint-local ERROR. Numeric divergence and output-structure changes between valid responses are FAIL; request/transport failures and unclassified responses are ERROR; identical or within-tolerance outputs PASS.
- Overall matrix outcome is ERROR if any preflight or pair contains an ERROR; otherwise FAIL if any preflight or pair fails; otherwise PASS.
- This is not a full policy gate, a load/throughput benchmark, a claim of model accuracy/correctness, a proof of causal root cause, or an authentication of the capsule creator. Actual model name/version returned by each endpoint is recorded per case; pin `model_version` in each target configuration when the same served model version is a test requirement. The report explicitly states that no atomic deployment snapshot is provided.

## Release boundary

PyPI `inferseal==1.0.0` and tag `v1.0.0` are immutable and contain 19 schemas and the original 1.0.0 CLI/API. Phase 10 source changes are additive to the 1.x development line and must be released only in a future eligible release after local/hosted validation.
