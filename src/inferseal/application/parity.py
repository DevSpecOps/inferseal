"""N-way runtime parity from one verified replay capsule."""

from __future__ import annotations

import itertools
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from inferseal import __version__
from inferseal.application.comparison import (
    DifferenceClass,
    TensorDifference,
    _compare_outputs,
)
from inferseal.application.contract_lock import (
    ChangeClass,
    ContractDiff,
    build_contract_lock,
    diff_contract,
)
from inferseal.application.discovery import DiscoveryReport, discover_target
from inferseal.application.golden_testing import (
    validate_payloads_against_metadata,
    validate_response_shape,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import (
    HttpStatusError,
    InferSealError,
    InternalError,
    TransportError,
    ValidationError,
)
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.test_cases import TestCase
from inferseal.evidence.capsule import load_capsule
from inferseal.protocols.client import create_inference_client
from inferseal.protocols.kserve_v2_rest import InferenceResponse

MAX_PARITY_TARGETS = 8
MAX_PARITY_INFERENCE_REQUESTS = 2_000
MAX_PARITY_PAIR_CASE_RESULTS = 10_000
_TARGET_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _preflight_outcome(
    discovery: DiscoveryReport, contract_diff: ContractDiff | None
) -> GateOutcome:
    if discovery.outcome is GateOutcome.FAIL:
        return GateOutcome.FAIL
    if discovery.outcome is not GateOutcome.PASS or discovery.model_signature is None:
        return GateOutcome.ERROR
    if contract_diff is None:
        return GateOutcome.ERROR
    if contract_diff.classification is ChangeClass.BREAKING:
        return GateOutcome.FAIL
    if contract_diff.classification is ChangeClass.UNCLASSIFIED:
        return GateOutcome.ERROR
    return GateOutcome.PASS


def _tensor_difference_document(difference: TensorDifference) -> dict[str, object]:
    """Use neutral left/right names in the parity schema, not compare's baseline names."""
    value = difference.to_dict()
    for old, new in (
        ("baseline_datatype", "left_datatype"),
        ("candidate_datatype", "right_datatype"),
        ("baseline_shape", "left_shape"),
        ("candidate_shape", "right_shape"),
    ):
        if old in value:
            value[new] = value.pop(old)
    return value


@dataclass(frozen=True, slots=True)
class ParityTargetReport:
    """Read-only discovery and capsule-contract preflight for one endpoint."""

    __hash__ = None  # type: ignore[assignment]

    target_id: str
    discovery: DiscoveryReport
    capsule_contract_diff: ContractDiff | None
    contract_fingerprint: str | None
    invalid_case_ids: tuple[str, ...] = ()
    metadata_freshness_outcome: str = "NOT_RUN"
    refreshed_contract_fingerprint: str | None = None
    freshness_diagnostic_code: str | None = None

    @property
    def case_input_preflight_outcome(self) -> str:
        if (
            self.discovery.outcome is not GateOutcome.PASS
            or self.discovery.model_signature is None
        ):
            return "NOT_RUN"
        return "ERROR" if self.invalid_case_ids else "PASS"

    @property
    def preflight_outcome(self) -> GateOutcome:
        outcome = _preflight_outcome(self.discovery, self.capsule_contract_diff)
        if outcome is GateOutcome.ERROR:
            return GateOutcome.ERROR
        if self.metadata_freshness_outcome == "ERROR" or self.invalid_case_ids:
            return GateOutcome.ERROR
        if outcome is GateOutcome.FAIL:
            return GateOutcome.FAIL
        if self.metadata_freshness_outcome != "PASS":
            return GateOutcome.ERROR
        return GateOutcome.PASS

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "target_id": self.target_id,
            "discovery": self.discovery.to_dict(),
            "preflight_outcome": self.preflight_outcome.value,
            "case_input_preflight": {
                "outcome": self.case_input_preflight_outcome,
                "invalid_case_ids": list(self.invalid_case_ids),
            },
            "metadata_freshness_check": {
                "outcome": self.metadata_freshness_outcome,
                **(
                    {"contract_fingerprint": self.refreshed_contract_fingerprint}
                    if self.refreshed_contract_fingerprint is not None
                    else {}
                ),
                **(
                    {"diagnostic_code": self.freshness_diagnostic_code}
                    if self.freshness_diagnostic_code is not None
                    else {}
                ),
            },
        }
        if self.capsule_contract_diff is not None:
            value["capsule_contract_diff"] = self.capsule_contract_diff.to_dict()
        if self.contract_fingerprint is not None:
            value["contract_fingerprint"] = self.contract_fingerprint
        return value


@dataclass(frozen=True, slots=True)
class ParityCaseComparison:
    """One directional left-to-right result for a single golden case."""

    case_id: str
    state: CheckState
    classification: DifferenceClass
    summary: str
    left_status_code: int | None
    right_status_code: int | None
    left_diagnostic_code: str | None
    right_diagnostic_code: str | None
    differences: tuple[TensorDifference, ...]
    left_model_name: str | None = None
    right_model_name: str | None = None
    left_model_version: str | None = None
    right_model_version: str | None = None

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "case_id": self.case_id,
            "state": self.state.value,
            "classification": self.classification.value,
            "summary": self.summary,
            "differences": [
                _tensor_difference_document(item) for item in self.differences
            ],
        }
        for key, item in (
            ("left_status_code", self.left_status_code),
            ("right_status_code", self.right_status_code),
            ("left_diagnostic_code", self.left_diagnostic_code),
            ("right_diagnostic_code", self.right_diagnostic_code),
            ("left_model_name", self.left_model_name),
            ("right_model_name", self.right_model_name),
            ("left_model_version", self.left_model_version),
            ("right_model_version", self.right_model_version),
        ):
            if item is not None:
                value[key] = item
        return value


@dataclass(frozen=True, slots=True)
class ParityPairReport:
    """Pairwise parity evidence; left is the reference side for tolerances."""

    __hash__ = None  # type: ignore[assignment]

    left_target_id: str
    right_target_id: str
    execution_status: str
    contract_diff: ContractDiff | None
    cases: tuple[ParityCaseComparison, ...]

    @property
    def outcome(self) -> GateOutcome:
        if self.execution_status != "COMPLETED":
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
    def summary(self) -> dict[str, int]:
        return {
            "case_count": len(self.cases),
            "passed": sum(case.state is CheckState.PASS for case in self.cases),
            "failed": sum(case.state is CheckState.FAIL for case in self.cases),
            "errored": sum(case.state is CheckState.ERROR for case in self.cases),
        }

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "left_target_id": self.left_target_id,
            "right_target_id": self.right_target_id,
            "direction": "left-to-right",
            "execution_status": self.execution_status,
            "outcome": self.outcome.value,
            "summary": self.summary,
            "cases": [case.to_dict() for case in self.cases],
        }
        if self.contract_diff is not None:
            value["contract_diff"] = self.contract_diff.to_dict()
        return value


@dataclass(frozen=True, slots=True)
class ParityMatrixReport:
    """Bounded all-pairs parity matrix across explicitly selected endpoints."""

    __hash__ = None  # type: ignore[assignment]

    capsule_sha256: str
    capsule_contract_fingerprint: str
    policy_id: str
    case_ids: tuple[str, ...]
    targets: tuple[ParityTargetReport, ...]
    pairs: tuple[ParityPairReport, ...]
    requests_attempted: int
    elapsed_seconds: float
    diagnostic_code: str | None = None

    @property
    def outcome(self) -> GateOutcome:
        if any(
            target.preflight_outcome is GateOutcome.ERROR for target in self.targets
        ):
            return GateOutcome.ERROR
        if any(target.preflight_outcome is GateOutcome.FAIL for target in self.targets):
            return GateOutcome.FAIL
        if any(pair.outcome is GateOutcome.ERROR for pair in self.pairs):
            return GateOutcome.ERROR
        if any(pair.outcome is GateOutcome.FAIL for pair in self.pairs):
            return GateOutcome.FAIL
        return GateOutcome.PASS

    def to_dict(self) -> dict[str, object]:
        pair_case_states = [case.state for pair in self.pairs for case in pair.cases]
        pair_count = len(self.pairs)
        target_order = [target.target_id for target in self.targets]
        return {
            "schema_version": (
                "inferseal.parity-matrix-report.v2"
                if any(
                    item.discovery.target.protocol == "kserve-v2-grpc"
                    for item in self.targets
                )
                else "inferseal.parity-matrix-report.v1"
            ),
            "inferseal_version": __version__,
            "outcome": self.outcome.value,
            "capsule": {
                "sha256": self.capsule_sha256,
                "contract_fingerprint": self.capsule_contract_fingerprint,
                "policy_id": self.policy_id,
                "case_ids": list(self.case_ids),
            },
            "targets": [target.to_dict() for target in self.targets],
            "matrix": {
                "target_order": target_order,
                "pair_count": pair_count,
                "pairs": [pair.to_dict() for pair in self.pairs],
            },
            "summary": {
                "target_count": len(self.targets),
                "pair_count": pair_count,
                "case_count": len(self.case_ids),
                "pair_case_count": len(pair_case_states),
                "pair_cases_passed": sum(
                    state is CheckState.PASS for state in pair_case_states
                ),
                "pair_cases_failed": sum(
                    state is CheckState.FAIL for state in pair_case_states
                ),
                "pair_cases_errored": sum(
                    state is CheckState.ERROR for state in pair_case_states
                ),
                "requests_attempted": self.requests_attempted,
                "pairs_not_run": sum(
                    pair.execution_status == "NOT_RUN" for pair in self.pairs
                ),
            },
            "semantics": {
                "capsule_loaded_and_verified_offline": True,
                "capsule_authenticity_verified": False,
                "target_settings_loaded_from_capsule": False,
                "all_target_discoveries_before_inference": True,
                "all_target_metadata_rechecked_before_inference": all(
                    target.metadata_freshness_outcome != "NOT_RUN"
                    for target in self.targets
                ),
                "atomic_deployment_snapshot_provided": False,
                "all_target_case_preflights_completed_before_inference": all(
                    target.case_input_preflight_outcome != "NOT_RUN"
                    for target in self.targets
                ),
                "no_inference_on_preflight_failure": True,
                "execution_order": "case-order-then-target-order",
                "pairwise_mode": "all-unordered-pairs",
                "pair_order": "target-insertion-order-combinations",
                "comparison_direction": "left-to-right",
                "relative_tolerance_reference": "left-output",
                "same_request_id_and_input_serialization": True,
                "inference_responses_validated_against_model_metadata": True,
                "inference_requests_per_target_per_case": 1,
                "automatic_post_retries": False,
                "concurrency": 1,
                "raw_input_or_output_values_in_report": False,
                "full_policy_gate_reexecuted": False,
                "causal_root_cause_claimed": False,
                "model_correctness_or_accuracy_claimed": False,
            },
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            **(
                {"diagnostic_code": self.diagnostic_code}
                if self.diagnostic_code is not None
                else {}
            ),
        }


def _validate_targets(
    targets: Mapping[str, TargetConfig],
) -> tuple[tuple[str, TargetConfig], ...]:
    if not isinstance(targets, Mapping):
        raise ValidationError("Parity targets must be an ordered mapping")
    items = tuple(targets.items())
    if not 2 <= len(items) <= MAX_PARITY_TARGETS:
        raise ValidationError(
            f"Parity requires between 2 and {MAX_PARITY_TARGETS} named targets"
        )
    seen_ids: set[str] = set()
    for target_id, target in items:
        if not isinstance(target_id, str) or not _TARGET_ID_PATTERN.fullmatch(
            target_id
        ):
            raise ValidationError(
                "Parity target IDs must match [A-Za-z0-9][A-Za-z0-9_.-]{0,63}"
            )
        normalized_id = target_id.casefold()
        if normalized_id in seen_ids:
            raise ValidationError("Parity target IDs must be unique ignoring case")
        seen_ids.add(normalized_id)
        if not isinstance(target, TargetConfig):
            raise ValidationError("Every parity target must be a TargetConfig")
    return items


def _validate_work_budget(target_count: int, case_count: int) -> None:
    pair_count = target_count * (target_count - 1) // 2
    request_count = target_count * case_count
    pair_case_count = pair_count * case_count
    if request_count > MAX_PARITY_INFERENCE_REQUESTS:
        raise ValidationError(
            f"Parity would require {request_count} inference requests; "
            f"the limit is {MAX_PARITY_INFERENCE_REQUESTS}"
        )
    if pair_case_count > MAX_PARITY_PAIR_CASE_RESULTS:
        raise ValidationError(
            f"Parity would create {pair_case_count} pair-case results; "
            f"the limit is {MAX_PARITY_PAIR_CASE_RESULTS}"
        )


def _case_error(
    case: TestCase,
    *,
    left_error: InferSealError | None,
    right_error: InferSealError | None,
    left_response: InferenceResponse | None,
    right_response: InferenceResponse | None,
) -> ParityCaseComparison:
    errors = tuple(error for error in (left_error, right_error) if error is not None)
    request_error = any(
        isinstance(error, (HttpStatusError, TransportError)) for error in errors
    )
    left_status_code = (
        None if left_error is None else getattr(left_error, "status_code", None)
    )
    if left_status_code is None and left_response is not None:
        left_status_code = left_response.status_code
    right_status_code = (
        None if right_error is None else getattr(right_error, "status_code", None)
    )
    if right_status_code is None and right_response is not None:
        right_status_code = right_response.status_code
    return ParityCaseComparison(
        case_id=case.case_id,
        state=(
            CheckState.FAIL
            if any(getattr(error, "check_state", None) == "FAIL" for error in errors)
            else CheckState.ERROR
        ),
        classification=(
            DifferenceClass.REQUEST_TRANSPORT_ERROR
            if request_error
            else DifferenceClass.UNCLASSIFIED
        ),
        summary=(
            "At least one endpoint could not complete the inference request"
            if request_error
            else "At least one endpoint returned a response that could not be classified"
        ),
        left_status_code=left_status_code,
        right_status_code=right_status_code,
        left_diagnostic_code=(
            left_error.diagnostic_code if left_error is not None else None
        ),
        right_diagnostic_code=(
            right_error.diagnostic_code if right_error is not None else None
        ),
        differences=(),
        left_model_name=None if left_response is None else left_response.model_name,
        right_model_name=None if right_response is None else right_response.model_name,
        left_model_version=None
        if left_response is None
        else left_response.model_version,
        right_model_version=None
        if right_response is None
        else right_response.model_version,
    )


def _pair_case(
    case: TestCase,
    *,
    left_response: InferenceResponse | None,
    right_response: InferenceResponse | None,
    left_error: InferSealError | None,
    right_error: InferSealError | None,
    contract_diff: ContractDiff | None,
    atol: float,
    rtol: float,
) -> ParityCaseComparison:
    if left_error is not None or right_error is not None:
        return _case_error(
            case,
            left_error=left_error,
            right_error=right_error,
            left_response=left_response,
            right_response=right_response,
        )
    if left_response is None or right_response is None:
        internal = InternalError("Inference response was not produced")
        return _case_error(
            case,
            left_error=internal if left_response is None else None,
            right_error=internal if right_response is None else None,
            left_response=left_response,
            right_response=right_response,
        )

    differences, classification, summary = _compare_outputs(
        left_response, right_response, atol=atol, rtol=rtol
    )
    if contract_diff is not None:
        if contract_diff.classification is ChangeClass.BREAKING:
            state = CheckState.FAIL
            classification = DifferenceClass.CONTRACT_BREAKING
            summary = "Model metadata has a breaking contract change"
        elif contract_diff.classification is ChangeClass.UNCLASSIFIED:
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
    else:
        state = CheckState.ERROR
        classification = DifferenceClass.UNCLASSIFIED
        summary = "Pairwise contract comparison could not be completed"

    return ParityCaseComparison(
        case_id=case.case_id,
        state=state,
        classification=classification,
        summary=summary,
        left_status_code=left_response.status_code,
        right_status_code=right_response.status_code,
        left_diagnostic_code=None,
        right_diagnostic_code=None,
        differences=differences,
        left_model_name=left_response.model_name,
        right_model_name=right_response.model_name,
        left_model_version=left_response.model_version,
        right_model_version=right_response.model_version,
    )


def _compare_capsule_matrix_with_deadline(
    capsule_path: Path,
    targets: Mapping[str, TargetConfig],
    *,
    environ: Mapping[str, str] | None = None,
    deadline: float | None = None,
) -> tuple[ParityMatrixReport, tuple[str, ...]]:
    """Execute a verified matrix with an optional deadline checked between cases.

    Mapping iteration order defines endpoint request order and pair orientation.
    No inference POST is sent unless every discovery and capsule-contract check
    passes. The capsule's numeric tolerances (including per-case overrides) apply.
    """
    if not isinstance(capsule_path, Path):
        raise ValidationError("Capsule path must be a pathlib.Path")
    target_items = _validate_targets(targets)
    started = time.monotonic()
    capsule = load_capsule(Path(capsule_path))
    if not capsule.suite:
        raise ValidationError("Parity capsule must contain at least one test case")
    case_ids = tuple(case.case_id for case in capsule.suite)
    if len(case_ids) != len(set(case_ids)):
        raise ValidationError("Parity capsule case IDs must be unique")
    _validate_work_budget(len(target_items), len(capsule.suite))

    endpoint_reports: list[ParityTargetReport] = []
    endpoint_discoveries: list[DiscoveryReport] = []
    for _target_id, target in target_items:
        discovery = discover_target(target, environ=environ)
        signature = discovery.model_signature
        contract_diff = (
            diff_contract(capsule.contract_lock, signature)
            if discovery.outcome is GateOutcome.PASS and signature is not None
            else None
        )
        invalid_case_ids: list[str] = []
        if discovery.outcome is GateOutcome.PASS and signature is not None:
            for case in capsule.suite:
                try:
                    validate_payloads_against_metadata(
                        case.inputs,
                        signature.inputs,
                        exact_names=True,
                        label="Parity capsule case input",
                    )
                    if case.expected_outputs is not None:
                        validate_payloads_against_metadata(
                            case.expected_outputs,
                            signature.outputs,
                            exact_names=False,
                            label="Parity capsule expected output",
                        )
                except InferSealError:
                    invalid_case_ids.append(case.case_id)
        endpoint_reports.append(
            ParityTargetReport(
                target_id=_target_id,
                discovery=discovery,
                capsule_contract_diff=contract_diff,
                contract_fingerprint=(
                    None
                    if signature is None
                    else build_contract_lock(signature).fingerprint
                ),
                invalid_case_ids=tuple(invalid_case_ids),
            )
        )
        endpoint_discoveries.append(discovery)

    # Re-read live model metadata for every usable discovery result before any
    # inference request. This narrows the discovery-to-execution TOCTOU window;
    # it cannot provide an atomic deployment snapshot without server support.
    clients = tuple(
        create_inference_client(target, environ=environ)
        for _target_id, target in target_items
    )
    for target_index, client in enumerate(clients):
        report = endpoint_reports[target_index]
        if (
            report.discovery.outcome is not GateOutcome.PASS
            or report.discovery.model_signature is None
        ):
            continue
        try:
            refreshed_metadata = client.model_metadata()
            refreshed_fingerprint = build_contract_lock(
                refreshed_metadata.signature
            ).fingerprint
        except InferSealError as exc:
            endpoint_reports[target_index] = replace(
                report,
                metadata_freshness_outcome="ERROR",
                freshness_diagnostic_code=exc.diagnostic_code,
            )
        except Exception:
            endpoint_reports[target_index] = replace(
                report,
                metadata_freshness_outcome="ERROR",
                freshness_diagnostic_code="PARITY_METADATA_REFRESH_INTERNAL_ERROR",
            )
        else:
            if refreshed_fingerprint != report.contract_fingerprint:
                endpoint_reports[target_index] = replace(
                    report,
                    metadata_freshness_outcome="ERROR",
                    refreshed_contract_fingerprint=refreshed_fingerprint,
                    freshness_diagnostic_code="PARITY_MODEL_CHANGED_AFTER_DISCOVERY",
                )
            else:
                endpoint_reports[target_index] = replace(
                    report,
                    metadata_freshness_outcome="PASS",
                    refreshed_contract_fingerprint=refreshed_fingerprint,
                )

    target_signatures = [report.model_signature for report in endpoint_discoveries]
    pair_definitions: list[tuple[int, int, ContractDiff | None]] = []
    for left_index, right_index in itertools.combinations(range(len(target_items)), 2):
        left_signature = target_signatures[left_index]
        right_signature = target_signatures[right_index]
        pair_diff = (
            diff_contract(build_contract_lock(left_signature), right_signature)
            if left_signature is not None and right_signature is not None
            else None
        )
        pair_definitions.append((left_index, right_index, pair_diff))

    preflight_passed = all(
        report.preflight_outcome is GateOutcome.PASS for report in endpoint_reports
    )
    pair_reports: list[ParityPairReport] = []
    requests_attempted = 0

    if not preflight_passed:
        for left_index, right_index, pair_diff in pair_definitions:
            pair_reports.append(
                ParityPairReport(
                    left_target_id=target_items[left_index][0],
                    right_target_id=target_items[right_index][0],
                    execution_status="NOT_RUN",
                    contract_diff=pair_diff,
                    cases=(),
                )
            )
        failed_preflights = [
            report
            for report in endpoint_reports
            if report.preflight_outcome is not GateOutcome.PASS
        ]
        discovery_failed = any(
            report.discovery.outcome is not GateOutcome.PASS
            for report in failed_preflights
        )
        discovery_error = any(
            report.discovery.outcome is GateOutcome.ERROR
            for report in failed_preflights
        )
        case_input_failed = any(report.invalid_case_ids for report in failed_preflights)
        freshness_failed = any(
            report.metadata_freshness_outcome == "ERROR" for report in failed_preflights
        )
        contract_failed = any(
            report.preflight_outcome is GateOutcome.FAIL for report in failed_preflights
        )
        diagnostic_code = (
            "PARITY_DISCOVERY_PREFLIGHT_ERROR"
            if discovery_error
            else "PARITY_DISCOVERY_PREFLIGHT_FAILED"
            if discovery_failed
            else "PARITY_METADATA_FRESHNESS_ERROR"
            if freshness_failed
            else "PARITY_CASE_INPUT_PREFLIGHT_ERROR"
            if case_input_failed
            else "PARITY_CONTRACT_PREFLIGHT_FAILED"
            if contract_failed
            else "PARITY_CONTRACT_PREFLIGHT_ERROR"
        )
        matrix_report = ParityMatrixReport(
            capsule_sha256=capsule.capsule_sha256,
            capsule_contract_fingerprint=capsule.contract_lock.fingerprint,
            policy_id=capsule.policy.policy_id,
            case_ids=case_ids,
            targets=tuple(endpoint_reports),
            pairs=tuple(pair_reports),
            requests_attempted=0,
            elapsed_seconds=max(0.0, time.monotonic() - started),
            diagnostic_code=diagnostic_code,
        )
        return matrix_report, case_ids

    pair_cases: list[list[ParityCaseComparison]] = [[] for _ in pair_definitions]
    not_run_case_ids: list[str] = []

    for case_index, case in enumerate(capsule.suite):
        if deadline is not None and time.monotonic() >= deadline:
            not_run_case_ids.extend(item.case_id for item in capsule.suite[case_index:])
            break
        responses: list[InferenceResponse | None] = [None] * len(target_items)
        errors: list[InferSealError | None] = [None] * len(target_items)
        for target_index, client in enumerate(clients):
            requests_attempted += 1
            try:
                response = client.infer(
                    case.inputs,
                    request_id=case.case_id,
                    requested_outputs=(
                        None
                        if case.expected_outputs is None
                        else tuple(item.name for item in case.expected_outputs)
                    ),
                )
                signature = target_signatures[target_index]
                if signature is None:
                    raise InternalError("Preflight model signature was not retained")
                responses[target_index] = response
                validate_response_shape(
                    response,
                    signature,
                    expected_outputs=case.expected_outputs,
                )
            except InferSealError as exc:
                errors[target_index] = exc
            except Exception:
                errors[target_index] = InternalError(
                    "Parity inference failed internally"
                )

        case_atol = float(case.atol if case.atol is not None else capsule.policy.atol)
        case_rtol = float(case.rtol if case.rtol is not None else capsule.policy.rtol)
        for pair_index, (left_index, right_index, pair_diff) in enumerate(
            pair_definitions
        ):
            pair_cases[pair_index].append(
                _pair_case(
                    case,
                    left_response=responses[left_index],
                    right_response=responses[right_index],
                    left_error=errors[left_index],
                    right_error=errors[right_index],
                    contract_diff=pair_diff,
                    atol=case_atol,
                    rtol=case_rtol,
                )
            )

    for (left_index, right_index, pair_diff), cases in zip(
        pair_definitions, pair_cases, strict=True
    ):
        pair_reports.append(
            ParityPairReport(
                left_target_id=target_items[left_index][0],
                right_target_id=target_items[right_index][0],
                execution_status="NOT_RUN" if not_run_case_ids else "COMPLETED",
                contract_diff=pair_diff,
                cases=tuple(cases),
            )
        )

    matrix_report = ParityMatrixReport(
        capsule_sha256=capsule.capsule_sha256,
        capsule_contract_fingerprint=capsule.contract_lock.fingerprint,
        policy_id=capsule.policy.policy_id,
        case_ids=case_ids,
        targets=tuple(endpoint_reports),
        pairs=tuple(pair_reports),
        requests_attempted=requests_attempted,
        elapsed_seconds=max(0.0, time.monotonic() - started),
        diagnostic_code=(
            "PARITY_DURATION_BUDGET_EXCEEDED" if not_run_case_ids else None
        ),
    )
    return matrix_report, tuple(not_run_case_ids)


def compare_capsule_matrix(
    capsule_path: Path,
    targets: Mapping[str, TargetConfig],
    *,
    environ: Mapping[str, str] | None = None,
) -> ParityMatrixReport:
    """Replay a verified capsule once per target and compare all unordered pairs.

    Mapping iteration order defines endpoint request order and pair orientation.
    No inference POST is sent unless every discovery and capsule-contract check
    passes. The capsule's numeric tolerances (including per-case overrides) apply.
    """
    report, _not_run = _compare_capsule_matrix_with_deadline(
        capsule_path, targets, environ=environ
    )
    return report
