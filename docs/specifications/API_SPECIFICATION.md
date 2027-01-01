# InferSeal Python API Specification

- Document ID: IG-API-001
- Published implementation baseline: `0.5.0`
- Current source candidate: `1.0.0` (not published)
- Review / owner-ratification date: 2027-01-01
- Status: FROZEN FOR 1.x — OWNER RATIFIED 2027-01-01; 1.0.0 NOT YET RELEASED

## 1. Scope and compatibility status

This document starts from the published `0.5.0` API baseline and documents the current `1.0.0` candidate contract. It replaces the earlier illustrative facade proposal. **There is no `InferSeal` class, `InferSeal.from_config`, or `client.inspect()/client.run()` facade in `0.5.0`.** The supported programmatic interface is currently expressed through exported domain types and explicit application functions.

The published `0.5.0` Python API was pre-1.0 and may differ incompatibly. The owner ratified the exact `1.0.0` candidate import surface, exception policy, 22 application-function signatures and 23 dataclass contracts on 2027-01-01 as the stable Python API for the `1.x` line. The contract becomes publicly effective with the first published `1.0.x` release; until then the package remains an unreleased candidate. The owner-approved freeze decisions and evidence are recorded in [the V1 compatibility and freeze plan](V1_COMPATIBILITY_AND_FREEZE_PLAN.md).

## 2. Import namespaces

### 2.1 `inferseal`

The package root defines `__all__` and currently exports 16 public names:

- Domain/value types: `CheckResult`, `CheckState`, `ExitCode`, `GateCoverage`, `GateOutcome`, `ModelSignature`, `Policy`, `TargetConfig`, `TensorMetadata`, `TensorPayload`, `TestCase`.
- Exceptions: `InferSealError`, `HttpStatusError`, `UnsupportedCapabilityError`.
- Function and metadata: `calculate_coverage`, `__version__`.

This root namespace is intentionally smaller than the full application API.

### 2.2 `inferseal.public_api`

The module defines an explicit `__all__` containing 53 public names and is the current aggregate application interface. The current 1.0.0 candidate exports are grouped below. The published 0.5.0 package remains the historical pre-1.0 API baseline.

**Discovery**

- Functions: `discover_target`, `build_contract_draft`, `write_contract_draft`.
- Types: `DiscoveryCheck`, `DiscoveryReport`, `ModelSignature`, `TargetConfig`.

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

**Configuration loaders and errors**

- Functions: `load_policy`, `load_target_config`, `load_test_suite`.
- Exceptions: `InferSealError`, `HttpStatusError`, `UnsupportedCapabilityError`.

The explicit full name list is the union of the groups above; private implementation modules and symbols not included in the applicable `__all__` are not currently documented as public API.

## 3. Current application function signatures

The following signatures are the current `1.0.0` candidate; they are snapshot-tested but are not yet an effective 1.x compatibility guarantee.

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

File-oriented functions currently accept `pathlib.Path`. Network-oriented application functions accept an optional environment mapping for explicit credential resolution and testability. Exact constructor signatures for value classes are defined by their dataclass/enum implementations; their fields are reviewed for 1.0 in the freeze plan.

## 4. Domain values, enum values and errors

- `GateOutcome`: `PASS`, `FAIL`, `ERROR`.
- `CheckState`: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `NOT_RUN`.
- `ExitCode`: `SUCCESS=0`, `VERIFICATION_FAILED=1`, `INVALID_INPUT=2`, `EXECUTION_ERROR=3`, `INTEGRITY_ERROR=4`, `INTERNAL_ERROR=5`.
- `ChangeClass`: `compatible`, `additive`, `breaking`, `unclassified`.
- `DifferenceClass`: `contract-breaking`, `request-transport-error`, `output-structure-change`, `numeric-divergence`, `within-tolerance-change`, `unclassified`, `identical`.

Exported expected errors include `InferSealError` as the base, plus `HttpStatusError` and `UnsupportedCapabilityError`. Other implementation exception subtypes derive from `InferSealError`, but are not individually part of the current explicit public export list. Applications that need a stable catch-all should catch `InferSealError`.

The current exported report/value dataclasses are declared frozen. The `1.0.0` candidate contract preserves frozen attribute assignment and tuple-valued collections. The root `Mapping` fields on `GateReport` and `ReplayCapsule.manifest` are defensively copied and exposed through read-only mapping proxies; nested mapping/list values are not recursively frozen and must be treated as read-only by consumers. APIs returning dictionaries (`build_contract_draft`, `export_capsule`, `verify_gate_receipt`) return detached JSON-compatible documents; caller edits do not mutate InferSeal internal state. Six dataclasses that can contain mappings or open-ended JSON values (`ContractDifference`, `ContractDiff`, `ComparisonReport`, `GateReport`, `ReplayCapsule`, `ReplayReport`) are explicitly unhashable. The remaining immutable value dataclasses are hashable when their typed fields are valid hashable values. Constructor signatures, field order/types, equality and hashability are snapshot-tested.

## 5. CLI boundary

The CLI entry point is `inferseal` / `python -m inferseal`. It is specified separately in [CLI_SPECIFICATION.md](CLI_SPECIFICATION.md). The current command tree is `discover` (`inspect` alias), `contract freeze`, `contract diff`, `test`, `benchmark`, `compare`, `gate`, `verify`, `capsule export`, `capsule verify` and `replay`. Every leaf command supports `--format human|json`. Stable exit-code values and the `inferseal.cli-error.v1` envelope are part of the candidate 1.0 surface.

Python library functions do not call `sys.exit`; exit-code mapping belongs to the CLI adapter.

## 6. Versioned configuration and evidence schemas

The Phase 9 candidate packages **19 JSON Schema Draft 2020-12 resources** under `inferseal/schemas/`. The `0.5.0` release has 13 of these resources; the six additional result schemas listed below are Phase 9 additions and are not represented as contents of the already-published wheel.

The registry covers: `inferseal.target.v1`, `inferseal.policy.v1`, `inferseal.suite.v1`, `inferseal.contract-draft.v1`, `inferseal.contract-lock.v1`, `inferseal.contract-diff.v1`, `inferseal.contract-freeze-result.v1`, `inferseal.discovery.v1`, `inferseal.golden-test-report.v1`, `inferseal.benchmark-report.v1`, `inferseal.comparison-report.v1`, `inferseal.gate-command-result.v1`, `inferseal.gate-receipt.v1`, `inferseal.receipt-verification.v1`, `inferseal.capsule.v1`, `inferseal.capsule-export-result.v1`, `inferseal.capsule-verification.v1`, `inferseal.capsule-replay-report.v1` and `inferseal.cli-error.v1`.

The schema inventory, format roles, source mapping and compatibility policy are documented in [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md). The JSONL suite schema validates individual header/case lines; stream ordering, line/file limits, UTF-8 handling and unique case IDs are enforced by the loader. Object schemas reject undeclared properties unless they are explicitly extensible.

The published `0.5.0` package contains the original 13 resources. The current `1.0.0` candidate contains all 19 resources. Six result schemas added on the Phase 9 branch close previously undocumented, versioned JSON result envelopes. The candidate's validator checks every schema against the Draft 2020-12 meta-schema and validates representative output fixtures.

The `v1` suffix is the data-contract version and is independent of the package version. The intended `1.x` line freezes these v1 IDs and meanings; incompatible contract changes must use a new schema ID/version rather than silently changing the meaning of an existing v1 field.

## 7. Observable side effects and security boundaries

- Discovery is read-only and sends GET requests only.
- Golden testing, benchmarking, comparison, gate and replay send inference POST requests only when explicitly invoked; requests are sequential and not automatically retried.
- Offline receipt and capsule verification performs no endpoint/network request.
- Credentials are referenced by environment variable name and must not be embedded in target URLs/configuration; diagnostic output must redact them.
- Remote non-loopback targets require HTTPS with certificate validation. Cleartext HTTP is limited to loopback and cannot carry credentials.
- Target request/response sizes and network timeouts are bounded by the current `TargetConfig` validation rules.
- Runtime dependencies remain Python Standard Library only.
- Hashes provide content integrity; gate receipts and replay capsules do not authenticate their creator. PyPI publish attestations authenticate the configured Trusted Publisher identity for uploaded release files, which is a separate supply-chain statement.

## 8. Compatibility path to 1.0

The pre-1.0 interface may evolve with release notes. Before `1.0.0`, Phase 9 must approve the exact top-level and `inferseal.public_api` export surface, function signatures, public value fields, exception guarantees, CLI commands/options/exit codes, schema-v1 contracts and Python support range. The candidate branch now carries executable snapshots for both export lists, 22 complete public function signatures (parameter and return annotations, kinds and defaults), 23 dataclass constructor signatures and field orders/types, equality/frozen/hashability semantics, enum/error contracts and CLI options/defaults. Final freeze requires review and exact-tag cross-platform execution of these tests.

The intended policy is that `1.x` releases remain backward compatible; breaking Python API, CLI semantics or v1 data-contract changes require a new major version or a separately versioned schema contract. See [V1_COMPATIBILITY_AND_FREEZE_PLAN.md](V1_COMPATIBILITY_AND_FREEZE_PLAN.md).
