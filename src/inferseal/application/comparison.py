"""Deterministic baseline/candidate comparison and Differential Failure Atlas."""

from __future__ import annotations

import math
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum

from inferseal import __version__
from inferseal.application.contract_lock import (
    ChangeClass,
    ContractDiff,
    build_contract_lock,
    diff_contract,
)
from inferseal.application.discovery import DiscoveryReport, discover_target
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import (
    HttpStatusError,
    InferSealError,
    InternalError,
    TransportError,
    ValidationError,
)
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.tensors import TensorData, TensorPayload, TensorScalar
from inferseal.domain.test_cases import TestCase
from inferseal.protocols.client import create_inference_client
from inferseal.protocols.kserve_v2_rest import InferenceResponse


class DifferenceClass(StrEnum):
    """Evidence-backed comparison classifications; no causal claims."""

    CONTRACT_BREAKING = "contract-breaking"
    REQUEST_TRANSPORT_ERROR = "request-transport-error"
    OUTPUT_STRUCTURE_CHANGE = "output-structure-change"
    NUMERIC_DIVERGENCE = "numeric-divergence"
    WITHIN_TOLERANCE_CHANGE = "within-tolerance-change"
    UNCLASSIFIED = "unclassified"
    IDENTICAL = "identical"


@dataclass(frozen=True, slots=True)
class TensorDifference:
    """Bounded per-tensor diff, deliberately excluding raw values."""

    tensor_name: str
    classification: DifferenceClass
    summary: str
    mismatch_count: int = 0
    changed_count: int = 0
    baseline_datatype: str | None = None
    candidate_datatype: str | None = None
    baseline_shape: tuple[int, ...] | None = None
    candidate_shape: tuple[int, ...] | None = None
    atol: float = 0.0
    rtol: float = 0.0
    max_absolute_difference: int | float | None = None
    max_relative_difference: float | None = None
    max_absolute_index: str | None = None

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "tensor_name": self.tensor_name,
            "classification": self.classification.value,
            "summary": self.summary,
            "mismatch_count": self.mismatch_count,
            "changed_count": self.changed_count,
            "atol": self.atol,
            "rtol": self.rtol,
        }
        for key, item in (
            ("baseline_datatype", self.baseline_datatype),
            ("candidate_datatype", self.candidate_datatype),
            (
                "baseline_shape",
                None if self.baseline_shape is None else list(self.baseline_shape),
            ),
            (
                "candidate_shape",
                None if self.candidate_shape is None else list(self.candidate_shape),
            ),
            ("max_absolute_difference", self.max_absolute_difference),
            ("max_relative_difference", self.max_relative_difference),
            ("max_absolute_index", self.max_absolute_index),
        ):
            if item is not None:
                value[key] = item
        return value


@dataclass(frozen=True, slots=True)
class CaseComparison:
    """Outcome and bounded diagnostics for one shared golden request."""

    case_id: str
    state: CheckState
    classification: DifferenceClass
    summary: str
    baseline_status_code: int | None
    candidate_status_code: int | None
    baseline_diagnostic_code: str | None
    candidate_diagnostic_code: str | None
    differences: tuple[TensorDifference, ...]
    baseline_model_name: str | None = None
    candidate_model_name: str | None = None
    baseline_model_version: str | None = None
    candidate_model_version: str | None = None

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "case_id": self.case_id,
            "state": self.state.value,
            "classification": self.classification.value,
            "summary": self.summary,
            "differences": [item.to_dict() for item in self.differences],
        }
        for key, item in (
            ("baseline_status_code", self.baseline_status_code),
            ("candidate_status_code", self.candidate_status_code),
            ("baseline_diagnostic_code", self.baseline_diagnostic_code),
            ("candidate_diagnostic_code", self.candidate_diagnostic_code),
            ("baseline_model_name", self.baseline_model_name),
            ("candidate_model_name", self.candidate_model_name),
            ("baseline_model_version", self.baseline_model_version),
            ("candidate_model_version", self.candidate_model_version),
        ):
            if item is not None:
                value[key] = item
        return value


@dataclass(frozen=True, slots=True)
class ComparisonReport:
    """Two-endpoint comparison with signature drift and per-case evidence."""

    # ContractDiff may contain open-ended JSON metadata and is unhashable.
    __hash__ = None  # type: ignore[assignment]

    baseline_discovery: DiscoveryReport
    candidate_discovery: DiscoveryReport
    contract_diff: ContractDiff | None
    cases: tuple[CaseComparison, ...]
    elapsed_seconds: float
    atol: float
    rtol: float
    diagnostic_code: str | None = None
    error_summary: str | None = None

    @property
    def outcome(self) -> GateOutcome:
        if self.diagnostic_code is not None:
            return GateOutcome.ERROR
        if any(case.state is CheckState.ERROR for case in self.cases):
            return GateOutcome.ERROR
        if self.contract_diff is not None:
            if self.contract_diff.classification is ChangeClass.UNCLASSIFIED:
                return GateOutcome.ERROR
            if self.contract_diff.classification is ChangeClass.BREAKING:
                return GateOutcome.FAIL
        if any(case.state is CheckState.FAIL for case in self.cases):
            return GateOutcome.FAIL
        return GateOutcome.PASS

    @property
    def classification_counts(self) -> dict[str, int]:
        counts = {item.value: 0 for item in DifferenceClass}
        for case in self.cases:
            counts[case.classification.value] += 1
        return counts

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "schema_version": (
                "inferseal.comparison-report.v2"
                if self.baseline_discovery.target.protocol == "kserve-v2-grpc"
                or self.candidate_discovery.target.protocol == "kserve-v2-grpc"
                else "inferseal.comparison-report.v1"
            ),
            "inferseal_version": __version__,
            "outcome": self.outcome.value,
            "baseline": self.baseline_discovery.to_dict(),
            "candidate": self.candidate_discovery.to_dict(),
            "tolerances": {"atol": self.atol, "rtol": self.rtol},
            "summary": {
                "case_count": len(self.cases),
                "passed": sum(case.state is CheckState.PASS for case in self.cases),
                "failed": sum(case.state is CheckState.FAIL for case in self.cases),
                "errored": sum(case.state is CheckState.ERROR for case in self.cases),
                "classification_counts": self.classification_counts,
            },
            "cases": [case.to_dict() for case in self.cases],
            "semantics": {
                "request_order": "baseline-then-candidate-per-case",
                "same_request_id_and_input_serialization": True,
                "automatic_post_retries": False,
                "concurrency": 1,
                "causal_root_cause_claimed": False,
            },
            "elapsed_seconds": round(self.elapsed_seconds, 6),
        }
        if self.contract_diff is not None:
            value["contract_diff"] = self.contract_diff.to_dict()
        if self.diagnostic_code is not None:
            value["diagnostic_code"] = self.diagnostic_code
        if self.error_summary is not None:
            value["error"] = self.error_summary
        return value


def _flatten_indexed(
    value: TensorData, path: str = "$"
) -> Iterator[tuple[str, TensorScalar]]:
    if isinstance(value, tuple):
        for index, item in enumerate(value):
            yield from _flatten_indexed(item, f"{path}[{index}]")
    else:
        yield path, value


def _tensor_difference(
    baseline: TensorPayload,
    candidate: TensorPayload,
    *,
    atol: float,
    rtol: float,
) -> TensorDifference | None:
    if baseline.datatype != candidate.datatype or baseline.shape != candidate.shape:
        return TensorDifference(
            tensor_name=baseline.name,
            classification=DifferenceClass.OUTPUT_STRUCTURE_CHANGE,
            summary="Output datatype or shape differs between endpoints",
            baseline_datatype=baseline.datatype,
            candidate_datatype=candidate.datatype,
            baseline_shape=baseline.shape,
            candidate_shape=candidate.shape,
            atol=atol,
            rtol=rtol,
        )

    reference = tuple(_flatten_indexed(baseline.data))
    observed = tuple(_flatten_indexed(candidate.data))
    if len(reference) != len(observed):
        return TensorDifference(
            tensor_name=baseline.name,
            classification=DifferenceClass.OUTPUT_STRUCTURE_CHANGE,
            summary="Output element counts differ between endpoints",
            baseline_datatype=baseline.datatype,
            candidate_datatype=candidate.datatype,
            baseline_shape=baseline.shape,
            candidate_shape=candidate.shape,
            atol=atol,
            rtol=rtol,
        )

    numeric_datatypes = {
        "UINT8",
        "UINT16",
        "UINT32",
        "UINT64",
        "INT8",
        "INT16",
        "INT32",
        "INT64",
        "FP16",
        "BF16",
        "FP32",
        "FP64",
    }
    if baseline.datatype not in numeric_datatypes:
        changed = sum(
            left_value != right_value
            for (_, left_value), (_, right_value) in zip(
                reference, observed, strict=True
            )
        )
        if changed == 0:
            return None
        return TensorDifference(
            tensor_name=baseline.name,
            classification=DifferenceClass.UNCLASSIFIED,
            summary="Non-numeric output values differ; no numeric tolerance was applied",
            mismatch_count=changed,
            changed_count=changed,
            baseline_datatype=baseline.datatype,
            candidate_datatype=candidate.datatype,
            baseline_shape=baseline.shape,
            candidate_shape=candidate.shape,
            atol=atol,
            rtol=rtol,
        )

    mismatch_count = 0
    changed_count = 0
    max_absolute: int | float = -1
    max_relative: float | None = None
    max_absolute_index: str | None = None
    for (path, expected), (_, actual) in zip(reference, observed, strict=True):
        if type(expected) not in (int, float) or type(actual) not in (int, float):
            return TensorDifference(
                tensor_name=baseline.name,
                classification=DifferenceClass.UNCLASSIFIED,
                summary="Numeric datatype contains a non-numeric JSON value",
                mismatch_count=1,
                changed_count=1,
                baseline_datatype=baseline.datatype,
                candidate_datatype=candidate.datatype,
                baseline_shape=baseline.shape,
                candidate_shape=candidate.shape,
                atol=atol,
                rtol=rtol,
            )
        absolute: int | float
        if baseline.datatype in {
            "UINT8",
            "UINT16",
            "UINT32",
            "UINT64",
            "INT8",
            "INT16",
            "INT32",
            "INT64",
        }:
            # Preserve exact integer arithmetic for 64-bit values beyond 2**53.
            absolute_integer = abs(int(actual) - int(expected))
            absolute = absolute_integer
            relative = None if expected == 0 else absolute_integer / abs(int(expected))
        else:
            absolute = abs(float(actual) - float(expected))
            relative = None if expected == 0 else absolute / abs(float(expected))
        tolerance = atol + rtol * abs(float(expected))
        if absolute != 0:
            changed_count += 1
        if absolute > tolerance:
            mismatch_count += 1
        if absolute > max_absolute:
            max_absolute = absolute
            max_absolute_index = path
        if relative is not None and (max_relative is None or relative > max_relative):
            max_relative = relative

    if changed_count == 0:
        return None
    classification = (
        DifferenceClass.NUMERIC_DIVERGENCE
        if mismatch_count
        else DifferenceClass.WITHIN_TOLERANCE_CHANGE
    )
    return TensorDifference(
        tensor_name=baseline.name,
        classification=classification,
        summary=(
            "One or more output values exceed tolerance"
            if mismatch_count
            else "Output values differ but remain within configured tolerance"
        ),
        mismatch_count=mismatch_count,
        changed_count=changed_count,
        baseline_datatype=baseline.datatype,
        candidate_datatype=candidate.datatype,
        baseline_shape=baseline.shape,
        candidate_shape=candidate.shape,
        atol=atol,
        rtol=rtol,
        max_absolute_difference=max_absolute,
        max_relative_difference=max_relative,
        max_absolute_index=max_absolute_index,
    )


def _compare_outputs(
    baseline: InferenceResponse,
    candidate: InferenceResponse,
    *,
    atol: float,
    rtol: float,
) -> tuple[tuple[TensorDifference, ...], DifferenceClass, str]:
    if (baseline.model_name, baseline.model_version) != (
        candidate.model_name,
        candidate.model_version,
    ):
        return (
            (),
            DifferenceClass.UNCLASSIFIED,
            "Response model identity/version differs between endpoints",
        )
    baseline_outputs = {item.name: item for item in baseline.outputs}
    candidate_outputs = {item.name: item for item in candidate.outputs}
    differences: list[TensorDifference] = []
    missing = sorted(baseline_outputs.keys() - candidate_outputs.keys())
    added = sorted(candidate_outputs.keys() - baseline_outputs.keys())
    if missing or added:
        differences.append(
            TensorDifference(
                tensor_name="<outputs>",
                classification=DifferenceClass.OUTPUT_STRUCTURE_CHANGE,
                summary=f"Output tensor names differ (missing={missing}, added={added})",
                mismatch_count=len(missing) + len(added),
                atol=atol,
                rtol=rtol,
            )
        )
    for name in sorted(baseline_outputs.keys() & candidate_outputs.keys()):
        difference = _tensor_difference(
            baseline_outputs[name], candidate_outputs[name], atol=atol, rtol=rtol
        )
        if difference is not None:
            differences.append(difference)
    if not differences:
        return (), DifferenceClass.IDENTICAL, "Output tensors are identical"
    classes = {item.classification for item in differences}
    if DifferenceClass.OUTPUT_STRUCTURE_CHANGE in classes:
        classification = DifferenceClass.OUTPUT_STRUCTURE_CHANGE
        summary = "Output tensor structure differs between endpoints"
    elif DifferenceClass.NUMERIC_DIVERGENCE in classes:
        classification = DifferenceClass.NUMERIC_DIVERGENCE
        summary = "One or more numeric outputs diverge beyond configured tolerance"
    elif DifferenceClass.UNCLASSIFIED in classes:
        classification = DifferenceClass.UNCLASSIFIED
        summary = "Observed output differences are not covered by the numeric comparison profile"
    else:
        classification = DifferenceClass.WITHIN_TOLERANCE_CHANGE
        summary = "Outputs differ only within configured numeric tolerance"
    return tuple(differences), classification, summary


def _case_error(
    case: TestCase,
    *,
    baseline_error: InferSealError | None,
    candidate_error: InferSealError | None,
) -> CaseComparison:
    errors = tuple(
        error for error in (baseline_error, candidate_error) if error is not None
    )
    request_error = any(
        isinstance(error, (HttpStatusError, TransportError)) for error in errors
    )
    classification = (
        DifferenceClass.REQUEST_TRANSPORT_ERROR
        if request_error
        else DifferenceClass.UNCLASSIFIED
    )
    summary = (
        "At least one endpoint could not complete the inference request"
        if request_error
        else "At least one endpoint returned a response that could not be classified"
    )
    return CaseComparison(
        case_id=case.case_id,
        state=(
            CheckState.FAIL
            if any(getattr(error, "check_state", None) == "FAIL" for error in errors)
            else CheckState.ERROR
        ),
        classification=classification,
        summary=summary,
        baseline_status_code=(
            getattr(baseline_error, "status_code", None)
            if baseline_error is not None
            else 200
        ),
        candidate_status_code=(
            getattr(candidate_error, "status_code", None)
            if candidate_error is not None
            else 200
        ),
        baseline_diagnostic_code=(
            baseline_error.diagnostic_code if baseline_error is not None else None
        ),
        candidate_diagnostic_code=(
            candidate_error.diagnostic_code if candidate_error is not None else None
        ),
        differences=(),
    )


def _discovery_failure_classification(report: DiscoveryReport) -> DifferenceClass:
    request_diagnostics = {"HTTP_STATUS_NOT_SUCCESS", "TRANSPORT_FAILED"}
    if any(
        item.result.diagnostic_code in request_diagnostics for item in report.checks
    ):
        return DifferenceClass.REQUEST_TRANSPORT_ERROR
    return DifferenceClass.UNCLASSIFIED


def _compare_suite_with_deadline(
    baseline_target: TargetConfig,
    candidate_target: TargetConfig,
    suite: tuple[TestCase, ...],
    *,
    atol: float = 0.0,
    rtol: float = 0.0,
    environ: Mapping[str, str] | None = None,
    deadline: float | None = None,
) -> tuple[ComparisonReport, tuple[str, ...], tuple[str, ...], int]:
    """Compare cases sequentially, checking an optional deadline between cases."""
    if not suite:
        raise ValidationError("Comparison suite must contain at least one test case")
    case_ids = tuple(case.case_id for case in suite)
    if len(case_ids) != len(set(case_ids)):
        raise ValidationError("Comparison suite case_id values must be unique")
    for label, tolerance in (("atol", atol), ("rtol", rtol)):
        if type(tolerance) not in (int, float) or tolerance < 0:
            raise ValidationError(f"{label} must be a non-negative finite number")
        try:
            finite = math.isfinite(float(tolerance))
        except OverflowError:
            finite = False
        if not finite:
            raise ValidationError(f"{label} must be a non-negative finite number")

    started = time.monotonic()
    baseline_discovery = discover_target(baseline_target, environ=environ)
    candidate_discovery = discover_target(candidate_target, environ=environ)
    if (
        baseline_discovery.outcome is not GateOutcome.PASS
        or candidate_discovery.outcome is not GateOutcome.PASS
        or baseline_discovery.model_signature is None
        or candidate_discovery.model_signature is None
    ):
        discovery_classes = {
            _discovery_failure_classification(report)
            for report in (baseline_discovery, candidate_discovery)
            if report.outcome is not GateOutcome.PASS
        }
        discovery_classification = (
            DifferenceClass.REQUEST_TRANSPORT_ERROR
            if DifferenceClass.REQUEST_TRANSPORT_ERROR in discovery_classes
            else DifferenceClass.UNCLASSIFIED
        )
        failed_cases = tuple(
            CaseComparison(
                case_id=case.case_id,
                state=CheckState.ERROR,
                classification=discovery_classification,
                summary="Metadata discovery incomplete; no inference requests were sent",
                baseline_status_code=None,
                candidate_status_code=None,
                baseline_diagnostic_code="BASELINE_DISCOVERY_INCOMPLETE"
                if baseline_discovery.outcome is not GateOutcome.PASS
                else None,
                candidate_diagnostic_code="CANDIDATE_DISCOVERY_INCOMPLETE"
                if candidate_discovery.outcome is not GateOutcome.PASS
                else None,
                differences=(),
            )
            for case in suite
        )
        report = ComparisonReport(
            baseline_discovery=baseline_discovery,
            candidate_discovery=candidate_discovery,
            contract_diff=None,
            cases=failed_cases,
            elapsed_seconds=time.monotonic() - started,
            atol=float(atol),
            rtol=float(rtol),
        )
        return report, (), case_ids, 0

    baseline_signature = baseline_discovery.model_signature
    candidate_signature = candidate_discovery.model_signature
    contract_diff_report = diff_contract(
        build_contract_lock(baseline_signature), candidate_signature
    )
    baseline_client = create_inference_client(baseline_target, environ=environ)
    candidate_client = create_inference_client(candidate_target, environ=environ)
    case_results: list[CaseComparison] = []
    started_case_ids: list[str] = []
    not_run_case_ids: list[str] = []
    inference_requests_attempted = 0

    for case_index, case in enumerate(suite):
        if deadline is not None and time.monotonic() >= deadline:
            not_run_case_ids.extend(item.case_id for item in suite[case_index:])
            break
        started_case_ids.append(case.case_id)
        case_atol = float(case.atol if case.atol is not None else atol)
        case_rtol = float(case.rtol if case.rtol is not None else rtol)
        baseline_response: InferenceResponse | None = None
        candidate_response: InferenceResponse | None = None
        baseline_error: InferSealError | None = None
        candidate_error: InferSealError | None = None
        try:
            inference_requests_attempted += 1
            baseline_response = baseline_client.infer(
                case.inputs, request_id=case.case_id
            )
        except InferSealError as exc:
            baseline_error = exc
        except Exception:
            baseline_error = InternalError("Baseline inference failed internally")
        try:
            inference_requests_attempted += 1
            candidate_response = candidate_client.infer(
                case.inputs, request_id=case.case_id
            )
        except InferSealError as exc:
            candidate_error = exc
        except Exception:
            candidate_error = InternalError("Candidate inference failed internally")
        if baseline_error is not None or candidate_error is not None:
            case_results.append(
                _case_error(
                    case,
                    baseline_error=baseline_error,
                    candidate_error=candidate_error,
                )
            )
            continue
        if baseline_response is None or candidate_response is None:
            error = InternalError("Inference response was not produced")
            case_results.append(
                _case_error(
                    case,
                    baseline_error=error if baseline_response is None else None,
                    candidate_error=error if candidate_response is None else None,
                )
            )
            continue
        differences, classification, summary = _compare_outputs(
            baseline_response,
            candidate_response,
            atol=case_atol,
            rtol=case_rtol,
        )
        if contract_diff_report.classification is ChangeClass.BREAKING:
            state = CheckState.FAIL
            classification = DifferenceClass.CONTRACT_BREAKING
            summary = "Model metadata has a breaking contract change"
        elif contract_diff_report.classification is ChangeClass.UNCLASSIFIED:
            state = CheckState.ERROR
            classification = DifferenceClass.UNCLASSIFIED
            summary = "Model metadata identity changed in an unclassified way"
        elif classification in {
            DifferenceClass.NUMERIC_DIVERGENCE,
            DifferenceClass.OUTPUT_STRUCTURE_CHANGE,
        }:
            state = CheckState.FAIL
        elif classification is DifferenceClass.UNCLASSIFIED:
            state = CheckState.ERROR
        else:
            state = CheckState.PASS
        case_results.append(
            CaseComparison(
                case_id=case.case_id,
                state=state,
                classification=classification,
                summary=summary,
                baseline_status_code=baseline_response.status_code,
                candidate_status_code=candidate_response.status_code,
                baseline_diagnostic_code=None,
                candidate_diagnostic_code=None,
                differences=differences,
                baseline_model_name=baseline_response.model_name,
                candidate_model_name=candidate_response.model_name,
                baseline_model_version=baseline_response.model_version,
                candidate_model_version=candidate_response.model_version,
            )
        )

    report = ComparisonReport(
        baseline_discovery=baseline_discovery,
        candidate_discovery=candidate_discovery,
        contract_diff=contract_diff_report,
        cases=tuple(case_results),
        elapsed_seconds=time.monotonic() - started,
        atol=float(atol),
        rtol=float(rtol),
    )
    return (
        report,
        tuple(started_case_ids),
        tuple(not_run_case_ids),
        inference_requests_attempted,
    )


def compare_suite(
    baseline_target: TargetConfig,
    candidate_target: TargetConfig,
    suite: tuple[TestCase, ...],
    *,
    atol: float = 0.0,
    rtol: float = 0.0,
    environ: Mapping[str, str] | None = None,
) -> ComparisonReport:
    """Compare identical serialized requests against baseline then candidate."""
    report, _started, _not_run, _requests = _compare_suite_with_deadline(
        baseline_target,
        candidate_target,
        suite,
        atol=atol,
        rtol=rtol,
        environ=environ,
    )
    return report
