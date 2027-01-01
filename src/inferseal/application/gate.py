"""Policy-driven gate evaluation and proof-carrying execution receipt."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from types import MappingProxyType
from typing import Any

from inferseal import __version__
from inferseal.application.benchmarking import (
    MAX_BENCHMARK_DURATION_SECONDS,
    MAX_BENCHMARK_REQUESTS,
    MAX_WARMUP_REQUESTS,
    run_benchmark,
)
from inferseal.application.comparison import _compare_suite_with_deadline
from inferseal.application.contract_lock import (
    ChangeClass,
    diff_contract,
    load_contract_lock,
)
from inferseal.application.discovery import DiscoveryReport, discover_target
from inferseal.application.golden_testing import _run_golden_suite_with_deadline
from inferseal.configuration.target import TargetConfig
from inferseal.domain.checks import CheckResult, calculate_coverage
from inferseal.domain.errors import (
    ConfigurationError,
    InferSealError,
    InternalError,
    ValidationError,
)
from inferseal.domain.outcomes import CheckState, GateCoverage, GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.test_cases import TestCase
from inferseal.evidence.canonical_json import CANONICALIZATION_ID, canonical_sha256
from inferseal.evidence.input_fingerprints import (
    input_fingerprints,
    policy_document,
    redacted_target_document,
)

CHECK_ENDPOINT_DISCOVERY = "endpoint.discovery"
CHECK_CONTRACT_LOCK = "contract.lock"
CHECK_GOLDEN_SUITE = "golden.suite"
CHECK_LATENCY_BENCHMARK = "latency.benchmark"
CHECK_DIFFERENTIAL_COMPARISON = "differential.comparison"
SUPPORTED_GATE_CHECKS = frozenset(
    {
        CHECK_ENDPOINT_DISCOVERY,
        CHECK_CONTRACT_LOCK,
        CHECK_GOLDEN_SUITE,
        CHECK_LATENCY_BENCHMARK,
        CHECK_DIFFERENTIAL_COMPARISON,
    }
)
MAX_GATE_CHECKS = 64
RECEIPT_SCHEMA = "inferseal.gate-receipt.v1"
RECEIPT_SCHEMA_V2 = "inferseal.gate-receipt.v2"
RECEIPT_STATEMENT = (
    "This receipt attests only to the recorded checks, coverage and integrity "
    "of these inputs. It is not a guarantee of universal model correctness, "
    "accuracy, safety or fitness for purpose."
)


def _redact_detail(value: object, key: str = "") -> object:
    """Remove credential/config-path fields from nested sub-reports."""
    normalized = key.casefold().replace("-", "_")
    if any(
        marker in normalized
        for marker in (
            "secret",
            "token",
            "password",
            "authorization",
            "api_key",
            "credential",
            "auth_env",
            "ca_bundle",
        )
    ):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            str(child_key): _redact_detail(child_value, str(child_key))
            for child_key, child_value in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact_detail(item) for item in value]
    return value


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _state_from_outcome(outcome: GateOutcome) -> CheckState:
    return {
        GateOutcome.PASS: CheckState.PASS,
        GateOutcome.FAIL: CheckState.FAIL,
        GateOutcome.ERROR: CheckState.ERROR,
    }[outcome]


def _check_to_document(result: CheckResult) -> dict[str, object]:
    item: dict[str, object] = {
        "check_id": result.check_id,
        "category": result.category,
        "state": result.state.value,
        "required": result.required,
        "summary": result.summary,
    }
    if result.diagnostic_code is not None:
        item["diagnostic_code"] = result.diagnostic_code
    return item


def _coverage_document(
    required_ids: Sequence[str],
    results: tuple[CheckResult, ...],
    coverage: GateCoverage,
) -> dict[str, object]:
    by_id = {item.check_id: item for item in results}
    ledger: list[dict[str, object]] = []
    for check_id in required_ids:
        result = by_id.get(check_id)
        if result is None:
            row: dict[str, object] = {
                "check_id": check_id,
                "category": check_id.split(".", 1)[0],
                "state": CheckState.NOT_RUN.value,
                "required": True,
                "summary": "Required check was not executed",
                "reason": "No check result was recorded",
            }
        else:
            row = _check_to_document(result)
            if result.state in {CheckState.SKIPPED, CheckState.NOT_RUN}:
                row["reason"] = result.summary
        ledger.append(row)
    return {
        "required_total": coverage.required_total,
        "passed": coverage.passed,
        "failed": coverage.failed,
        "errored": coverage.errored,
        "skipped": coverage.skipped,
        "not_run": coverage.not_run,
        "ledger": ledger,
    }


def _gate_outcome(
    policy: Policy, coverage: GateCoverage, results: tuple[CheckResult, ...]
) -> GateOutcome:
    states = {item.state for item in results if item.required}
    if coverage.not_run or CheckState.NOT_RUN in states:
        return GateOutcome.ERROR
    if CheckState.ERROR in states:
        return GateOutcome.ERROR
    if CheckState.SKIPPED in states:
        return (
            GateOutcome.FAIL
            if policy.skipped_check_behavior == "FAIL"
            else GateOutcome.ERROR
        )
    if CheckState.FAIL in states:
        return GateOutcome.FAIL
    if coverage.required_total == 0 or coverage.passed != coverage.required_total:
        return GateOutcome.ERROR
    return GateOutcome.PASS


@dataclass(frozen=True, slots=True)
class GateReport:
    """Complete immutable gate evaluation with its generated integrity receipt."""

    # Mapping fields are shallow read-only values, not hash-stable state.
    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(self, "details", MappingProxyType(dict(self.details)))
        object.__setattr__(
            self, "fingerprints", MappingProxyType(dict(self.fingerprints))
        )
        object.__setattr__(
            self, "run_parameters", MappingProxyType(dict(self.run_parameters))
        )

    outcome: GateOutcome
    policy: Policy
    target: TargetConfig
    results: tuple[CheckResult, ...]
    details: Mapping[str, object]
    coverage: GateCoverage
    fingerprints: Mapping[str, str | None]
    discovery: DiscoveryReport | None
    started_at: str
    completed_at: str
    elapsed_seconds: float
    run_parameters: Mapping[str, object]

    def to_receipt(self) -> dict[str, object]:
        coverage_document = _coverage_document(
            self.policy.required_checks, self.results, self.coverage
        )
        target_document = redacted_target_document(self.target)
        receipt_schema = (
            RECEIPT_SCHEMA
            if target_document["schema_version"] == "inferseal.target-fingerprint.v1"
            else RECEIPT_SCHEMA_V2
        )
        receipt: dict[str, object] = {
            "schema_version": receipt_schema,
            "outcome": self.outcome.value,
            "statement": RECEIPT_STATEMENT,
            "inferseal": {
                "version": __version__,
                "started_at": self.started_at,
                "completed_at": self.completed_at,
                "elapsed_seconds": round(self.elapsed_seconds, 6),
            },
            "target": {
                **target_document,
                "server_metadata": (
                    None
                    if self.discovery is None
                    else _redact_detail(self.discovery.to_dict().get("server_metadata"))
                ),
            },
            "policy": policy_document(self.policy),
            "run_parameters": dict(self.run_parameters),
            "checks": [_check_to_document(item) for item in self.results],
            "coverage": coverage_document,
            "details": _redact_detail(dict(self.details)),
            "summary": {
                "outcome": self.outcome.value,
                "required_total": self.coverage.required_total,
                "passed": self.coverage.passed,
                "failed": self.coverage.failed,
                "errored": self.coverage.errored,
                "skipped": self.coverage.skipped,
                "not_run": self.coverage.not_run,
                "check_result_count": len(self.results),
            },
            "input_fingerprints": dict(self.fingerprints),
            "semantics": {
                "receipt_claim": "recorded-execution-coverage-and-integrity-only",
                "universal_model_correctness_claimed": False,
                "accuracy_claimed": False,
                "endpoint_rechecked_during_verify": False,
            },
            "integrity": {
                "algorithm": "sha256",
                "canonicalization": CANONICALIZATION_ID,
                # Added after canonical hashing to avoid a self-referential digest.
            },
        }
        digest = canonical_sha256(receipt)
        integrity = receipt["integrity"]
        if not isinstance(integrity, dict):
            raise InternalError("Receipt integrity section is not an object")
        integrity["receipt_sha256"] = digest
        return receipt


def _run_gate_with_deadline(
    target: TargetConfig,
    policy: Policy,
    *,
    suite: tuple[TestCase, ...] | None = None,
    contract_lock_path: Path | None = None,
    baseline_target: TargetConfig | None = None,
    skip_checks: Sequence[str] = (),
    benchmark_requests: int = 100,
    benchmark_warmups: int = 10,
    benchmark_max_duration_seconds: float = 300.0,
    environ: Mapping[str, str] | None = None,
    deadline: float | None = None,
) -> tuple[GateReport, dict[str, object], dict[str, int]]:
    """Run checks with an optional monotonic deadline for profile execution."""
    if len(policy.required_checks) > MAX_GATE_CHECKS:
        raise ConfigurationError(
            f"Policy exceeds the maximum of {MAX_GATE_CHECKS} checks"
        )
    skips = tuple(skip_checks)
    if len(skips) != len(set(skips)):
        raise ConfigurationError("skip_checks values must be unique")
    unexpected_skips = set(skips) - set(policy.required_checks)
    if unexpected_skips:
        raise ConfigurationError(
            "Only policy-required checks may be skipped: "
            + ", ".join(sorted(unexpected_skips))
        )
    if suite is not None and not suite:
        raise ConfigurationError("A supplied golden suite must contain cases")
    if (
        type(benchmark_requests) is not int
        or not 1 <= benchmark_requests <= MAX_BENCHMARK_REQUESTS
    ):
        raise ValidationError(
            f"benchmark_requests must be between 1 and {MAX_BENCHMARK_REQUESTS}"
        )
    if (
        type(benchmark_warmups) is not int
        or not 0 <= benchmark_warmups <= MAX_WARMUP_REQUESTS
    ):
        raise ValidationError(
            f"benchmark_warmups must be between 0 and {MAX_WARMUP_REQUESTS}"
        )
    if (
        type(benchmark_max_duration_seconds) not in (int, float)
        or not 0.01 <= benchmark_max_duration_seconds <= MAX_BENCHMARK_DURATION_SECONDS
    ):
        raise ValidationError(
            f"benchmark_max_duration_seconds must be between 0.01 and {MAX_BENCHMARK_DURATION_SECONDS}"
        )

    started_clock = monotonic()
    started_at = _utc_now()
    results: list[CheckResult] = []
    details: dict[str, object] = {}
    profile_started: dict[str, list[str]] = {
        "gate.golden": [],
        "gate.comparison": [],
    }
    profile_not_run: dict[str, list[str]] = {
        "gate.golden": [],
        "gate.comparison": [],
    }
    profile_requests: dict[str, int] = {
        "gate.golden": 0,
        "gate.comparison": 0,
    }
    discovery: DiscoveryReport | None = None
    lock_document: dict[str, Any] | None = None
    lock = None
    lock_error: InferSealError | None = None
    if contract_lock_path is not None:
        try:
            lock = load_contract_lock(contract_lock_path)
            lock_document = lock.to_dict()
        except InferSealError as exc:
            lock_error = exc

    def get_discovery() -> DiscoveryReport:
        nonlocal discovery
        if discovery is None:
            discovery = discover_target(target, environ=environ)
            details["endpoint.discovery"] = discovery.to_dict()
        return discovery

    def add(
        check_id: str,
        category: str,
        state: CheckState,
        summary: str,
        diagnostic_code: str | None = None,
    ) -> None:
        results.append(
            CheckResult(
                check_id=check_id,
                category=category,
                state=state,
                required=True,
                summary=summary,
                diagnostic_code=diagnostic_code,
            )
        )

    for check_index, check_id in enumerate(policy.required_checks):
        if any(item.check_id == check_id for item in results):
            continue
        if deadline is not None and monotonic() >= deadline:
            add(
                check_id,
                check_id.split(".", 1)[0],
                CheckState.ERROR,
                "Profile duration budget was exhausted before this required check",
                "PROFILE_DURATION_BUDGET_EXCEEDED",
            )
            for remaining_id in policy.required_checks[check_index + 1 :]:
                add(
                    remaining_id,
                    remaining_id.split(".", 1)[0],
                    CheckState.NOT_RUN,
                    "Required check was not started because the profile duration budget was exhausted",
                    "PROFILE_DURATION_BUDGET_EXCEEDED",
                )
            break
        if check_id in skips:
            add(
                check_id,
                check_id.split(".", 1)[0],
                CheckState.SKIPPED,
                "Skipped explicitly by the operator",
                "CHECK_SKIPPED_BY_OPERATOR",
            )
            continue
        if check_id not in SUPPORTED_GATE_CHECKS:
            state = (
                CheckState.FAIL
                if policy.unsupported_check_behavior == "FAIL"
                else CheckState.ERROR
            )
            add(
                check_id,
                "unsupported",
                state,
                "Policy requires a check ID that this InferSeal version does not support",
                "CHECK_UNSUPPORTED",
            )
            continue

        try:
            if check_id == CHECK_ENDPOINT_DISCOVERY:
                report = get_discovery()
                add(
                    check_id,
                    "discovery",
                    _state_from_outcome(report.outcome),
                    f"Endpoint discovery completed with {report.outcome.value}",
                    None
                    if report.outcome is GateOutcome.PASS
                    else "DISCOVERY_NOT_PASS",
                )
            elif check_id == CHECK_CONTRACT_LOCK:
                if contract_lock_path is None:
                    add(
                        check_id,
                        "contract",
                        CheckState.SKIPPED,
                        "No contract lock was supplied",
                        "CONTRACT_LOCK_NOT_SUPPLIED",
                    )
                elif lock_error is not None:
                    add(
                        check_id,
                        "contract",
                        CheckState.ERROR,
                        "Contract lock could not be validated",
                        lock_error.diagnostic_code,
                    )
                elif lock is None:
                    add(
                        check_id,
                        "contract",
                        CheckState.ERROR,
                        "Contract lock could not be loaded",
                        "CONTRACT_LOCK_LOAD_FAILED",
                    )
                else:
                    live_discovery = get_discovery()
                    if live_discovery.model_signature is None:
                        add(
                            check_id,
                            "contract",
                            CheckState.SKIPPED,
                            "Live model signature is unavailable because discovery did not complete",
                            "LIVE_SIGNATURE_UNAVAILABLE",
                        )
                    else:
                        contract_diff = diff_contract(
                            lock, live_discovery.model_signature
                        )
                        details[check_id] = contract_diff.to_dict()
                        state = {
                            ChangeClass.COMPATIBLE: CheckState.PASS,
                            ChangeClass.ADDITIVE: CheckState.PASS,
                            ChangeClass.BREAKING: CheckState.FAIL,
                            ChangeClass.UNCLASSIFIED: CheckState.ERROR,
                        }[contract_diff.classification]
                        add(
                            check_id,
                            "contract",
                            state,
                            f"Contract lock comparison completed with {contract_diff.classification.value}",
                            None
                            if state is CheckState.PASS
                            else "CONTRACT_DIFF_NOT_PASS",
                        )
            elif check_id == CHECK_GOLDEN_SUITE:
                if suite is None:
                    add(
                        check_id,
                        "golden",
                        CheckState.SKIPPED,
                        "No golden suite was supplied",
                        "GOLDEN_SUITE_NOT_SUPPLIED",
                    )
                else:
                    try:
                        golden_report, started_ids, not_run_ids, requests = (
                            _run_golden_suite_with_deadline(
                                target,
                                suite,
                                policy=policy,
                                environ=environ,
                                deadline=deadline,
                            )
                        )
                    except InferSealError:
                        profile_not_run["gate.golden"].extend(
                            case.case_id for case in suite
                        )
                        raise
                    profile_started["gate.golden"].extend(started_ids)
                    profile_not_run["gate.golden"].extend(not_run_ids)
                    profile_requests["gate.golden"] += requests
                    details[check_id] = golden_report.to_dict()
                    incomplete = bool(not_run_ids)
                    state = (
                        CheckState.ERROR
                        if incomplete
                        else _state_from_outcome(golden_report.outcome)
                    )
                    add(
                        check_id,
                        "golden",
                        state,
                        (
                            "Golden suite stopped at the profile duration budget; "
                            f"{len(not_run_ids)} selected case(s) were not run"
                            if incomplete
                            else f"Golden suite completed: {golden_report.passed} passed, {golden_report.failed} failed, {golden_report.errored} errored"
                        ),
                        "PROFILE_DURATION_BUDGET_EXCEEDED"
                        if incomplete
                        else None
                        if golden_report.outcome is GateOutcome.PASS
                        else "GOLDEN_SUITE_NOT_PASS",
                    )
            elif check_id == CHECK_LATENCY_BENCHMARK:
                if suite is None:
                    add(
                        check_id,
                        "benchmark",
                        CheckState.SKIPPED,
                        "No golden suite was supplied for benchmark input selection",
                        "BENCHMARK_SUITE_NOT_SUPPLIED",
                    )
                else:
                    effective_benchmark_duration = benchmark_max_duration_seconds
                    if deadline is not None:
                        remaining = deadline - monotonic()
                        if remaining < 0.01:
                            add(
                                check_id,
                                "benchmark",
                                CheckState.ERROR,
                                "Profile duration budget was exhausted before the benchmark started",
                                "PROFILE_DURATION_BUDGET_EXCEEDED",
                            )
                            continue
                        effective_benchmark_duration = min(
                            benchmark_max_duration_seconds, remaining
                        )
                    benchmark_report = run_benchmark(
                        target,
                        suite[0],
                        request_count=benchmark_requests,
                        warmup_count=benchmark_warmups,
                        max_duration_seconds=effective_benchmark_duration,
                        environ=environ,
                    )
                    details[check_id] = benchmark_report.to_dict()
                    if benchmark_report.outcome is not GateOutcome.PASS:
                        state = CheckState.ERROR
                        diagnostic = (
                            benchmark_report.diagnostic_code or "BENCHMARK_NOT_PASS"
                        )
                    elif (
                        len(benchmark_report.completed_samples_ns)
                        < policy.minimum_benchmark_samples
                    ):
                        state = CheckState.ERROR
                        diagnostic = "BENCHMARK_SAMPLE_MINIMUM_NOT_MET"
                    else:
                        state = CheckState.PASS
                        diagnostic = None
                    add(
                        check_id,
                        "benchmark",
                        state,
                        f"Benchmark completed {len(benchmark_report.completed_samples_ns)}/{benchmark_requests} measured samples; policy minimum is {policy.minimum_benchmark_samples}",
                        diagnostic,
                    )
            elif check_id == CHECK_DIFFERENTIAL_COMPARISON:
                if suite is None or baseline_target is None:
                    add(
                        check_id,
                        "comparison",
                        CheckState.SKIPPED,
                        "Differential comparison requires both a golden suite and --baseline-target",
                        "COMPARISON_INPUTS_NOT_SUPPLIED",
                    )
                else:
                    try:
                        comparison_report, started_ids, not_run_ids, requests = (
                            _compare_suite_with_deadline(
                                baseline_target,
                                target,
                                suite,
                                atol=policy.atol,
                                rtol=policy.rtol,
                                environ=environ,
                                deadline=deadline,
                            )
                        )
                    except InferSealError:
                        profile_not_run["gate.comparison"].extend(
                            case.case_id for case in suite
                        )
                        raise
                    profile_started["gate.comparison"].extend(started_ids)
                    profile_not_run["gate.comparison"].extend(not_run_ids)
                    profile_requests["gate.comparison"] += requests
                    details[check_id] = comparison_report.to_dict()
                    incomplete = bool(not_run_ids)
                    state = (
                        CheckState.ERROR
                        if incomplete
                        else _state_from_outcome(comparison_report.outcome)
                    )
                    add(
                        check_id,
                        "comparison",
                        state,
                        (
                            "Differential comparison stopped at the profile duration budget; "
                            f"{len(not_run_ids)} selected case(s) were not run"
                            if incomplete
                            else f"Differential comparison completed with {comparison_report.outcome.value}"
                        ),
                        "PROFILE_DURATION_BUDGET_EXCEEDED"
                        if incomplete
                        else None
                        if comparison_report.outcome is GateOutcome.PASS
                        else "COMPARISON_NOT_PASS",
                    )
        except InferSealError as exc:
            add(
                check_id,
                check_id.split(".", 1)[0],
                CheckState.ERROR,
                f"Required check could not be completed ({exc.diagnostic_code})",
                exc.diagnostic_code,
            )
        except Exception:
            add(
                check_id,
                check_id.split(".", 1)[0],
                CheckState.ERROR,
                "Required check stopped because of an internal error",
                InternalError.diagnostic_code,
            )

    result_tuple = tuple(results)
    coverage = calculate_coverage(policy.required_checks, result_tuple)
    outcome = _gate_outcome(policy, coverage, result_tuple)
    completed_at = _utc_now()
    elapsed_seconds = max(0.0, monotonic() - started_clock)
    fingerprints = input_fingerprints(
        policy=policy,
        target=target,
        suite=suite,
        contract_lock_document=lock_document,
        baseline_target=baseline_target,
    )
    gate_report = GateReport(
        outcome=outcome,
        policy=policy,
        target=target,
        results=result_tuple,
        details=details,
        coverage=coverage,
        fingerprints=fingerprints,
        discovery=discovery,
        started_at=started_at,
        completed_at=completed_at,
        elapsed_seconds=elapsed_seconds,
        run_parameters={
            "skip_checks": list(skips),
            "benchmark_requests": benchmark_requests,
            "benchmark_warmups": benchmark_warmups,
            "benchmark_max_duration_seconds": benchmark_max_duration_seconds,
            "suite_case_count": 0 if suite is None else len(suite),
            "contract_lock_supplied": contract_lock_path is not None,
            "baseline_target_supplied": baseline_target is not None,
        },
    )
    progress = {
        operation: tuple(dict.fromkeys(case_ids))
        for operation, case_ids in profile_started.items()
    }
    not_run = {
        operation: tuple(dict.fromkeys(case_ids))
        for operation, case_ids in profile_not_run.items()
    }
    # The internal caller needs the case IDs and exact selected-case POST count;
    # the public wrapper intentionally exposes only the frozen GateReport type.
    return (
        gate_report,
        {
            "started_case_ids": progress,
            "not_run_case_ids": not_run,
        },
        profile_requests,
    )


def run_gate(
    target: TargetConfig,
    policy: Policy,
    *,
    suite: tuple[TestCase, ...] | None = None,
    contract_lock_path: Path | None = None,
    baseline_target: TargetConfig | None = None,
    skip_checks: Sequence[str] = (),
    benchmark_requests: int = 100,
    benchmark_warmups: int = 10,
    benchmark_max_duration_seconds: float = 300.0,
    environ: Mapping[str, str] | None = None,
) -> GateReport:
    """Run each required check in policy order and produce a fail-closed ledger."""
    report, _progress, _requests = _run_gate_with_deadline(
        target,
        policy,
        suite=suite,
        contract_lock_path=contract_lock_path,
        baseline_target=baseline_target,
        skip_checks=skip_checks,
        benchmark_requests=benchmark_requests,
        benchmark_warmups=benchmark_warmups,
        benchmark_max_duration_seconds=benchmark_max_duration_seconds,
        environ=environ,
    )
    return report
