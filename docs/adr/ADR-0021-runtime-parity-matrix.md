# ADR-0021: N-way Runtime Parity Matrix from a Verified Replay Capsule

- Status: ACCEPTED; IMPLEMENTATION COMPLETE AND MERGED IN PR #17 (2027-01-01)
- Decision date: 2027-01-01
- Scope: additive 1.x capability; existing `compare` and `inferseal.comparison-report.v1` remain unchanged

## Context

InferSeal 1.0.0 can compare one baseline endpoint with one candidate endpoint. Teams also need to compare one approved set of golden requests across multiple serving runtimes, hardware targets or environments. Re-running `compare_suite` once per pair would send duplicate requests to each endpoint and could make the results inconsistent for stateful or time-varying servers. Replaying a portable capsule gives the matrix one immutable source for its contract, test cases and numeric tolerances.

## Decision

Add `compare_capsule_matrix(capsule_path, targets)` and the `inferseal parity` CLI command. The operation loads and fully verifies one `.iscapsule` offline, then accepts an insertion-ordered mapping of 2–8 unique target identifiers to explicit `TargetConfig` objects. CLI users provide each target separately as `--target NAME=PATH`; credentials and endpoint settings are never read from the capsule.

### Preflight and side-effect boundary

1. Validate matrix size, target identifiers, target types and the fixed request/result work budgets before network access.
2. Load and fully verify the capsule before network access. The capsule supplies only the explicit golden suite, contract lock and policy numeric tolerances; its authenticity is not implied by its self-hashes.
3. Run read-only KServe V2 discovery once for every target, sequentially in caller-specified order.
4. Compare every discovered model signature to the capsule's contract lock. Validate every capsule case input (and any supplied expected-output tensor metadata) against every target's live signature. All discoveries must PASS, every capsule-contract comparison must be neither BREAKING nor UNCLASSIFIED, and every case tensor must match each endpoint's metadata before any inference POST is sent. If any target/case fails this preflight, report target and case IDs only and send zero inference POST requests to all targets. If discovery does not produce a usable signature, its case-input preflight is recorded as `NOT_RUN`, never PASS.
5. Re-fetch model metadata with one read-only GET for every target whose discovery produced a usable signature. Compare each refreshed contract fingerprint with the discovery fingerprint. Any GET error or fingerprint change is a freshness ERROR and blocks all inference POSTs; still complete the metadata recheck for the other discovered targets. This detects changes observed between discovery and the refresh GET, narrowing the discovery-to-execution time-of-check/time-of-use window. It is not an atomic deployment snapshot or a server-side lock; a model may still change after its final GET, so pin `model_version` whenever a fixed served version is required.

### Inference and pairwise semantics

- Process golden cases in capsule order. For each case, send one explicit inference POST to each endpoint in target order, using the same case ID and identical input serialization. Validate each successful response against that endpoint's live output metadata and the selected output set before comparing it. An invalid response becomes an endpoint-local ERROR. Each POST is attempted once; inference POST redirects are never followed, no retries or concurrency are introduced. Discovery uses only the existing bounded same-origin GET redirect policy.
- Collect only the current case's responses in memory. After every target has had its one attempt for the case, compare every unordered target pair in deterministic combination order. Do not execute requests again for individual pairs.
- The first target in a pair is `left`; the second is `right`. Numeric relative tolerance is evaluated as `abs(right-left) <= atol + rtol*abs(left)`. This direction is recorded because the relative threshold is left-anchored. Pair ordering follows the mapping's insertion order and is part of the report semantics.
- A request or response-validation error affects only pairs containing that endpoint for the current case. Other successful endpoints are still compared. A failed endpoint must not prevent the one explicit attempt to other endpoints for that case.
- A pair's contract diff is reported directionally from left to right. Breaking drift is FAIL; unclassified drift is ERROR. Numeric, structure and non-numeric classifications reuse the existing Differential Failure Atlas rules. No causal root-cause, model-accuracy or universal-equivalence claim is made.

### Bounded work and evidence

- Maximum endpoints: 8.
- Maximum total inference POST attempts: 2,000 (`endpoint_count × capsule_case_count`).
- Maximum pairwise case-result records: 10,000 (`N×(N−1)/2 × capsule_case_count`).
- All limits are hard, deterministic preflight limits; exceeding one is a validation error before network access.
- Reports contain endpoint discovery metadata, server/runtime identity, per-endpoint capsule contract classification/fingerprint, case-input preflight outcomes and metadata freshness-check result/fingerprint, directional pairwise contract diffs and bounded tensor diagnostics. They do not contain raw input/output tensor values, credentials or arbitrary response bodies.
- The capsule's `atol`/`rtol` policy values are used, with existing per-case overrides preserved. Actual model name/version returned by each endpoint is recorded per case; pin `model_version` in target config when the same served version is required for parity. Other policy checks are not rerun: the feature is a cross-target golden-output parity operation, not a full policy gate or a signed/authenticated provenance claim.
- Write an optional report with the existing exclusive-create writer; never overwrite existing evidence.

## Consequences

- The new `inferseal.parity-matrix-report.v1` resource is additive; all existing v1 schema resources remain byte-identical.
- New Python exports and the `parity` CLI command are additive 1.x surface. Existing API/CLI behavior and `comparison-report.v1` are unchanged.
- Deterministic target order, case-input/expected-output validation, metadata freshness recheck, one-request-per-target/case behavior and all-target preflight are testable invariants.
- The feature is sequential and intentionally not a load generator. A matrix with many targets/cases can still take time; the hard request/result limits bound its scale.
- Future concurrency, per-target budgets, sampling profiles, signature authentication or additional protocols require separate decisions and must not weaken these invariants silently.


## Implementation closeout

Phase 10 was merged by PR #17 at `c064fbbf0064c39c7ed485eeefeca5cb58c14a4f`. Hosted run `53124516794` passed the required Linux regression, static/security and build/metadata/clean-install checks. The optional major matrix and Apple Silicon lane were skipped by design for this non-major PR.
