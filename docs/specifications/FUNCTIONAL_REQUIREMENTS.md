# InferSeal Functional Requirements

> This file preserves the original 1.x/MVP requirement identifiers (`FR-001` onward), with later 1.x additions appended. Product-horizon requirements for 2.0 and beyond use a separate stable ID namespace in [the next-generation requirements catalogue](../requirements/FUNCTIONAL_REQUIREMENTS.md).

- Document ID: IG-FR-001
- Version: 0.2.0-draft
- Status: DRAFT

Priority labels: `MUST` = required for MVP acceptance; `SHOULD` = implement if it does not compromise required scope; `MAY` = post-MVP or optional extension.

## A. Endpoint discovery and transport

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-001 | MUST | The tool shall accept an explicitly configured KServe V2 HTTP/REST base URL, model name and optional model version. | Config unit tests and local HTTP integration test. |
| FR-002 | MUST | `discover` shall query only standard V2 server metadata, health and model metadata endpoints by default; it shall not send inference POST requests unless the user explicitly requests a probe. | Request recording test proves no POST occurs in default discovery. |
| FR-003 | MUST | Discovery shall identify a supported V2 REST endpoint and report unsupported, incomplete or contradictory metadata without guessing. | Protocol fixtures for valid, invalid and partial metadata. |
| FR-004 | MUST | Discovery shall generate draft target configuration and a model contract from metadata. Generated contracts shall be labelled `draft`; they shall not invent expected predictions, quality thresholds or business semantics. | E2E test checks generated fields and absence of fabricated expected values. |
| FR-005 | MUST | HTTP transport shall support HTTPS and verified TLS by default. | TLS integration tests including invalid certificate rejection. |
| FR-006 | MUST | The transport shall support bounded connection/read timeouts, request-size limits and response-size limits. | Boundary and timeout tests. |
| FR-007 | MUST | Authentication credentials shall be resolved from named environment variables; literal credentials in config, reports, logs and command output shall be rejected or redacted. | Secret-handling tests. |
| FR-008 | MUST | The transport shall reject cross-origin redirects and shall never forward authorization headers to a different origin. | Redirect security integration tests. |
| FR-009 | MUST | The transport shall expose structured, redacted request diagnostics without logging authorization headers or full tensor payloads by default. | Captured log tests. |

## B. KServe V2 health and metadata

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-010 | MUST | The tool shall query server liveness (`GET /v2/health/live`) and readiness (`GET /v2/health/ready`). | Protocol contract tests. |
| FR-011 | MUST | The tool shall query server metadata (`GET /v2`) and preserve safe server name/version/extensions in the report. | Metadata fixtures and report tests. |
| FR-012 | MUST | The tool shall query model readiness for the selected model and optional version. | Model readiness contract tests. |
| FR-013 | MUST | The tool shall query model metadata and parse model name, optional versions, platform, input tensors and output tensors. | Metadata parser tests. |
| FR-014 | MUST | A dynamic model dimension represented as `-1` shall be treated as variable, not as a literal request dimension. | Shape compatibility tests. |
| FR-015 | MUST | The tool shall distinguish a server-health failure, model-readiness failure, metadata failure and transport/protocol failure. | Error taxonomy tests. |

## C. Contract Lock and drift detection

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-016 | MUST | The tool shall canonicalize the relevant model signature (model identity/version where available, input/output names, datatypes and shapes) and produce a stable SHA-256 contract fingerprint. | Canonicalization golden tests. |
| FR-017 | MUST | The tool shall write an explicit contract snapshot/lock file that can be reviewed and committed to source control. | Round-trip serialization tests. |
| FR-018 | MUST | The tool shall diff a live metadata signature against a saved lock and classify changes as compatible, additive, breaking or unclassified under documented rules. | Table-driven contract-diff tests. |
| FR-019 | MUST | Contract comparison shall identify changed tensor names, datatype, rank, fixed dimensions and dynamic-dimension changes. | Per-difference assertions. |
| FR-020 | MUST | The tool shall never silently update an approved contract lock during `check`, `test` or `gate`; updating requires an explicit command. | CLI tests verify read-only behavior. |
| FR-021 | SHOULD | The contract lock shall support an operator annotation for intentionally accepted changes, without suppressing unrelated differences. | Policy tests. |

## D. Tensor and golden-test validation

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-022 | MUST | Golden suites shall use UTF-8 JSON Lines with one independently validated test case per non-empty line. | Valid/invalid JSONL fixtures. |
| FR-023 | MUST | A test case shall have a stable ID, KServe V2 inputs and optional expected outputs, comparison settings and non-sensitive labels. | Schema and parser tests. |
| FR-024 | MUST | The tool shall validate tensor name, datatype, rank, fixed dimensions, element count and JSON data structure before sending inference. | Tensor contract tests. |
| FR-025 | MUST | The initial JSON transport shall support the explicitly documented interoperable JSON tensor values; unsupported datatypes/representations shall return an explicit unsupported-capability result rather than silently coercing. | Datatype matrix tests. |
| FR-026 | MUST | The tool shall send each selected test case to the configured endpoint using the V2 inference request/response format. | Local mock and real-server integration tests. |
| FR-027 | MUST | The tool shall validate response model identity where provided, output names, datatypes, shapes and tensor element counts. | Response validation tests. |
| FR-028 | MUST | Numeric comparisons shall support absolute and relative tolerances using `abs(actual - expected) <= atol + rtol * abs(expected)`. | Boundary-value tests. |
| FR-029 | MUST | Non-finite values and type mismatches shall have explicit comparison semantics; they shall not accidentally pass because of language coercion. | NaN/Infinity/type tests. |
| FR-030 | MUST | The tool shall report test-case-level PASS/FAIL/ERROR and aggregate counts without representing pass rate as a calibrated model-accuracy metric. | Result aggregation tests. |
| FR-031 | MUST | Test-suite execution shall be sequential in the MVP and preserve the declared suite order. | Request-order integration test. |
| FR-032 | MUST | The tool shall not automatically retry an inference POST request. | Request-count test with simulated disconnect. |

## E. Differential Failure Atlas and endpoint comparison

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-033 | MUST | The tool shall compare one golden suite against a baseline endpoint and a candidate endpoint using the same serialized test inputs. | Two-endpoint integration test. |
| FR-034 | MUST | Comparison shall identify per-case differences in response status, model/version identity, output tensor names, datatype, shape and values. | Differential fixture tests. |
| FR-035 | MUST | Numeric diagnostics shall include configured tolerance, maximum absolute difference, maximum relative difference where defined, and the index/path of the largest observed difference. | Numeric diagnostic tests. |
| FR-036 | MUST | Reports shall classify observed differences (contract-breaking, request/transport error, output-structure change, numeric divergence, within-tolerance change, or unclassified). | Classification tests. |
| FR-037 | MUST | Diagnostics shall not claim root cause or causal explanation beyond the observed evidence. | Report schema and wording review. |
| FR-038 | SHOULD | The operator shall be able to limit the number of detailed mismatch examples in terminal output while preserving aggregate counts and full bounded JSON evidence. | CLI formatting tests. |

## F. Latency benchmark

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-039 | MUST | The benchmark shall execute a configurable number of sequential warm-up requests before recording samples. | Benchmark harness tests. |
| FR-040 | MUST | The benchmark shall use a monotonic high-resolution clock and measure client-observed end-to-end request latency. | Clock abstraction tests. |
| FR-041 | MUST | The benchmark shall report sample count, warm-up count, min, max, arithmetic mean, conventional median, p95 and p99 using documented percentile rules (nearest-rank for p95/p99; median is the p50 statistic). | Deterministic known-sample tests. |
| FR-042 | MUST | The benchmark shall mark low sample sizes and shall not imply statistical confidence or server-only execution time. | Sample-size warning tests and docs. |
| FR-043 | MUST | The benchmark shall enforce request-count, timeout and duration budgets. | Boundary tests. |
| FR-044 | MUST | Benchmark execution shall be sequential in MVP; concurrency and throughput/load testing are out of MVP. | CLI contract tests. |

## G. Policy and release gate

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-045 | MUST | Policies shall be explicit JSON documents with a versioned schema and strict unknown-key/type validation. | Schema and parser tests. |
| FR-046 | MUST | Policies shall define required checks, thresholds, minimum sample requirements and behavior for unsupported or skipped checks. | Policy evaluation tests. |
| FR-047 | MUST | The gate shall return exactly `PASS`, `FAIL` or `ERROR`; required checks not completed shall prevent PASS. | Truth-table tests. |
| FR-048 | MUST | `PASS` shall require every policy-required check to be executed and passed. | Coverage gate tests. |
| FR-049 | MUST | `FAIL` shall represent completed verification with one or more violated requirements. `ERROR` shall represent inability to produce a trustworthy verification result. | Outcome taxonomy tests. |
| FR-050 | MUST | The CLI shall expose stable process exit codes and document their mapping. | End-to-end exit-code tests. |

## H. Evidence Receipt and reporting

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-051 | MUST | Every full gate run shall produce a versioned JSON report. | Report schema validation. |
| FR-052 | MUST | Every required check shall be represented in a coverage ledger as PASS, FAIL, SKIPPED or NOT_RUN, with a reason where not executed. | Completeness tests. |
| FR-053 | MUST | The report shall include SHA-256 fingerprints of the policy, suite, contract lock and relevant configuration after secret redaction/canonicalization rules. | Hash determinism tests. |
| FR-054 | MUST | The receipt shall record safe target identity, protocol/server metadata, InferSeal version, start/end timestamps, run parameters and summary counts. | Receipt field tests. |
| FR-055 | MUST | An offline verification command shall validate receipt schema and internal content hashes without contacting the inference endpoint. | Offline verify test with network disabled. |
| FR-056 | MUST | Receipt language shall state that it attests to recorded test execution/coverage and integrity, not universal correctness or model fitness. | Documentation review. |

## I. Replay Capsules

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-057 | MUST | A replay capsule shall package selected explicit golden cases, expected outputs when provided, contract snapshot, policy reference and a manifest of file hashes. | Capsule round-trip tests. |
| FR-058 | MUST | A capsule shall be verifiable offline and replayable against a user-selected endpoint without the originating CI workspace. | Export/verify/replay integration test. |
| FR-059 | MUST | A capsule shall not include credentials, environment-variable values, or live request/response payloads unless the user explicitly opts in to a separately documented capture mode. | Secret/data inclusion tests. |
| FR-060 | MUST | Capsule creation shall be deterministic for identical canonical input files and tool version, subject to a documented format version. | Byte-for-byte reproducibility test. |
| FR-061 | MUST | Capsule import shall reject path traversal, duplicate paths, unsupported manifest versions, oversized entries and hash mismatches. | Malicious archive tests. |

## J. CLI and Python API

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-062 | MUST | The CLI shall provide the stable 1.0.0 commands and aliases; the Phase 10 main source additionally provides the additive `parity` command, which is not included in the published 1.0.0 files. | CLI command snapshots and Phase 10 parity CLI integration test. |
| FR-063 | MUST | The Python API shall expose typed entry points for inspection, suite execution, comparison, parity, gate evaluation and capsule replay without shelling out to the CLI. | API compatibility snapshots and application tests. |
| FR-064 | MUST | CLI and Python API shall share the same application/domain services and outcome semantics. | Cross-interface contract tests. |
| FR-065 | MUST | Help text, errors and diagnostics shall be suitable for non-interactive CI use; terminal output shall be human-readable by default and `--format json` shall provide versioned machine-readable results/errors. | CLI snapshot, output-mode, error-schema and CI integration tests. |

## K. N-way Runtime Parity Matrix (Phase 10)

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-066 | MUST (Phase 10) | The application shall replay one fully verified capsule against 2–8 explicitly named KServe V2 endpoints and emit every unordered pairwise comparison. | `tests/test_parity_matrix.py`; `inferseal parity` CLI; `parity-matrix-report.v1` schema. |
| FR-071 | MUST | The application shall complete offline capsule verification, discovery, capsule-contract comparison and validation of every case input/expected-output tensor against every target signature before sending any inference POST; one non-PASS preflight shall block all POSTs. | Breaking-signature, discovery-failure and invalid-case-input tests assert zero POSTs to every endpoint. |
| FR-072 | MUST | Each endpoint shall receive exactly one inference POST per capsule case, in deterministic case/target order. Pairwise rows shall be computed from the same captured per-case responses, without duplicate endpoint requests. | Recorded request counts and byte-identical input/request IDs in 2–3 endpoint tests. |
| FR-073 | MUST | Every unordered pair shall have deterministic left/right orientation; relative tolerance shall be evaluated against the left response and the direction recorded in the report. | Pair order, tolerance direction and report semantics assertions. |
| FR-074 | MUST | The application shall enforce hard pre-network limits of 8 endpoints, 2,000 inference POST attempts and 10,000 pair-case records. | Boundary tests reject over-budget work before network access. |
| FR-075 | MUST | Reports shall omit raw tensor inputs/outputs, credentials and arbitrary response bodies; no concurrency or automatic inference POST retry is permitted. | Schema/privacy checks, recorded request tests and semantic invariant assertions. |
| FR-076 | MUST | Every successful inference response shall be validated against its endpoint's live output metadata and selected output set before pairwise comparison; a malformed response shall create an endpoint-local ERROR. | `test_inference_response_is_validated_and_error_is_pair_local`; wrong datatype/shape cases. |
| FR-077 | MUST | After all initial discoveries and before any inference POST, the application shall re-fetch model metadata for every discovery-eligible target and verify its contract fingerprint has not changed; any refresh error or observed drift shall block all POSTs. This is a best-effort freshness check, not an atomic deployment lock. | `test_model_metadata_change_after_discovery_blocks_all_inference_posts`; all eligible targets rechecked, zero POSTs. |

## L. Post-MVP and phased capability status

| ID | Priority | Requirement | Status / target |
|---|---|---|---|
| FR-067 | MUST (Phase 11) | The application shall support built-in `smoke`, `standard` and `deep` verification profiles over existing suite-v1 labels, with deterministic case selection and explicit coverage evidence. | Implemented and merged in PR #19; not included in the published 1.0.0 artifact. |
| FR-068 | MUST (Phase 13) | Optional KServe V2 gRPC adapter using the six official Open Inference Protocol unary RPC methods and the pinned upstream `.proto`. | Implemented and merged in PR #22 (`66875cf`); independent OpenVINO Model Server 2026.5.1 discovery + FP32 golden inference smoke PASS; hosted optional gRPC matrix 20/20 PASS in run `53181027096`. |
| FR-069 | MUST (Phase 12) | KServe V2 REST binary tensor transport. | Implemented and merged in PR #20; independent-server interoperability remains in Phase 15 |
| FR-070 | MUST (Phase 14) | Detached DSSE/in-toto signatures for gate receipts and deterministic capsules, using an explicit offline trust policy. | Implemented locally; focused contract suite passes. Hosted mandatory checks and the 20-cell signing support matrix remain pending. Underlying evidence bytes are not mutated. |


## M. Verification Profiles (Phase 11)

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-078 | MUST (Phase 11) | The application shall load a strict, versioned `inferseal.verification-profile.v1` document, reject unknown/duplicate keys, invalid types, non-finite numbers, oversized files and unsupported versions, and shall provide the `smoke`, `standard` and `deep` built-ins. | `tests/test_profiles.py`; `tests/test_schema_resources.py`; `verification-profile.v1` schema and documented example. |
| FR-079 | MUST (Phase 11) | Profile includes shall use case-ID OR label semantics; exclusions shall override includes; source suite order shall be preserved; selection shall be deterministic and non-random; every source case shall be recorded exactly once as selected or omitted with a stable reason. Empty selections shall fail closed. | Selector union/exclusion/order/fingerprint tests and exact selected/omitted accounting tests in `tests/test_profiles.py`. |
| FR-080 | MUST (Phase 11) | The application shall enforce case and inference request limits before network execution, counting one attempt per selected test case, two for comparison, one per parity target, and one or two gate operation attempts per required golden/comparison check. Hard ceilings shall be 10,000 cases and 2,000 inference attempts. | Target-multiplicity and hard-bound tests in `tests/test_profiles.py`, `tests/test_profiled_runs.py`, `tests/test_cli_profiles.py`. |
| FR-081 | MUST (Phase 11) | The application shall enforce a monotonic best-effort duration budget at case/check boundaries, complete an active operation under existing endpoint timeouts, mark unstarted selected cases `NOT_RUN`, and return top-level ERROR for any overrun or incomplete selected execution. | Expired-before-start and in-flight-case-overrun integration tests; no subsequent inference POST assertions. |
| FR-082 | MUST (Phase 11) | Profiled gate execution shall require an explicit `minimum_gate_coverage` greater than zero and shall enforce the greater of this value and `minimum_coverage` against the complete suite before any network call. Profiles shall not skip policy checks or weaken policy thresholds. | Missing-floor and insufficient-coverage tests in `tests/test_profiled_runs.py`; gate integration tests confirm zero network requests on rejection. |
| FR-083 | MUST (Phase 11) | Profile-aware CLI execution shall be available for `test`, `compare`, `parity` and `gate`, and the additive Python API shall expose profile loading, deterministic selection and profiled execution. When `--profile` is absent, existing command/API behavior and frozen public signatures shall remain unchanged. | `tests/test_cli_profiles.py`, `tests/test_public_contract.py`, and existing no-profile CLI/API regression suite. |
| FR-084 | MUST (Phase 11) | A profile run shall emit a versioned `inferseal.profiled-execution-report.v1` envelope containing the profile fingerprint, selected/omitted/NOT_RUN coverage, request plan and actual attempts, duration semantics and the unchanged nested legacy report. It shall omit raw tensors and credentials. | `tests/test_profiled_runs.py`, `tests/test_cli_profiles.py`, schema fixtures and payload/privacy assertions. |


## N. KServe V2 REST Binary Tensor Data (Phase 12)

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-085 | MUST (Phase 12) | The application shall support an explicit strict `inferseal.target.v2` target with `tensor_data_format="binary"`; the target-v1 loader and default remain JSON-only. Unknown keys and unsupported format identifiers shall fail closed. | `tests/test_target_v2.py`; target-v1 compatibility suite; target-v2 schema validation. |
| FR-086 | MUST (Phase 12) | The application shall encode/decode KServe V2 Binary Tensor Data using explicit little-endian contiguous row-major representations for BOOL, signed/unsigned integers, FP16/FP32/FP64 and BYTES. BOOL shall use only 0/1; BYTES shall use a uint32 little-endian byte-length prefix for every element. | `tests/test_kserve_v2_binary.py` exact golden byte vectors, multidimensional order, type/range tests and malformed-segment tests. |
| FR-087 | MUST (Phase 12) | The binary REST client shall frame the request with a strict JSON header, exact `Inference-Header-Content-Length`, ordered binary input segments and `binary_data_size` metadata; the configured request byte limit shall cover the full body. | `tests/test_kserve_binary_rest.py` inspects raw request bytes, headers, segment order and zero-POST-on-limit failure. |
| FR-088 | MUST (Phase 12) | The binary REST response parser shall split the body using the declared header length, validate model/request identity, support mixed JSON and binary outputs, enforce exact per-output byte sizes and reject truncation, duplicate/unknown fields and unclaimed trailing bytes. | `tests/test_kserve_binary_rest.py` mixed-mode and malformed response tests. |
| FR-089 | MUST (Phase 12) | The application shall retain the original JSON `TensorPayload` profile and add a distinct binary-capable subtype. JSON target v1 shall reject a binary payload; it shall not automatically base64-convert or retry/fallback to JSON. | `tests/test_kserve_v2_binary.py`, `tests/test_kserve_binary_rest.py`, and existing JSON REST regression suite. |
| FR-090 | MUST (Phase 12) | The application shall add `inferseal.suite.v2` for FP16/BF16 and canonical base64-encoded arbitrary BYTES data while preserving suite-v1 parser and serialization semantics. | `tests/test_suite_v2.py`; `suite.v2.schema.json`; canonical and invalid base64 tests. |
| FR-091 | MUST (Phase 12) | The application shall emit a `capsule.v2` manifest only when the suite requires suite v2; JSON-compatible suites shall remain in capsule v1. The v2 loader shall preserve original archive SHA-256 and all existing integrity checks. | `tests/test_capsule_v2.py`; capsule manifest v2 schema; legacy capsule replay regression. |
| FR-092 | MUST (Phase 12) | Binary mode shall remain opt-in, sequential and bounded, with no inference POST retries, no unsafe POST redirects, no runtime dependency additions and no changes to published v1 schemas or artifacts. | Public-contract, no-fallback, request-count, dependency, schema-inventory and release immutability tests. |


## O. KServe V2 gRPC transport (Phase 13)

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-093 | MUST (Phase 13) | The application shall implement `ServerLive`, `ServerReady`, `ModelReady`, `ServerMetadata`, `ModelMetadata` and unary `ModelInfer` from the official pinned Open Inference Protocol `.proto`; streaming and vendor-specific administration methods are out of scope. | Generated proto source commit/hash; `tests/test_kserve_v2_grpc.py`; independent OVMS smoke. |
| FR-094 | MUST (Phase 13) | The application shall expose an explicit strict `inferseal.target.v3` gRPC configuration and lazy `inferseal[grpc]` optional extra. Base and REST-only package paths shall not import/require grpcio or protobuf; `[project].dependencies` shall remain empty. | `tests/test_grpc_target.py`, import-boundary tests, exact wheel metadata and clean base/extra installs. |
| FR-095 | MUST (Phase 13) | The gRPC tensor adapter shall preserve typed protobuf contents for supported scalar datatypes and use protocol raw contents for FP16/BF16. If any tensor requires raw contents, all tensors in that message shall use raw segments in declared order; mixed raw/typed representations shall fail closed. | Exact FP16/BF16 endian/rounding vectors, suite-v2/capsule-v2 round-trip, mixed message-level fixtures, shape/type/count/byte-bound tests in `tests/test_kserve_v2_grpc.py` and `tests/test_kserve_v2_binary.py`. |
| FR-096 | MUST (Phase 13) | Remote gRPC calls shall use verified TLS with system or configured CA, optional paired mTLS certificate/key, environment-backed Authorization metadata, bounded channel/message sizes, connect timeout and per-RPC deadlines. Inference shall be sequential and never automatically retried. | Target validation, generated-certificate custom-CA TLS/mTLS handshake, Authorization metadata/redaction, invalid-CA fail-closed discovery, timeout and request/response size tests; no-retry fixture asserts exactly one received RPC. |
| FR-097 | MUST (Phase 13) | gRPC false health responses and status codes shall map to the existing PASS/FAIL/ERROR states without fabricating HTTP status codes or copying server error details/credentials into reports. | Status truth table tests, safe diagnostic assertions, discovery/golden/compare integration tests. |
| FR-098 | MUST (Phase 13) | The gRPC extra shall be validated separately on Linux x86_64/ARM64, Windows x86_64 and macOS Intel x86_64 for CPython 3.11–3.15; Windows ARM64 is explicitly unsupported for this extra until compatible upstream wheels/build support exist. | Separate hash-audited 20-cell optional-extra CI matrix; base mandatory 25-cell matrix remains unchanged. |
| FR-099 | MUST (Phase 13) | Gate receipts shall preserve the immutable receipt-v1 / target-fingerprint-v1 contract and emit a separate receipt-v2 schema for transport-aware target-fingerprint.v2/v3; offline verification shall validate both receipt versions without network access. | `tests/test_gate_receipt.py` verifies v1 REST compatibility, v2 binary/gRPC receipt schema, target fingerprint recomputation and offline verification; `gate-receipt.v2.schema.json`. |
| FR-100 | MUST (Phase 13) | gRPC discovery/golden, benchmark, comparison, parity and capsule replay outputs shall use additive transport-aware schema v2 contracts; existing report schema v1 contracts remain unchanged. Mixed REST/gRPC comparison and parity results shall identify both nested discovery versions correctly. | `tests/test_kserve_v2_grpc.py` validates actual discovery-v2, golden-v2, benchmark-v2 and mixed comparison-v2 output documents against packaged schemas; all six report schemas pass Draft 2020-12 meta-validation. |


## P. Detached evidence signatures (Phase 14)

| ID | Priority | Requirement | Acceptance evidence |
|---|---|---|---|
| FR-101 | MUST (Phase 14) | Signatures shall use a DSSE v1 JSON envelope containing an in-toto Statement v1, authenticated payload type `application/vnd.in-toto+json`, a single gate-receipt or capsule subject, and the exact SHA-256 digest and byte size of the original artifact. | DSSE PAE vectors; Statement v1 schema; receipt v1/v2 and capsule v1/v2 signing tests; subject tamper and size mismatch tests. |
| FR-102 | MUST (Phase 14) | DSSE signatures shall cover `PAE(UTF8(payloadType), exact_serialized_payload_bytes)` and the verifier shall pass the exact same decoded payload byte buffer to its parser after signature verification. | Independent PAE vector; altered payload/payloadType tests; no reparse/re-read TOCTOU tests. |
| FR-103 | MUST (Phase 14) | Ed25519 shall be the only signing algorithm in Phase14 v1 and shall be provided solely through the pinned `inferseal[signing]` optional extra. Base and non-signing paths shall not import cryptography; missing extra shall produce a safe install-extra diagnostic. | Dependency/import-boundary tests; Ed25519 known vectors; base/extra clean-install and pip check. |
| FR-104 | MUST (Phase 14) | The verifier shall use an explicitly supplied offline trust policy, verify public-key fingerprints, reject duplicate key material/unknown algorithms, ignore envelope self-asserted trust and count only unique active trusted keys authorized for the artifact kind. | Strict trust schema and parser; unknown/revoked/unauthorized key tests; duplicate-key and forged-keyid tests. |
| FR-105 | MUST (Phase 14) | Multi-signature verification shall enforce a configurable threshold of distinct trusted public keys; multiple signatures for one key shall count once, and malformed/invalid/unknown signatures shall never contribute to the threshold. | t-of-n boundary tests, duplicate signature/key, invalid signature, missing threshold and 64-signature bound tests. |
| FR-106 | MUST (Phase 14) | Sign/verify shall validate exact bounded receipt/capsule bytes using the same in-memory buffer before exposing verified results; private key/passphrase values shall never appear in reports/logs, and signature sidecars shall be written without overwriting existing files. | One-byte tamper tests, artifact re-read/TOCTOU regression, secret redaction, encrypted PEM, exclusive-create and malformed sidecar tests. |
| FR-107 | MUST (Phase 14) | The `signing` extra shall be validated separately on Linux x86_64/ARM64 and Windows x86_64/ARM64 for CPython 3.11–3.15 (20 cells); macOS ARM64 shall have a separate manual five-version lane, while macOS Intel is excluded for this extra until a supported upstream wheel exists. | Hash-audited signing lock; mandatory 20-cell matrix; optional Apple Silicon lane; existing base 25-cell and gRPC 20-cell matrices unchanged. |
