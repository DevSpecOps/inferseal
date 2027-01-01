# InferSeal Python API Specification

- Document ID: IG-API-001
- Published implementation baseline: `1.0.0` (`v1.0.0`, released 2027-01-01)
- Main development extensions: Phases 10–13 N-way Parity, Verification Profiles, REST Binary Tensor Data and gRPC (none is included in the published 1.0.0 files)
- Review / owner-ratification date: 2027-01-01
- Status: 1.0.0 BASELINE FROZEN; PHASES 10–13 API ADDITIONS ARE DEVELOPMENT-ONLY AND NOT YET PUBLISHED

## 1. Scope and compatibility status

This document starts from the published `0.5.0` API baseline and defines the published stable `1.0.0` contract for the `1.x` line. It replaces the earlier illustrative facade proposal. **There is no `InferSeal` class, `InferSeal.from_config`, or `client.inspect()/client.run()` facade in `0.5.0`.** The supported programmatic interface is currently expressed through exported domain types and explicit application functions.

The published `0.5.0` Python API was pre-1.0 and may differ incompatibly. The owner ratified the exact `1.0.0` import surface, exception policy, 22 application-function signatures and 23 dataclass contracts on 2027-01-01 as the stable Python API for the `1.x` line. This compatibility contract is effective from the published `1.0.0` release. The owner-approved freeze decisions and release evidence are recorded in [the V1 compatibility and freeze plan](V1_COMPATIBILITY_AND_FREEZE_PLAN.md).

## 2. Import namespaces

### 2.1 `inferseal`

The package root defines `__all__` and currently exports 16 public names:

- Domain/value types: `CheckResult`, `CheckState`, `ExitCode`, `GateCoverage`, `GateOutcome`, `ModelSignature`, `Policy`, `TargetConfig`, `TensorMetadata`, `TensorPayload`, `TestCase`.
- Exceptions: `InferSealError`, `HttpStatusError`, `UnsupportedCapabilityError`.
- Function and metadata: `calculate_coverage`, `__version__`.

This root namespace is intentionally smaller than the full application API.

### 2.2 `inferseal.public_api`

The published `1.0.0` wheel contains 53 aggregate public names. Phase 10 added five backward-compatible exports (58 total): `compare_capsule_matrix` and four parity report dataclasses. Phase 11 added eleven more (69 total): six profile functions and five profile dataclasses. Phase 12 added four transport/tensor exports (`BinaryTargetConfig`, `load_transport_target_config`, `transport_target_config_from_mapping` and `BinaryTensorPayload`), bringing the main development surface to 73. Phase 13 adds `GrpcTargetConfig` and `GrpcDiscoveryCheck` (75 aggregate names); Phase 14 adds `SignatureOperationReport`, `sign_evidence_artifact` and `verify_evidence_signature` (78 total). The frozen 1.0.0 root namespace and its 53 aggregate exports remain unchanged. The published `0.5.0` package remains the historical pre-1.0 API baseline.

**Discovery**

- Functions: `discover_target`, `build_contract_draft`, `write_contract_draft`.
- Types: `DiscoveryCheck`, `GrpcDiscoveryCheck` (gRPC-only check with native status), `DiscoveryReport`, `ModelSignature`, `TargetConfig`.

**Contract locks**

- Functions: `build_contract_lock`, `contract_fingerprint`, `diff_contract`, `load_contract_lock`, `write_contract_lock`.
- Types: `ContractLock`, `ContractDiff`, `ContractDifference`, `ChangeClass`.

**Golden verification**

- Function: `run_golden_suite`.
- Types: `GoldenSuiteReport`, `GoldenCaseResult`, `TestCase`, `TensorPayload`, `TensorMetadata`.

**Benchmarking**

- Functions: `run_benchmark`, `nearest_rank_percentile`.
- Type: `BenchmarkReport`.

**Differential comparison**

- Function: `compare_suite`.
- Types: `ComparisonReport`, `CaseComparison`, `TensorDifference`, `DifferenceClass`.

**Policy gate and receipts**

- Functions: `run_gate`, `verify_gate_receipt`, `calculate_coverage`.
- Types: `GateReport`, `Policy`, `CheckResult`, `CheckState`, `GateCoverage`, `GateOutcome`, `ExitCode`.

**Replay capsules**

- Functions: `export_capsule`, `load_capsule`, `verify_capsule`, `replay_capsule`.
- Types: `ReplayCapsule`, `CapsuleVerification`, `ReplayReport`.

**N-way runtime parity — Phase 10 main branch**

- Function: `compare_capsule_matrix`.
- Types: `ParityTargetReport`, `ParityCaseComparison`, `ParityPairReport`, `ParityMatrixReport`.
- This is additive to the 1.0.0 export set and is not included in the PyPI 1.0.0 release. See [RUNTIME_PARITY_MATRIX.md](RUNTIME_PARITY_MATRIX.md) and [ADR-0021](../adr/ADR-0021-runtime-parity-matrix.md).

**Verification Profiles — Phase 11 development extension**

- Functions: `load_verification_profile`, `select_profile_cases`, `run_profiled_golden_suite`, `compare_profiled_suite`, `compare_profiled_capsule_matrix`, `run_profiled_gate`.
- Types: `VerificationProfile`, `OmittedProfileCase`, `ProfileCaseSelection`, `ProfileOperationProgress`, `ProfiledExecutionReport`.
- Built-ins: `smoke`, `standard`, `deep`. Include selectors use case-ID OR label semantics; exclusions take precedence; source order is preserved and all omissions have reason codes. `max_requests` counts selected-case inference POST attempts with endpoint multiplicity; profile time is best-effort at case/check boundaries and active operations complete under target timeouts. Omitted or not-run work cannot produce top-level PASS.
- The profile formats are new, independent versioned documents `inferseal.verification-profile.v1` and `inferseal.profiled-execution-report.v1`; `suite.v1` and existing report/receipt schemas remain unchanged. See [VERIFICATION_PROFILES.md](VERIFICATION_PROFILES.md) and [ADR-0023](../adr/ADR-0023-verification-profiles.md).

**KServe V2 gRPC — Phase 13**

- Type: `GrpcTargetConfig` (aggregate `inferseal.public_api` only; not added to the frozen root `inferseal` namespace).
- Loader: `load_transport_target_config` accepts explicit `inferseal.target.v3` with `protocol="kserve-v2-grpc"`; historical `load_target_config` / target-v1 behavior and REST target-v2 remain unchanged.
- The adapter is imported only when a `GrpcTargetConfig` is selected; install `inferseal[grpc]` to use this transport. The base install and REST-only import path do not import `grpc` or `google.protobuf`.
- `GrpcTargetConfig` has fields `base_url`, `model_name`, optional `model_version`, `auth_env`, `ca_bundle`, `connect_timeout_seconds`, `read_timeout_seconds`, `max_request_bytes`, `max_response_bytes`, `protocol`, `client_certificate`, and `client_key`. The client certificate and key must be supplied together. The auth environment variable holds the complete ASCII Authorization metadata value (for example `Bearer [token]`); credential values and key contents are never put into reports.

**Detached evidence signatures — Phase 14**

- Functions: `sign_evidence_artifact`, `verify_evidence_signature`.
- Type: `SignatureOperationReport`.
- Requires `inferseal[signing]`; Ed25519 only. Signatures use DSSE v1/in-toto Statement v1, are detached from immutable receipt/capsule bytes, and must be verified against an explicit offline trust policy. The frozen root API and earlier receipt/capsule v1 payload formats remain unchanged.

**Configuration loaders and errors**

- Functions: `load_policy`, `load_target_config`, `load_test_suite`.
- Exceptions: `InferSealError`, `HttpStatusError`, `UnsupportedCapabilityError`.

The published 1.0.0 export list remains the stable 53-name baseline. Phase 10 raises the main source tree to 58 names after five additive parity exports; Phase 11 raises it to 69 after eleven profile exports; Phase 12 adds four REST-binary transport/tensor exports (73); Phase 13 adds `GrpcTargetConfig` and `GrpcDiscoveryCheck` (75 aggregate names); Phase 14 adds `SignatureOperationReport`, `sign_evidence_artifact` and `verify_evidence_signature` (78 total). Private implementation modules and symbols not included in the applicable `__all__` are not documented as public API.

## 3. Current application function signatures

The following signatures are the published `1.0.0` baseline. Phase 10 and Phase 11 additions are recorded separately below and do not change any existing signature.

```python
calculate_coverage(expected_required_check_ids: Sequence[str], results: Iterable[CheckResult]) -> GateCoverage
build_contract_lock(signature: ModelSignature) -> ContractLock
compare_suite(baseline_target: TargetConfig, candidate_target: TargetConfig, suite: tuple[TestCase, ...], *, atol: float = 0.0, rtol: float = 0.0, environ: Mapping[str, str] | None = None) -> ComparisonReport
export_capsule(path: Path, *, suite: tuple[TestCase, ...], case_ids: tuple[str, ...], policy: Policy, contract_lock: ContractLock) -> dict[str, object]
load_capsule(path: Path) -> ReplayCapsule
replay_capsule(capsule: ReplayCapsule, target: TargetConfig, *, environ: Mapping[str, str] | None = None) -> ReplayReport
nearest_rank_percentile(samples: tuple[int, ...], percentile: float) -> int
run_benchmark(target: TargetConfig, case: TestCase, *, request_count: int = 100, warmup_count: int = 10, max_duration_seconds: float = 300.0, environ: Mapping[str, str] | None = None, clock_ns: Callable[[], int] | None = None) -> BenchmarkReport
contract_fingerprint(signature: ModelSignature) -> str
diff_contract(lock: ContractLock, live_signature: ModelSignature) -> ContractDiff
load_contract_lock(path: Path) -> ContractLock
run_gate(target: TargetConfig, policy: Policy, *, suite: tuple[TestCase, ...] | None = None, contract_lock_path: Path | None = None, baseline_target: TargetConfig | None = None, skip_checks: Sequence[str] = (), benchmark_requests: int = 100, benchmark_warmups: int = 10, benchmark_max_duration_seconds: float = 300.0, environ: Mapping[str, str] | None = None) -> GateReport
run_golden_suite(target: TargetConfig, suite: tuple[TestCase, ...], *, policy: Policy | None = None, expected_signature: ModelSignature | None = None, environ: Mapping[str, str] | None = None) -> GoldenSuiteReport
verify_capsule(path: Path) -> CapsuleVerification
verify_gate_receipt(receipt_path: Path, *, policy_path: Path | None = None, target_path: Path | None = None, suite_path: Path | None = None, contract_lock_path: Path | None = None, baseline_target_path: Path | None = None) -> dict[str, object]
write_contract_lock(path: Path, signature: ModelSignature) -> Path
load_policy(path: Path) -> Policy
load_target_config(path: Path) -> TargetConfig
load_test_suite(path: Path) -> tuple[TestCase, ...]
build_contract_draft(signature: ModelSignature) -> dict[str, object]
discover_target(target: TargetConfig, *, environ: Mapping[str, str] | None = None) -> DiscoveryReport
write_contract_draft(path: Path, signature: ModelSignature) -> Path
```

### Phase 10 additive signature (main branch; not in PyPI 1.0.0)

```python
compare_capsule_matrix(capsule_path: Path, targets: Mapping[str, TargetConfig], *, environ: Mapping[str, str] | None = None) -> ParityMatrixReport
```

### Phase 11 additive signatures (development branch; not in PyPI 1.0.0)

```python
load_verification_profile(source: str | Path) -> VerificationProfile
select_profile_cases(suite: tuple[TestCase, ...], profile: VerificationProfile, *, request_multiplier: int = 1, minimum_coverage_floor: float | None = None) -> ProfileCaseSelection
run_profiled_golden_suite(target: TargetConfig, suite: tuple[TestCase, ...], profile: VerificationProfile, *, policy: Policy | None = None, expected_signature: ModelSignature | None = None, environ: Mapping[str, str] | None = None) -> ProfiledExecutionReport
compare_profiled_suite(baseline_target: TargetConfig, candidate_target: TargetConfig, suite: tuple[TestCase, ...], profile: VerificationProfile, *, atol: float = 0.0, rtol: float = 0.0, environ: Mapping[str, str] | None = None) -> ProfiledExecutionReport
compare_profiled_capsule_matrix(capsule_path: Path, targets: Mapping[str, TargetConfig], profile: VerificationProfile, *, environ: Mapping[str, str] | None = None) -> ProfiledExecutionReport
run_profiled_gate(target: TargetConfig, policy: Policy, suite: tuple[TestCase, ...], profile: VerificationProfile, *, contract_lock_path: Path | None = None, baseline_target: TargetConfig | None = None, skip_checks: tuple[str, ...] = (), benchmark_requests: int = 100, benchmark_warmups: int = 10, benchmark_max_duration_seconds: float = 300.0, environ: Mapping[str, str] | None = None) -> ProfiledExecutionReport
```

File-oriented functions currently accept `pathlib.Path`. Network-oriented application functions accept an optional environment mapping for explicit credential resolution and testability. Exact constructor signatures for value classes are defined by their dataclass/enum implementations; their fields are reviewed for 1.0 in the freeze plan.

## 4. Domain values, enum values and errors

- `GateOutcome`: `PASS`, `FAIL`, `ERROR`.
- `CheckState`: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `NOT_RUN`.
- `ExitCode`: `SUCCESS=0`, `VERIFICATION_FAILED=1`, `INVALID_INPUT=2`, `EXECUTION_ERROR=3`, `INTEGRITY_ERROR=4`, `INTERNAL_ERROR=5`.
- `ChangeClass`: `compatible`, `additive`, `breaking`, `unclassified`.
- `DifferenceClass`: `contract-breaking`, `request-transport-error`, `output-structure-change`, `numeric-divergence`, `within-tolerance-change`, `unclassified`, `identical`.

Exported expected errors include `InferSealError` as the base, plus `HttpStatusError` and `UnsupportedCapabilityError`. Other implementation exception subtypes derive from `InferSealError`, but are not individually part of the current explicit public export list. Applications that need a stable catch-all should catch `InferSealError`.

The current exported report/value dataclasses are declared frozen. The published `1.0.0` contract preserves frozen attribute assignment and tuple-valued collections. The root `Mapping` fields on `GateReport` and `ReplayCapsule.manifest` are defensively copied and exposed through read-only mapping proxies; nested mapping/list values are not recursively frozen and must be treated as read-only by consumers. APIs returning dictionaries (`build_contract_draft`, `export_capsule`, `verify_gate_receipt`) return detached JSON-compatible documents; caller edits do not mutate InferSeal internal state. Six published 1.0.0 dataclasses that can contain mappings or open-ended JSON values (`ContractDifference`, `ContractDiff`, `ComparisonReport`, `GateReport`, `ReplayCapsule`, `ReplayReport`) are explicitly unhashable. Phase 10 adds three unhashable parity report containers (`ParityTargetReport`, `ParityPairReport`, `ParityMatrixReport`) and one hashable leaf value (`ParityCaseComparison`). Phase 11 adds two unhashable report containers (`ProfileCaseSelection`, `ProfiledExecutionReport`) and three hashable leaves/value objects (`VerificationProfile`, `OmittedProfileCase`, `ProfileOperationProgress`) in the development source tree. The remaining immutable value dataclasses are hashable when their typed fields are valid hashable values. Constructor signatures, field order/types, equality and hashability are snapshot-tested.

## 5. CLI boundary

The CLI entry point is `inferseal` / `python -m inferseal`. It is specified separately in [CLI_SPECIFICATION.md](CLI_SPECIFICATION.md). The published 1.0.0 command tree is `discover` (`inspect` alias), `contract freeze`, `contract diff`, `test`, `benchmark`, `compare`, `gate`, `verify`, `capsule export`, `capsule verify` and `replay`. Phase 14 adds `sign` and `verify-signature` on the development branch. Phase 10 adds `parity` and Phase 11 adds optional `--profile` selection to `test`, `compare`, `parity` and `gate` on the development branch (not in the 1.0.0 wheel). Profile commands retain the previous behavior when `--profile` is omitted. Every leaf command supports `--format human|json`. Stable exit-code values and the `inferseal.cli-error.v1` envelope are part of the frozen 1.x public contract.

Python library functions do not call `sys.exit`; exit-code mapping belongs to the CLI adapter.

## 6. Versioned configuration and evidence schemas

The published 1.0.0 package contains **19 JSON Schema Draft 2020-12 resources** under `inferseal/schemas/`. The Phase 10 main branch adds a twentieth, additive `inferseal.parity-matrix-report.v1` result schema. Phase 11 adds `inferseal.verification-profile.v1` and `inferseal.profiled-execution-report.v1`, bringing the development tree to 22 schemas. Phase 12 adds three target/suite/capsule resources (25), and Phase 13 adds target-v3, receipt-v2 and six transport-aware output report v2 schemas (33 total). None of these development resources is included in the immutable PyPI 1.0.0 wheel. The `0.5.0` release has 13 of these resources; the six additional result schemas listed below are Phase 9 additions and are not represented as contents of the already-published wheel.

The published 1.0.0 registry covers: `inferseal.target.v1`, `inferseal.policy.v1`, `inferseal.suite.v1`, `inferseal.contract-draft.v1`, `inferseal.contract-lock.v1`, `inferseal.contract-diff.v1`, `inferseal.contract-freeze-result.v1`, `inferseal.discovery.v1`, `inferseal.golden-test-report.v1`, `inferseal.benchmark-report.v1`, `inferseal.comparison-report.v1`, `inferseal.gate-command-result.v1`, `inferseal.gate-receipt.v1`, `inferseal.receipt-verification.v1`, `inferseal.capsule.v1`, `inferseal.capsule-export-result.v1`, `inferseal.capsule-verification.v1`, `inferseal.capsule-replay-report.v1` and `inferseal.cli-error.v1`.

The schema inventory, format roles, source mapping and compatibility policy are documented in [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md). The JSONL suite schema validates individual header/case lines; stream ordering, line/file limits, UTF-8 handling and unique case IDs are enforced by the loader. Object schemas reject undeclared properties unless they are explicitly extensible.

The published `0.5.0` package contains the original 13 resources. The published `1.0.0` package contains all 19 resources. The Phase 10 source tree contains 20 resources after adding the parity-matrix result schema; Phase 11 adds two profile-specific resources for 22 total. These are development-only additive extensions until included in a future release. Six result schemas added in Phase 9 close previously undocumented, versioned JSON result envelopes. The release validator checked every schema against the Draft 2020-12 meta-schema and validated representative output fixtures.

The `v1` suffix is the data-contract version and is independent of the package version. The published `1.x` line freezes these v1 IDs and meanings; incompatible contract changes must use a new schema ID/version rather than silently changing the meaning of an existing v1 field.

## 7. Observable side effects and security boundaries

- Discovery is read-only and sends GET requests only.
- Golden testing, benchmarking, comparison, parity, gate and replay send inference POST requests only when explicitly invoked; requests are sequential and not automatically retried. The Phase 10 `parity` command verifies the capsule, preflights every endpoint and validates every case tensor against every endpoint signature before any POST, then sends one POST per endpoint/case, validates each response against that endpoint's live output metadata, and derives all unordered pair comparisons from those validated responses.
- Offline receipt and capsule verification performs no endpoint/network request.
- Credentials are referenced by environment variable name and must not be embedded in target URLs/configuration; diagnostic output must redact them.
- Remote non-loopback targets require HTTPS with certificate validation. Cleartext HTTP is limited to loopback and cannot carry credentials.
- Target request/response sizes and network timeouts are bounded by the current `TargetConfig` validation rules.
- The base package has no mandatory runtime dependencies; optional third-party packages are installed only through an explicitly selected extra.
- Hashes provide content integrity; gate receipts and replay capsules do not authenticate their creator. PyPI publish attestations authenticate the configured Trusted Publisher identity for uploaded release files, which is a separate supply-chain statement.

## 8. Compatibility maintenance for 1.x

The published 1.0.0 interface remains frozen for the 1.x line: its 53 aggregate exports, 22 application-function signatures, 23 dataclass contracts, CLI command/option/default/exit semantics and 19 schemas are unchanged. The Phase 10 main branch adds five exports (one function and four dataclasses), one CLI command and one new report schema. Phase 11 adds eleven exports (six functions and five dataclasses), optional `--profile` selectors to four commands and two new schemas. Phase 12 adds four exports for REST binary transport; Phase 13 adds one aggregate gRPC target configuration export. These extensions are additive and are not represented as part of the published 1.0.0 artifact. Contract snapshots cover both the preserved baseline and the new development surface. Additive public exports/commands and compatible optional extensions may be introduced with release notes; removals or incompatible behavior changes require a new major package/API/schema version. Exact argparse help whitespace/layout is not a compatibility promise.

The intended policy is that `1.x` releases remain backward compatible; breaking Python API, CLI semantics or v1 data-contract changes require a new major version or a separately versioned schema contract. See [V1_COMPATIBILITY_AND_FREEZE_PLAN.md](V1_COMPATIBILITY_AND_FREEZE_PLAN.md).


## Phase 12 additive binary tensor API (development-only)

The published 1.0.0 API remains unchanged. The Phase 12 development branch adds:

- `BinaryTargetConfig`, `transport_target_config_from_mapping`, `load_transport_target_config` for explicit target-v2 binary opt-in. The original `TargetConfig` and `load_target_config` remain target-v1 JSON-only.
- `BinaryTensorPayload`, a subtype that represents FP16 and arbitrary BYTES tensor values. `TensorPayload` keeps its historical JSON validation.
- `encode_binary_tensor` and `decode_binary_tensor` remain protocol implementation helpers; no generic serialization framework is exposed.

The KServe REST client chooses its binary path only for `BinaryTargetConfig`. Target-v1 rejects `BinaryTensorPayload`; it does not convert it to base64 JSON. Binary suite data uses `inferseal.suite.v2` and arbitrary bytes are represented as canonical base64 in the local suite file. Capsules whose suite requires v2 use `inferseal.capsule.v2`; JSON-compatible suites remain v1. See [BINARY_TENSOR_REST.md](BINARY_TENSOR_REST.md) and [ADR-0024](../adr/ADR-0024-kserve-v2-rest-binary-tensor-data.md).


## Phase 13 additive KServe V2 gRPC API (development-only)

The Phase 13 branch adds `GrpcTargetConfig` and `GrpcDiscoveryCheck` to the aggregate `inferseal.public_api` namespace. The original `DiscoveryCheck` dataclass field order and constructor signature remain unchanged; gRPC failures use the additive subtype. The frozen top-level `inferseal` exports and all published 1.0.0 root/API signatures remain unchanged. `transport_target_config_from_mapping` and `load_transport_target_config` accept target-v3 in addition to the pre-existing REST target-v1 and binary REST target-v2 documents. A target-v3 document sets `protocol` to `kserve-v2-grpc` and uses an explicit host/port endpoint; target-v1 and target-v2 remain REST-only.

The gRPC adapter is selected only when a validated `GrpcTargetConfig` is passed to the shared client factory. The factory imports `grpcio` and the generated protobuf bindings lazily. Importing the package, using the REST path, and loading REST target-v1/v2 configurations do not import `grpc` or `google.protobuf`. Users who explicitly need the transport install `inferseal[grpc]`. The extra is pinned to `grpcio==1.86.1`, `protobuf==7.37.1`, and `typing-extensions==4.16.0`; its lock and platform support set are maintained separately from the dependency-free base package.

The implementation uses the Open Inference Protocol service and protobuf definitions at upstream commit `d49cc23f89d709d87b210ef9449e273ae243984e`; the checked-in source proto SHA-256 is `0f715460d60b014a23e06ac8e768cfa3d8336221cdb66bd7aeeab6dc27620b0f`. It exposes the six unary server/model health, metadata and inference RPCs. FP16/BF16 inputs or outputs use the protocol's raw-content fields. Those fields apply to the entire message: when a raw field is present, all tensors in that message use raw segments in declared order. Mixed raw and typed protobuf contents are rejected rather than guessed. See [KServe V2 gRPC specification](KServe_V2_GRPC.md) and [ADR-0027](../adr/ADR-0027-kserve-v2-grpc.md).


## Phase 13 transport-aware gate receipt

REST JSON `target-fingerprint.v1` runs continue to emit the frozen `inferseal.gate-receipt.v1` envelope. Explicit REST binary `target-fingerprint.v2` and gRPC `target-fingerprint.v3` runs emit `inferseal.gate-receipt.v2`, whose target union identifies the exact transport. `verify_gate_receipt` accepts both receipt majors, rejects a v1 envelope containing a newer target fingerprint, and can recompute a supplied target fingerprint offline without contacting its endpoint. The original receipt-v1 schema bytes remain unchanged.


## Phase 13 transport-aware output reports

The frozen v1 output schemas remain REST-JSON contracts. When a gRPC target is selected, discovery and golden execution emit `discovery.v2` and `golden-test-report.v2`; benchmark emits `benchmark-report.v2`; comparison and parity emit v2 envelopes whenever any endpoint uses gRPC. The mixed-transport comparison/parity v2 contracts accept nested discovery v1 (REST JSON) and v2 (gRPC) independently. Capsule replay emits `capsule-replay-report.v2` for binary REST or gRPC targets and explicitly accepts the nested discovery/golden versions corresponding to that transport. These are additive schema resources; no frozen v1 report schema is widened. See [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md) for the exact resource inventory and selection rules.


## Phase 14 detached evidence-signing API (additive)

The aggregate `inferseal.public_api` namespace adds typed DSSE/in-toto signing and verification entry points and safe report dataclasses. The root `inferseal` 1.0.0 exports remain unchanged. The feature imports `cryptography` lazily and requires `inferseal[signing]`; it never becomes a base or REST/gRPC mandatory dependency. Signing takes explicit artifact kind/path, one or more Ed25519 private-key paths and a detached sidecar output path. Verification takes explicit artifact kind/path, a detached DSSE envelope path and an offline trust-policy path. It returns only verification metadata (subject digest/size, artifact kind/schema, accepted unique key IDs and threshold), never the artifact payload or private key material. The aggregate API now has 78 names (75 after Phase 13 plus the three Phase 14 additions); the frozen root namespace remains unchanged. See [DETACHED_SIGNATURES.md](DETACHED_SIGNATURES.md).
