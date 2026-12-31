# InferSeal Python API Specification

- Document ID: IG-API-001
- Version: 0.1.0-draft
- Status: DRAFT — names/signatures are provisional until implementation review

## 1. API goals

The Python API must provide the same verification semantics as the CLI without shelling out to the command. Public objects should be typed, explicit, composable and independent of ML frameworks.

## 2. Proposed top-level interface

Illustrative target API:

```python
from inferseal import InferSeal, TargetConfig, Policy

client = InferSeal.from_config("target.json")
inspection = client.inspect()
report = client.run(
    suite="golden.jsonl",
    policy="policy.json",
    contract="contract.lock.json",
)

if report.outcome != "PASS":
    raise RuntimeError(f"Inference gate: {report.outcome}")
```

The exact return types and method names will be finalized with implementation. API objects must not expose credential values after resolution.

## 3. Proposed public concepts

- `InferSeal`: entry point/facade for configured verification use cases.
- `TargetConfig`: endpoint and safe transport settings.
- `ModelSignature`: normalized protocol metadata.
- `ContractLock`: approved interface snapshot and fingerprint.
- `TestSuite` / `TestCase`: typed test vectors.
- `Policy`: explicit required checks and thresholds.
- `CheckResult`: one observable check and its state.
- `GateReport`: immutable outcome plus report data.
- `GateOutcome`: enum-like PASS, FAIL, ERROR.
- `InferSealError`: typed safe exception hierarchy.

## 4. API rules

- Public methods must not call `sys.exit`.
- CLI exit-code mapping belongs only to the CLI adapter.
- Network access is explicit and occurs only when an operation is invoked.
- File writing must be explicit; inspect/test APIs should be able to return in-memory reports.
- The API must not import optional ML packages or execute user-provided functions.
- Public data classes should be immutable where practical.
- All external inputs must pass the same validators as CLI inputs.
- All exceptions crossing the public boundary must be documented and safe to display.

## 5. Compatibility

Before 1.0, signatures may evolve with release notes. At 1.0, the supported public API will be declared. Breaking changes after 1.0 require a major version; deprecations require a documented transition period.


## Phase 3 Python API

The supported Phase 3 surface is exported from `inferseal.public_api`:

- Contract locks: `build_contract_lock`, `contract_fingerprint`, `diff_contract`, `load_contract_lock`, `write_contract_lock`, `ContractLock`, `ContractDiff`, `ContractDifference`, `ChangeClass`.
- Golden execution: `run_golden_suite`, `GoldenSuiteReport`, `GoldenCaseResult`.
- Explicit unsupported JSON datatype signals: `UnsupportedCapabilityError`.

Lock output uses exclusive-create semantics and `diff_contract` never mutates the lock. Golden execution is sequential, performs one POST per case with no automatic retry, and returns case-level PASS/FAIL/ERROR values. The supported JSON datatype allowlist and numeric tolerance semantics are defined in ADR-0016 and `FOUNDATION_API.md`.


## Phase 4 Python API

The supported Phase 4 surface is exported from `inferseal.public_api`:

- Benchmarking: `run_benchmark`, `nearest_rank_percentile`, `BenchmarkReport`. The runner is sequential and budgeted; the report distinguishes client-observed request latency from server compute time.
- Differential comparison: `compare_suite`, `ComparisonReport`, `CaseComparison`, `TensorDifference`, `DifferenceClass`. The baseline receives each case before the candidate; both receive the same request ID and JSON input representation.

`benchmark-report.v1` and `comparison-report.v1` are versioned schema resources. Comparison reports deliberately exclude raw tensor payload values and do not infer causal explanations. Numeric differences retain exact integer subtraction for INT/UINT tensors and use the explicit `atol + rtol * abs(baseline)` threshold. CLI comparison reports are written with exclusive-create semantics; a terminal detail limit does not truncate the saved JSON evidence.


## Phase 5 Python API

The Phase 5 application surface is exported from `inferseal.public_api`: `run_gate`, `GateReport` and `verify_gate_receipt`. A gate uses the versioned `Policy`, emits one `CheckResult` per required check plus a deterministic coverage ledger, and creates `inferseal.gate-receipt.v1`. `GateReport.to_receipt()` returns the self-hashed canonical receipt document; persist it with the exclusive-create report writer.

`verify_gate_receipt(path, policy_path=..., target_path=..., suite_path=..., contract_lock_path=..., baseline_target_path=...)` is strictly offline. It always validates structure, coverage semantics and receipt self-hash; any supplied original file is normalized/redacted and fingerprinted again. It does not attest to model accuracy or correctness.


## Phase 6 Python API

The Phase 6 public surface is exported from `inferseal.public_api`: `export_capsule`, `load_capsule`, `verify_capsule`, `ReplayCapsule`, `CapsuleVerification`, `replay_capsule` and `ReplayReport`. Capsule creation consumes explicit suite cases, a validated policy and a reviewed contract lock. Verification is offline and returns `endpoint_contacted=false`; replay takes a separate explicit `TargetConfig`, verifies discovery and contract compatibility before any inference POST, and then uses the existing sequential golden runner. No target or credential configuration is loaded from the capsule.

The versioned schema resources are `capsule-manifest.v1`, `capsule-verification.v1` and `capsule-replay-report.v1`. ZIP integrity hashes do not authenticate the creator.
