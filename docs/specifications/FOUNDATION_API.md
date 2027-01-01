# InferSeal Foundation API and Input Contracts

- Version: 0.1.0-draft
- Status: Historical Phase 1 implementation contract; stable 1.x public API is frozen in `API_SPECIFICATION.md`.

This document records the concrete package/domain contracts introduced in Phases 1–6. Implemented commands include `discover`, contract lock operations, golden testing, benchmarking, differential comparison, policy gate/receipt verification and replay capsule export/verification/replay.

## Runtime and package

- Distribution and import namespace: `inferseal`.
- Runtime floor: CPython 3.11+. The published 1.0.0 support range is CPython 3.11–3.15 (`>=3.11,<3.16`); the earlier 0.5.0 metadata remains historically `>=3.11`.
- Runtime dependencies: none; Standard Library only.
- Source layout: `src/inferseal/`.
- Entry point: `inferseal = inferseal.cli:main`.
- Read-only discovery: `inferseal discover --target target.json [--contract-out contract-draft.json]`.
- Discovery JSON report schema: `inferseal.discovery.v1` (`schemas/discovery.v1.schema.json`).
- Programmatic interface: `inferseal.public_api.discover_target`, `DiscoveryReport`, `build_contract_draft` and `write_contract_draft`.
- Discovery performs KServe V2 GET calls only; no inference POST or retry. It emits JSON with PASS/FAIL/ERROR and five required health/metadata checks.
- Typed-package marker: PEP 561 `py.typed` is included in the wheel.
- Historical first-public package version: `0.5.0`; the current stable package is `1.0.0`, released only after the dedicated exact-tag major-release gate passed.

## Target configuration (`inferseal.target.v1`)

A UTF-8 JSON object has required fields `schema_version`, `protocol`, `base_url` and `model_name`. The only initial protocol is `kserve-v2-rest`. Optional fields are `model_version`, `auth_env`, `ca_bundle`, `connect_timeout_seconds`, `read_timeout_seconds`, `max_request_bytes` and `max_response_bytes`.

Credentials are never stored as values. `auth_env` names the environment variable to resolve later. Unknown fields, duplicate JSON object keys, non-finite numbers, embedded URL credentials, URL query/fragment components and unsafe URL paths are rejected. HTTPS is required for remote targets; cleartext HTTP is accepted only for literal loopback targets and cannot be combined with credentials. Defaults are 5 seconds connect timeout, 30 seconds read timeout, 1 MiB request bytes and 8 MiB response bytes. Timeouts are capped at 300 seconds; byte limits are capped at 1 GiB.

## Policy (`inferseal.policy.v1`)

A UTF-8 JSON object has required fields `schema_version`, `policy_id` and non-empty `required_checks`. Check IDs are unique lowercase identifiers. Optional fields are `atol` and `rtol` (finite, non-negative numbers) and `minimum_benchmark_samples` (positive integer, default 30). Empty policies are invalid and cannot result in vacuous PASS.

## Golden suite (`inferseal.suite.v1`)

A UTF-8 JSONL file starts with exactly one header object containing `schema_version`. Each subsequent non-empty line is one test case with `case_id` and non-empty `inputs`; optional fields are `expected_outputs`, `atol`, `rtol` and `labels`. Each tensor has `name`, `datatype`, `shape` and `data`. Test-case order is preserved and IDs must be unique.

The loader rejects duplicate keys, non-finite numbers, unknown fields, malformed UTF-8, BOMs, invalid tensor shape/data counts, ragged nested arrays, duplicate tensor names and oversized input. Limits are 16 MiB per suite, 1 MiB per line and 10,000 test cases. The JSON Schema resource documents each JSONL line; stream-level rules are enforced by the loader.

## Domain outcomes

- Gate outcomes: `PASS`, `FAIL`, `ERROR`.
- Check states: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `NOT_RUN`.
- A required check omitted from results is counted as `NOT_RUN`.
- Empty required-check coverage and any required `ERROR`, `SKIPPED` or `NOT_RUN` state yield gate `ERROR`.
- A fully executed required set with at least one failure yields `FAIL`; only a fully executed all-pass required set yields `PASS`.

CLI exit codes follow `CLI_SPECIFICATION.md`: 0 through 5.

## Contract draft (`inferseal.contract-draft.v1`)

A discovery report records exactly five required health/metadata checks and their PASS/FAIL/ERROR coverage. It contains target identity, safe response metadata and the model signature where validated; it never includes authorization values or inference payloads. Its versioned schema is `discovery.v1.schema.json`.

A contract draft is generated only when explicitly requested with `discover --contract-out`. It contains the validated model signature, `DRAFT` state, generator metadata and a canonical SHA-256 fingerprint. It is created exclusively (never overwritten) with owner-only permissions where supported. It contains no expected outputs, golden vectors, credentials or inferred thresholds. Its JSON Schema is `contract-draft.v1.schema.json`.

## Contract lock (`inferseal.contract-lock.v1`)

`contract freeze --target target.json --out contract.lock.json` performs validated KServe V2 metadata/health discovery and explicitly creates an approved lock. The command refuses to overwrite an existing path. The lock includes model identity and input/output tensor metadata, with tensors sorted by name for canonical fingerprinting. Its SHA-256 fingerprint is verified on load. `contract diff --target target.json --lock contract.lock.json` is read-only. Adding an output is additive; adding an input, removing a tensor, changing datatype/rank/fixed dimension or narrowing a dynamic dimension is breaking; model identity/version/platform changes are unclassified. No command silently updates a lock.

## Golden inference execution

`test --target target.json --suite golden.jsonl` checks tensor names, datatypes, ranks, fixed/dynamic dimensions, element counts and value kinds before issuing requests. The initial JSON REST allowlist is BOOL, UINT8/16/32/64, INT8/16/32/64, FP32, FP64 and UTF-8 BYTES strings. FP16/BF16 and unlisted types return an explicit unsupported-capability error. Each case is executed sequentially in suite order; a POST is sent exactly once with no retry and no redirect following. Responses require model identity, matching request ID and typed output tensors. A case without expected outputs reports protocol-response validation only, not a value comparison. Numeric comparisons use `abs(actual - expected) <= atol + rtol * abs(expected)` with finite values and no boolean coercion.

## Canonical JSON

Schema IDs use stable URNs such as `urn:inferseal:schema:target:v1`, avoiding an unowned placeholder domain. Canonicalization ID: `inferseal.canonical-json.v1`. Object keys are sorted; separators are compact; UTF-8 is used; NaN/Infinity and non-string object keys are rejected. Arrays retain order. SHA-256 helpers return lowercase hexadecimal digests. These hashes are integrity fingerprints, not digital signatures or proof of author identity.


## Replay capsule v1

The `.iscapsule` archive is a deterministic ZIP_STORED container with exactly `contract.lock.json`, `manifest.json`, `policy.json` and `suite.jsonl`. Member order, timestamp and permissions are fixed. The manifest contains the canonical case order, policy/contract identities, member lengths and SHA-256 values plus its own hash. Verification checks the complete ZIP structure and all embedded documents offline without extracting untrusted member paths. Replay is performed only against a caller-supplied target after discovery and contract compatibility checks. Capsule target/credential information is not stored.


## Phase 11 additive verification profile API

The foundation API described above is the historical MVP surface. Phase 11 adds an independent profile service without changing the frozen golden-suite, comparison, parity or gate entry-point signatures. The aggregate public API adds `VerificationProfile`, selection/report value objects, `load_verification_profile`, `select_profile_cases`, `run_profiled_golden_suite`, `compare_profiled_suite`, `compare_profiled_capsule_matrix` and `run_profiled_gate`. The report is `inferseal.profiled-execution-report.v1`; profile input is `inferseal.verification-profile.v1`. See [Verification Profiles](VERIFICATION_PROFILES.md) and [API Specification](API_SPECIFICATION.md). These development-only additions are not included in the published 1.0.0 wheel.
