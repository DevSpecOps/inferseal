# InferSeal Roadmap to 1.5.0

> This is the detailed cumulative 1.x engineering plan. Product-level direction and post-2.0 horizons are governed by the [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md).

- Document ID: IG-ROADMAP-150
- Version: 1.0.0
- Status: OWNER-DIRECTED EXECUTION PLAN (2027-01-01)
- Baseline: `main` after Phase 12 merge `02c2ffc`
- Release target: `1.5.0`

This plan turns the accepted post-MVP candidates into five ordered engineering milestones. The minor numbers below are planning checkpoints, not independent PyPI releases: do not create or publish `1.1.0`, `1.2.0`, `1.3.0` or `1.4.0`. Keep the published package at `1.0.0` until the complete `1.5.0` release candidate is ready. This preserves one cumulative, auditable feature line and avoids publishing partially integrated transports or trust features.

## Non-negotiable constraints

1. Preserve every owner-ratified 1.x Python, CLI, dataclass, error, and existing `*.v1` schema contract. Add new public symbols and commands only; any new persisted/configuration format receives a new versioned schema and explicit reader/writer behavior. Do not mutate existing v1 schema semantics.
2. The default installation remains dependency-free (`project.dependencies = []`). A feature may declare a narrowly scoped optional extra only when its implementation genuinely requires a maintained external runtime (gRPC transport or cryptographic primitives). Optional extras must be separately pinned, hash-locked, security-audited and install-tested; no code path may import them unless the feature is explicitly selected. The package validator must distinguish unconditional dependencies from correctly marked optional-extra requirements.
3. Keep transport execution sequential, bounded, time-limited, no-retry and fail-closed. No implicit inference POSTs during discovery or preflight. Secrets and tensor payload values must not enter reports, logs, receipts or signatures as diagnostic text.
4. New profile selection must be deterministic and fully accounted for. A partial profile run cannot be described as full-suite coverage or produce a vacuous PASS.
5. The existing `v1.0.0` tag, GitHub Release and PyPI artefacts are immutable. No intermediate `1.1.0`–`1.4.0` release tags or uploads.
6. The eventual exact `v1.5.0` candidate is a designated one-time feature milestone. Before publication, add and review the narrow release-validator/workflow exception for exactly `v1.5.0`; require the full 25 mandatory OS/CPU/CPython release matrix in addition to the complete baseline, static/security, package, provenance and clean-install gates. Do not turn this into a general permission for arbitrary minor tags. Apple Silicon remains optional/non-blocking under ADR-0020 until its explicit re-entry conditions are fulfilled.
7. A forward-compatibility, standards, platform-lifecycle and security-advisory review is required immediately before the final 1.5.0 candidate/tag. Findings must be fixed or explicitly accepted with evidence; unavailable checks are never reported as PASS.

## Milestone map

| Phase | Planning checkpoint | Scope | Exit evidence |
|---|---:|---|---|
| 10 | 1.0.0 development line | N-way Runtime Parity Matrix | **Complete**; PR #17 merged as `c064fbb`; hosted baseline checks green. |
| 11 | 1.1.0 | Verification Profiles with honest budgets | **Complete**; PR #19 merged to `main` as `f853449`; hosted run `53130927698` passed all three mandatory baseline checks. Full local regression passed 355 tests / 559 subtests. |
| 12 | 1.2.0 | KServe V2 HTTP Binary Tensor Data Extension | **Complete; PR #20 merged to `main` as `02c2ffc`.** Hosted run `53142746096` passed all three mandatory baseline checks (Linux regression, static/security, build/metadata/clean-install). Local final regression: 387 tests / 612 subtests; independent-server interoperability remains a Phase 15 gate. |
| 13 | 1.3.0 | KServe V2 gRPC transport | Separate transport adapter using the published proto; optional `[grpc]` extra; parity of discovery/inference semantics with REST; TLS/deadline/status/no-retry tests. |
| 14 | 1.4.0 | Detached artifact signatures | DSSE envelopes and in-toto Statement payloads for receipts/capsules; optional `[signing]` extra; offline trust-key verification, multi-signature threshold and tamper tests. |
| 15 | 1.5.0 | End-to-end interoperability, evidence and release hardening | All features compose without weakening invariants; full compatibility/security review; exact 1.5.0 candidate and complete 25-job release matrix. |

## Phase 11 — Verification Profiles with Honest Budgets (1.1.0 checkpoint)

### Deliverables

- Add a new `inferseal.verification-profile.v1` format and immutable public profile/report models; do not extend the frozen `suite.v1` schema.
- Provide `smoke`, `standard` and `deep` built-ins. Reuse the already-supported suite `labels` field: `smoke` selects `smoke` cases, `standard` selects `smoke` and `standard` cases, and `deep` selects the complete suite. A selector matching zero cases is an explicit configuration error; never silently fall back to another profile.
- Permit explicit case-ID and label selection in a user profile. Preserve original suite order; no random or hidden sampling. Record total, eligible, selected and omitted case counts/IDs, selection reasons, profile identity and a deterministic input fingerprint.
- Enforce `max_cases`, total request and wall-clock budgets before/during execution. Account for target multiplicity (`compare` uses two endpoints; `parity` uses every configured endpoint). A duration stop records every unstarted case as NOT_RUN with a reason; it cannot be converted to PASS.
- Additive CLI/API integration for `test`, `compare`, `parity` and `gate`; retain current full-suite behavior when no profile is supplied. Existing policy requirements and exit-code semantics remain unchanged.
- Gate policy must be able to require an explicit minimum coverage floor; profile selection alone must never downgrade mandatory checks.

### Exit gate

- Deterministic-selection tests across input order, duplicate labels, case-ID/label intersections, empty selection and profile fingerprinting.
- Exact request-count tests for one, two and N targets; no request beyond budget; no inference POST after a failed preflight.
- Reports/receipts make selected versus omitted coverage explicit. Tests prove that partial coverage cannot masquerade as complete PASS.
- Full regression, static/security, schema, package and clean-install gates; docs and examples updated.

## Phase 12 — KServe V2 REST Binary Tensor Data (1.2.0 checkpoint)

**Status:** COMPLETE. PR #20 merged to `main` on 2027-01-01 as `02c2ffc82be0704d719471f1bcbb780ac047ab87`. Hosted CI run `53142746096` passed the three mandatory PR baseline jobs. Final local regression passed 387 tests / 612 subtests; focused binary suite passed 77 tests / 461 subtests. Strict static/security/schema, package/clean-install and both hash-mode dependency audits passed. The external-server interoperability test remains explicitly reserved for Phase 15; local HTTP-socket fixtures are not represented as an independent-server test.


### Deliverables

- Implement the official Binary Tensor Data Extension over the existing standard-library HTTP transport. Require explicit configuration/CLI opt-in; JSON remains the default and existing v1 target configuration semantics remain unchanged.
- Introduce `target.v2` with explicit binary opt-in rather than adding fields to `target.v1`. The legacy `load_target_config` remains v1-only; the additive transport-aware loader accepts v1 JSON or v2 binary.
- Parse and emit the JSON header plus contiguous binary tensor segments using `Inference-Header-Content-Length` and each tensor's `binary_data_size`. Validate header length, total body length, tensor ordering, exact byte counts, size limits, data types, element counts and response framing before interpreting tensor bytes.
- Encode/decode little-endian, row-major values with no padding or stride. Handle BYTES length prefixes according to the protocol. Do not guess missing/contradictory binary metadata.
- Introduce `suite.v2` for FP16 and canonical base64 BYTES test data, and `capsule.v2` when a suite actually requires v2. Keep every `suite.v1` and capsule-v1 reader/writer behavior unchanged; no implicit migration or in-place rewrite. Distinguish JSON-target and binary-target fingerprints without changing historical v1 target fingerprints.
- Initially support only the documented and tested KServe tensor types. Any unsupported type, malformed binary frame or inconsistent metadata yields an explicit ERROR and no fabricated comparison result.

### Exit gate

- Golden byte fixtures and local HTTP-socket tests for every supported REST datatype, zero-sized dimensions, FP16, BYTES, malformed lengths, truncation, surplus bytes, overflow and response-limit cases. Require and validate `Content-Type`, exact `Content-Length` and `Inference-Header-Content-Length`; reject FP16 carried as JSON output data. A separately implemented inference-server smoke is an explicit Phase 15 integration gate, not claimed by the local fixture suite.
- Local HTTP integration fixtures prove exact wire order and no POST retries/redirects. Compatible MLServer/Triton smoke test is recorded where available.
- JSON-only mode regression remains byte/behavior compatible; no changes to published v1 schema resources.

## Phase 13 — KServe V2 gRPC Transport (1.3.0 checkpoint)

### Deliverables

- Add a dedicated gRPC transport adapter implementing the official KServe/Open Inference Protocol service methods for server liveness/readiness/metadata, model readiness/metadata and unary model inference.
- Use the protocol's published `.proto` definitions and pin the upstream source revision used to generate client stubs. Do not hand-roll HTTP/2 or protobuf wire handling.
- Keep gRPC opt-in through an explicit `grpc` target-v2 transport and a narrowly scoped `inferseal[grpc]` optional extra. The base install and REST-only import path must not import or require `grpcio`/`protobuf`.
- Implement the protocol's raw-content representation for both `FP16` and `BF16`; the current gRPC proto explicitly requires those datatypes to use raw input/output contents. Do not infer this gRPC rule into the REST JSON datatype allowlist.
- Define clear TLS, CA trust and optional client-certificate handling; never put credential material in reports. Apply per-RPC deadlines, bounded message sizes, sequential calls and no automatic inference retries. Map gRPC status failures into existing PASS/FAIL/ERROR semantics without treating transport success as model correctness.
- Reuse the same domain tensor, contract, comparison, profile and report services as REST; transport-specific code must not fork outcome semantics.

### Exit gate

- Proto conformance snapshots, request/response field mapping and status-mapping tests.
- Recording fake-channel tests for deterministic RPC sequence, deadline, metadata, cancellation, malformed tensor payload and no retry.
- At least one real KServe-compatible gRPC server smoke test for discovery plus one inference case; explicit record of unsupported optional server features.
- Test clean base install (zero dependencies) and explicit `[grpc]` install on the declared CPython/platform matrix. Audit optional packages and lockfiles.

## Phase 14 — Detached Signatures for Evidence (1.4.0 checkpoint)

### Deliverables

- Define a DSSE v1 envelope carrying an in-toto Statement v1 whose subject is the exact SHA-256 digest and byte size of a receipt or capsule. Use artifact-specific, authenticated payload types. Sign the exact serialized payload bytes using DSSE Pre-Authentication Encoding; do not rely on reparsing/canonicalizing an envelope after signature verification.
- Add detached sign/verify commands and additive Python APIs. Keep signatures in separate files; never mutate existing receipts, capsules or their v1 schemas.
- Add an optional `inferseal[signing]` extra for a maintained cryptographic implementation. The base installation remains dependency-free; missing optional support produces a precise feature-extra installation error.
- Trust is explicit and offline: caller supplies trusted public keys and an accepted algorithm/key policy. `keyid` is only a lookup hint, never a trust decision. Support multiple signatures and a configurable threshold of distinct trusted keys; reject duplicate-key counting, invalid encodings, unsupported payload types, unknown algorithms, tampered subject digests and malformed envelopes.
- No automatic key discovery, cloud KMS, online transparency service, revocation oracle or claim of trusted time in this milestone. Private keys remain user-managed and are never written to reports/logs.

### Exit gate

- DSSE test vectors and independent interoperability verification; valid/invalid/tampered/unknown-key/wrong-type/multi-signature/threshold/bad-base64 tests.
- Verify exact artifact bytes and size before exposing the verified payload to application logic; tamper with one byte and require failure.
- Base install remains free of dependencies; `[signing]` install is pinned, hash-locked and security-audited on supported environments.

## Phase 15 — Integrated Interoperability and 1.5.0 Release Hardening

### Deliverables

- Exercise profiles, parity, gate, replay and signed evidence across JSON REST, binary REST and gRPC. Ensure the same domain-level result semantics and coverage ledger are retained across transports.
- Add end-to-end scenarios covering a partial smoke gate, a full deep gate, a multi-endpoint parity check, capsule replay and offline signature verification.
- Review resource limits, timeout propagation, TLS behavior, response/body parsing, redaction, archive handling, optional dependency import boundaries and deterministic report generation.
- Refresh documentation, migration/compatibility tables, support contract, API/CLI snapshots, schema catalogue and examples. Keep old v1 readers and the `1.0.0` baseline tests intact.
- Re-run the competition and threat-model reviews; complete the forward-compatibility and advisory review immediately before the release candidate.
- Keep generic HTTP adaptation and counterexample shrinking deferred unless a separate architecture review demonstrates a strict, auditable contract that does not weaken existing guarantees. They are not hidden prerequisites for 1.5.0.

### Exit gate

- Complete local full regression and feature-specific integration suites; strict Ruff/mypy/Bandit/compile/actionlint; all schemas and fixtures; dependency/lock hash audits; wheel/sdist, metadata, Twine, clean installs for base and each optional extra, CLI smoke and zero unconditional runtime dependencies.
- Review all 25 mandatory release configurations, run the exact candidate through the full matrix and require 25/25 PASS. Apple Silicon remains separately reported as optional/unverified unless its own lane actually passes.
- Resolve or explicitly accept each high/critical security finding; verify PyPI OIDC publisher identity/provenance on the exact final tag after separate release approval.
- Do not claim 1.5.0 is released until the GitHub Release, PyPI artifacts, hashes and attestations are independently verified.


## Upstream protocol and format references reviewed for this plan

- [KServe 0.21 Binary Tensor Data Extension](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol/binary-tensor-data-extension) — framing headers, `binary_data_size`, little-endian row-major tensor bytes and JSON/binary mixing.
- [Open Inference Protocol gRPC specification](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_grpc.md) — RPC surface, protobuf message fields, tensor representations and status semantics.
- [DSSE v1 protocol](https://github.com/secure-systems-lab/dsse/blob/master/protocol.md) — Pre-Authentication Encoding, authenticated payload type, key ID rules and multi-signature verification.
- [in-toto Attestation v1 envelope](https://github.com/in-toto/attestation/blob/main/spec/v1/envelope.md) — recommended authenticated envelope shape and multiple-signature requirements.

These documents are living upstream specifications. Re-check their current revisions, compatibility notes and security advisories during Phase 12–14 implementation and again in the Phase 15 Pre-RC review; the references are not a claim that the current project already implements those extensions.


The post-1.5.0 major-release direction is defined in [Roadmap to 2.0.0](ROADMAP_TO_2.0.0.md) and [ADR-0025](../adr/ADR-0025-roadmap-to-2.0.0.md).