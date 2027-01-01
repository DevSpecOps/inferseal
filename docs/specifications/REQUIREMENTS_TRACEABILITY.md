# InferSeal Requirements Traceability Matrix

> This matrix traces the legacy 1.x requirement IDs to implementation and tests. The new product-horizon IDs and future 2.0+ traceability are maintained in [the next-generation matrix](../requirements/REQUIREMENTS_TRACEABILITY.md).

- Document ID: IG-TRACE-001
- Version: 0.1.0-draft
- Status: DRAFT

This matrix connects legacy 1.x requirements to implementation areas and the tests required to accept them. Phases 11–13 are merged and their local/hosted acceptance evidence is recorded below. Phase 14 implementation is present locally on `feature/phase-14-detached-signatures`; hosted signing-matrix acceptance is pending. Phase 13's independent server smoke and hosted 20-cell optional gRPC matrix both passed (PR #22, run `53181027096`).

| Requirement IDs | Implementation area | Required test evidence |
|---|---|---|
| FR-001–FR-009 | `transport/http_client.py`, `configuration/target.py`, `application/discovery.py`, `evidence/input_fingerprints.py` | URL/config validation, TLS, redirects, limits, secret redaction, request recording and safe input fingerprints |
| FR-010–FR-015 | `protocols/kserve_v2_rest.py`, `application/discovery.py` | KServe V2 health/metadata contract fixtures, invalid response/error classification |
| FR-016–FR-021 | `domain/model_signature.py`, `application/contract_lock.py`, `evidence/canonical_json.py` | Fingerprint golden files, dynamic dimensions, semantic diff and read-only tests |
| FR-022–FR-032 | `configuration/suite_loader.py`, `domain/test_cases.py`, `domain/tensors.py`, `application/golden_testing.py` | Bounded JSONL reading, schema, tensor shape/count/datatype, tolerance boundaries, suite order, no retry |
| FR-033–FR-038 | `application/comparison.py`, `application/benchmarking.py` | Baseline/candidate integration, tensor diff atlas, bounded details, deterministic statistics, no causal wording |
| FR-039–FR-044 | `application/benchmarking.py` | Warm-up, monotonic clock, known-sample percentile tests, budget limits, sequential behavior |
| FR-045–FR-050 | `domain/policy.py`, `application/gate.py`, `cli.py` | Policy validation, truth table, no vacuous PASS, stable CLI exit codes |
| FR-051–FR-056 | `application/gate.py`, `evidence/receipt_verifier.py`, `evidence/report_writer.py` | JSON schema, coverage arithmetic, hash consistency, offline verification, privacy checks |
| FR-057–FR-061 | `evidence/capsule.py`, `application/replay.py` | Deterministic four-member ZIP, canonical manifest/self-hash, round trip, traversal/absolute/duplicate/symlink/oversize/unsupported-version/hash rejection, offline verify, contract-gated replay |
| FR-062–FR-065 | `cli.py`, `public_api.py`, `schemas/cli-error.v1.schema.json` | CLI command and alias tests, human/JSON parity, stable machine error envelope, typed API and CI suitability |
| FR-066, FR-071–FR-077 | `application/parity.py`, `cli.py`, `public_api.py`, `schemas/parity-matrix-report.v1.schema.json` | Verified capsule preflight, zero-POST-on-any-preflight-failure, exactly one POST per endpoint/case, deterministic all-pairs rows, left-anchored tolerance, work bounds, error isolation, response metadata validation, best-effort discovery-to-inference metadata freshness (not an atomic lock), payload/credential redaction; `tests/test_parity_matrix.py` |
| FR-067, FR-078–FR-084 | `domain/verification_profile.py`, `configuration/profile_loader.py`, `application/profile_selection.py`, `application/profiled_execution.py`, `application/profiled_runs.py`, `application/golden_testing.py`, `application/comparison.py`, `application/parity.py`, `application/gate.py`, `cli.py`, `public_api.py`, `schemas/verification-profile.v1.schema.json`, `schemas/profiled-execution-report.v1.schema.json` | Strict input and output schemas; selector union/exclusion/order, complete omission reasons and canonical fingerprint; case/request/endpoint multiplicity bounds; explicit coverage and gate-only coverage floor; deadline expiry/in-flight operation/NOT_RUN semantics; profile execution for test/compare/parity/gate; `tests/test_profiles.py`, `tests/test_profiled_runs.py`, `tests/test_cli_profiles.py`, `tests/test_public_contract.py`, `tests/test_schema_resources.py` |
| FR-068, FR-093–FR-098 | `configuration/target.py`: `GrpcTargetConfig` / target-v3; `protocols/kserve_v2_grpc.py`; generated OIP proto stubs; `protocols/client.py`; application discovery/golden/compare/parity/benchmark transport factory; `schemas/target.v3.schema.json`, `schemas/gate-receipt.v2.schema.json`; optional gRPC lockfiles. | `tests/test_grpc_target.py`, `tests/test_kserve_v2_grpc.py`, `tests/test_gate_receipt.py`, `tests/test_runtime_dependency_boundary.py`, BF16 codec fixtures; independent OpenVINO Model Server 2026.5.1 five-check discovery + application-level golden suite PASS. Hosted optional gRPC matrix 20/20 and all four baseline/transport PR jobs passed in run `53181027096`; PR #22 merged as `66875cf`. |
| FR-069 | Phase 12 merged implementation | KServe V2 REST binary tensor transport is implemented and merged in PR #20; see target/suite/capsule v2 schemas and binary REST codec tests. Independent-server interoperability is reserved for Phase 15. |
| FR-070, FR-101–FR-106 | `evidence/signatures.py`, receipt/capsule byte validators, CLI and aggregate Python API | Focused local suite: 115 passed and 551 subtests; full local regression: 445 passed, 1 expected optional-gRPC skip, 708 subtests. Strict size-bounded descriptor reads, POSIX key-file symlink/mode checks, canonical base64, DSSE PAE, independent Ed25519 verification, trust thresholds and tamper cases covered. Hosted checks and signing matrix pending. |

## Non-functional traceability

| Requirement IDs | Validation |
|---|---|
| NFR-001–NFR-006 | Wheel metadata has no unconditional Requires-Dist; only three exact `extra == "grpc"` markers and one exact `extra == "signing"` marker are permitted; clean base/gRPC/signing installs; CLI smoke; build/sdist validation |
| NFR-010–NFR-014 | Configured 25-configuration mandatory OS/CPU/Python major-release gate plus a separate manually dispatched, non-blocking Apple Silicon lane for five CPython minors; mandatory matrix results are marked PASS only after all 25 hosted configurations complete successfully. |
| NFR-020–NFR-031 | Security tests, redaction tests, network/redirect tests, archive tests, no-telemetry inspection |
| NFR-040–NFR-046 | Deterministic domain tests, outcome truth table, schema compatibility and percentile tests |
| NFR-050–NFR-055 | File/line/case/tensor/request/response/capsule/benchmark boundary tests; line-by-line suite loader and bounded aggregate tests |
| NFR-060–NFR-065 | `inspect` onboarding alias, human default output, explicit JSON mode/error schema, non-interactive tests, complete skip/coverage output |
| NFR-070–NFR-075 | Ruff, strict mypy, pytest, Bandit, packaging and schema regression suite |
| NFR-080–NFR-082 | No-color and CI-output tests; diagnostic redaction/usability review |


## Phase 12 — KServe V2 REST Binary Tensor Data

| Requirement | Implementation | Verification |
|---|---|---|
| FR-085 | `configuration/target.py`: `BinaryTargetConfig`, `transport_target_config_from_mapping`, `load_transport_target_config`; `schemas/target.v2.schema.json`; CLI transport-aware target loader. | `tests/test_target_v2.py`; `tests/test_public_contract.py`; `tests/test_schema_resources.py`. |
| FR-086 | `protocols/kserve_v2_binary.py`; `domain/tensors.py`: `BinaryTensorPayload`. | Exact binary vectors and negative tests in `tests/test_kserve_v2_binary.py`. |
| FR-087–088 | `transport/http_client.py`: `post_binary`; `protocols/kserve_v2_rest.py`: binary request/response path. | Raw local HTTP framing, output mix and malformed boundary tests in `tests/test_kserve_binary_rest.py`. |
| FR-089 | `domain/tensors.py`; JSON-v1 guard in `KServeV2RestClient.infer`. | Binary subtype tests plus unchanged `tests/test_kserve_v2_rest.py`/`tests/test_golden_execution.py`. |
| FR-090 | `configuration/suite_loader.py`; `evidence/input_fingerprints.py`; `schemas/suite.v2.schema.json`. | `tests/test_suite_v2.py`, input schema example validation and canonical fingerprint regression. |
| FR-091 | `evidence/capsule.py`: dynamic suite serialization and v2 manifest dispatch; `schemas/capsule-manifest.v2.schema.json`. | `tests/test_capsule_v2.py`; original v1 capsule regression. |
| FR-092 | Explicit opt-in; existing serial/no-retry transport; package metadata unchanged. | Full regression, public snapshot, Ruff/mypy/Bandit, package validator and immutable v1 tag checks. |


## Phase 13 — KServe V2 gRPC

| Requirement IDs | Implementation | Verification |
|---|---|---|
| FR-068, FR-093 | `protocols/_generated/open_inference_grpc.proto` and generated bindings at pinned OIP revision; `protocols/kserve_v2_grpc.py` implements the six unary service methods. | Local generated-stub server contract tests plus OpenVINO Model Server 2026.5.1 independent discovery smoke. |
| FR-094, FR-098 | `configuration/target.py`: strict `GrpcTargetConfig` / target-v3; additive `GrpcDiscoveryCheck` preserves the old `DiscoveryCheck` contract; `protocols/client.py`: lazy transport factory; `pyproject.toml` exact opt-in extra; `requirements-grpc.lock` and `requirements-grpc-tools.lock`. | Base/REST subprocess import boundary, target/schema/API snapshots, exact wheel metadata, separate 20-cell optional gRPC CI matrix; hosted matrix passed 20/20 in run `53181027096`. |
| FR-099 | `application/gate.py` emits `gate-receipt.v2` for target-fingerprint.v2/v3; `schemas/gate-receipt.v2.schema.json`; `evidence/receipt_verifier.py` accepts receipt-v1/v2 but keeps v1 target restricted to fingerprint v1. | `tests/test_gate_receipt.py`: original v1 compatibility, binary/gRPC v2 receipt generation, target fingerprint recomputation and offline verification; receipt-v2 schema validation. |
| FR-095 | `domain/tensors.py`, `protocols/kserve_v2_binary.py`, `protocols/kserve_v2_grpc.py`: typed and message-wide raw tensor codecs. | FP16/BF16 golden bytes, raw/typed mode fixtures, malformed datatype/shape/size tests. |
| FR-096, FR-097 | gRPC channel TLS/auth, no-retry, deadlines/byte caps and typed status mapping; application discovery/golden/compare/parity/benchmark use the shared client factory. | Fake gRPC server status/deadline/size/no-retry tests and independent OVMS expected-output inference. |

| FR-100 | `application/discovery.py`, `golden_testing.py`, `benchmarking.py`, `comparison.py`, `parity.py`, `replay.py` select transport-aware output schema versions; six additive `*.v2.schema.json` resources. | gRPC integration tests validate real discovery/golden/benchmark/comparison report documents; schema resource tests and 33-schema meta-validation. |


## Phase 14 — Detached evidence signatures

| Requirement IDs | Implementation | Verification |
|---|---|---|
| FR-070, FR-101–FR-102 | `evidence/signatures.py`: DSSE envelope, in-toto Statement v1, exact-byte PAE; `schemas/dsse-envelope.v1.schema.json`, `schemas/in-toto-statement.v1.schema.json`. | Official DSSE PAE vectors, Ed25519 interoperability, exact artifact digest/size, payloadType/body tamper and same-buffer verification. |
| FR-103 | `pyproject.toml` exact opt-in `signing` extra; `requirements-signing.lock`; lazy cryptography import. | Base/REST/gRPC imports do not import cryptography; missing-extra error; clean base and signing installs and separate audit. |
| FR-104–FR-105 | Strict `signature-trust.v1` trust policy, Ed25519 public-key fingerprints, distinct-key threshold verifier. | Duplicate-key, invalid/small-order/non-canonical Ed25519 point, unknown/revoked key, wrong-kind, invalid signature, unknown algorithm, multi-signature and threshold tests. |
| FR-106 | `sign`/`verify-signature` CLI and additive Python API; in-memory receipt/capsule bytes validation; exclusive sidecar writer. | Receipt/capsule v1/v2 round-trips, TOCTOU/tamper, encrypted key, secret redaction and no-overwrite tests. |
| FR-107 | Separate signing 20-cell Linux/Windows matrix and optional 5-cell macOS ARM64 lane. | Workflow matrix validator, 20 required hosted cells and manual ARM64 gate; macOS Intel explicitly unsupported by this optional extra for the pinned cryptography build. |
