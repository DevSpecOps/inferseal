"""Profile-aware wrappers around existing verification operations."""

from __future__ import annotations

import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from inferseal.application.comparison import _compare_suite_with_deadline
from inferseal.application.gate import (
    CHECK_DIFFERENTIAL_COMPARISON,
    CHECK_GOLDEN_SUITE,
    _run_gate_with_deadline,
)
from inferseal.application.golden_testing import _run_golden_suite_with_deadline
from inferseal.application.parity import _compare_capsule_matrix_with_deadline
from inferseal.application.profile_selection import select_profile_cases
from inferseal.application.profiled_execution import (
    ProfiledExecutionReport,
    ProfileOperationProgress,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ValidationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState
from inferseal.domain.policy import Policy
from inferseal.domain.test_cases import TestCase
from inferseal.domain.verification_profile import VerificationProfile
from inferseal.evidence.capsule import export_capsule, load_capsule


def _deadline(started: float, profile: VerificationProfile) -> float | None:
    if profile.max_duration_seconds is None:
        return None
    return started + profile.max_duration_seconds


def run_profiled_golden_suite(
    target: TargetConfig,
    suite: tuple[TestCase, ...],
    profile: VerificationProfile,
    *,
    policy: Policy | None = None,
    expected_signature: ModelSignature | None = None,
    environ: Mapping[str, str] | None = None,
) -> ProfiledExecutionReport:
    """Run a deterministic subset of golden cases under explicit profile budgets."""
    started = time.monotonic()
    selection = select_profile_cases(suite, profile, request_multiplier=1)
    report, started_ids, not_run_ids, requests = _run_golden_suite_with_deadline(
        target,
        selection.selected_cases,
        policy=policy,
        expected_signature=expected_signature,
        environ=environ,
        deadline=_deadline(started, profile),
    )
    elapsed = max(0.0, time.monotonic() - started)
    duration_exceeded = (
        profile.max_duration_seconds is not None
        and elapsed > profile.max_duration_seconds
    )
    return ProfiledExecutionReport(
        operation="test",
        selection=selection,
        execution_report=report.to_dict(),
        progress=(
            ProfileOperationProgress(
                operation="test",
                started_case_ids=started_ids,
                not_run_case_ids=not_run_ids,
                inference_requests_attempted=requests,
            ),
        ),
        elapsed_seconds=elapsed,
        duration_budget_exceeded=duration_exceeded,
    )


def compare_profiled_suite(
    baseline_target: TargetConfig,
    candidate_target: TargetConfig,
    suite: tuple[TestCase, ...],
    profile: VerificationProfile,
    *,
    atol: float = 0.0,
    rtol: float = 0.0,
    environ: Mapping[str, str] | None = None,
) -> ProfiledExecutionReport:
    """Compare a deterministic subset of cases against both endpoints."""
    started = time.monotonic()
    selection = select_profile_cases(suite, profile, request_multiplier=2)
    report, started_ids, not_run_ids, requests = _compare_suite_with_deadline(
        baseline_target,
        candidate_target,
        selection.selected_cases,
        atol=atol,
        rtol=rtol,
        environ=environ,
        deadline=_deadline(started, profile),
    )
    elapsed = max(0.0, time.monotonic() - started)
    duration_exceeded = (
        profile.max_duration_seconds is not None
        and elapsed > profile.max_duration_seconds
    )
    return ProfiledExecutionReport(
        operation="compare",
        selection=selection,
        execution_report=report.to_dict(),
        progress=(
            ProfileOperationProgress(
                operation="compare",
                started_case_ids=started_ids,
                not_run_case_ids=not_run_ids,
                inference_requests_attempted=requests,
            ),
        ),
        elapsed_seconds=elapsed,
        duration_budget_exceeded=duration_exceeded,
    )


def compare_profiled_capsule_matrix(
    capsule_path: Path,
    targets: Mapping[str, TargetConfig],
    profile: VerificationProfile,
    *,
    environ: Mapping[str, str] | None = None,
) -> ProfiledExecutionReport:
    """Select cases from a verified capsule and run an all-target parity matrix.

    A temporary deterministic capsule is generated from the selected cases so
    the existing parity pipeline still performs its complete offline integrity
    verification and all-target preflight before inference POSTs.
    """
    if not isinstance(targets, Mapping):
        raise ValidationError("Parity targets must be an insertion-ordered mapping")
    if not isinstance(capsule_path, Path):
        raise ValidationError("Capsule path must be a pathlib.Path")
    if not targets:
        raise ValidationError("At least one parity target is required")
    started = time.monotonic()
    capsule = load_capsule(capsule_path)
    selection = select_profile_cases(
        capsule.suite, profile, request_multiplier=len(targets)
    )
    deadline = _deadline(started, profile)
    with tempfile.TemporaryDirectory(prefix="inferseal-profiled-parity-") as directory:
        selected_capsule_path = Path(directory) / "selected.iscapsule"
        export_capsule(
            selected_capsule_path,
            suite=capsule.suite,
            case_ids=selection.selected_case_ids,
            policy=capsule.policy,
            contract_lock=capsule.contract_lock,
        )
        report, not_run_ids = _compare_capsule_matrix_with_deadline(
            selected_capsule_path,
            targets,
            environ=environ,
            deadline=deadline,
        )
    elapsed = max(0.0, time.monotonic() - started)
    duration_exceeded = (
        profile.max_duration_seconds is not None
        and elapsed > profile.max_duration_seconds
    )
    if report.requests_attempted == 0 and report.outcome.value != "PASS":
        not_run_ids = selection.selected_case_ids
    started_ids = tuple(
        case_id
        for case_id in selection.selected_case_ids
        if case_id not in set(not_run_ids)
    )
    return ProfiledExecutionReport(
        operation="parity",
        selection=selection,
        execution_report=report.to_dict(),
        progress=(
            ProfileOperationProgress(
                operation="parity",
                started_case_ids=started_ids,
                not_run_case_ids=not_run_ids,
                inference_requests_attempted=report.requests_attempted,
            ),
        ),
        elapsed_seconds=elapsed,
        duration_budget_exceeded=duration_exceeded,
        input_artifact_sha256=capsule.capsule_sha256,
    )


def run_profiled_gate(
    target: TargetConfig,
    policy: Policy,
    suite: tuple[TestCase, ...],
    profile: VerificationProfile,
    *,
    contract_lock_path: Path | None = None,
    baseline_target: TargetConfig | None = None,
    skip_checks: tuple[str, ...] = (),
    benchmark_requests: int = 100,
    benchmark_warmups: int = 10,
    benchmark_max_duration_seconds: float = 300.0,
    environ: Mapping[str, str] | None = None,
) -> ProfiledExecutionReport:
    """Run a policy gate with deterministic suite selection and a shared time budget."""
    golden_required = CHECK_GOLDEN_SUITE in policy.required_checks
    comparison_required = CHECK_DIFFERENTIAL_COMPARISON in policy.required_checks
    if not (golden_required or comparison_required):
        raise ValidationError(
            "A profiled gate requires golden.suite or differential.comparison in its policy"
        )
    if profile.minimum_gate_coverage is None:
        raise ValidationError(
            "A profiled gate requires an explicit minimum_gate_coverage floor "
            "in the verification profile"
        )
    started = time.monotonic()
    multiplier = int(golden_required) + 2 * int(comparison_required)
    selection = select_profile_cases(
        suite,
        profile,
        request_multiplier=multiplier,
        minimum_coverage_floor=profile.minimum_gate_coverage,
    )
    deadline = _deadline(started, profile)
    report, raw_progress, raw_requests = _run_gate_with_deadline(
        target,
        policy,
        suite=selection.selected_cases,
        contract_lock_path=contract_lock_path,
        baseline_target=baseline_target,
        skip_checks=skip_checks,
        benchmark_requests=benchmark_requests,
        benchmark_warmups=benchmark_warmups,
        benchmark_max_duration_seconds=benchmark_max_duration_seconds,
        environ=environ,
        deadline=deadline,
    )
    started_by_operation = cast(
        dict[str, tuple[str, ...]], raw_progress["started_case_ids"]
    )
    not_run_by_operation = cast(
        dict[str, tuple[str, ...]], raw_progress["not_run_case_ids"]
    )
    progress_items: list[ProfileOperationProgress] = []
    for check_id, operation in (
        (CHECK_GOLDEN_SUITE, "gate.golden"),
        (CHECK_DIFFERENTIAL_COMPARISON, "gate.comparison"),
    ):
        if check_id not in policy.required_checks:
            continue
        started_ids = started_by_operation.get(operation, ())
        not_run_ids = not_run_by_operation.get(operation, ())
        check_result = next(
            (item for item in report.results if item.check_id == check_id), None
        )
        if (
            not started_ids
            and not not_run_ids
            and (
                check_result is None
                or check_result.state in {CheckState.SKIPPED, CheckState.NOT_RUN}
                or check_result.diagnostic_code == "PROFILE_DURATION_BUDGET_EXCEEDED"
            )
        ):
            not_run_ids = selection.selected_case_ids
        progress_items.append(
            ProfileOperationProgress(
                operation=operation,
                started_case_ids=started_ids,
                not_run_case_ids=not_run_ids,
                inference_requests_attempted=raw_requests.get(operation, 0),
            )
        )
    elapsed = max(0.0, time.monotonic() - started)
    duration_exceeded = (
        profile.max_duration_seconds is not None
        and elapsed > profile.max_duration_seconds
    )
    return ProfiledExecutionReport(
        operation="gate",
        selection=selection,
        execution_report=report.to_receipt(),
        progress=tuple(progress_items),
        elapsed_seconds=elapsed,
        duration_budget_exceeded=duration_exceeded,
    )
