"""Sequential execution of explicit KServe V2 JSON golden test cases."""

from __future__ import annotations

import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from inferseal.application.contract_lock import contract_fingerprint
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import (
    InferSealError,
    InternalError,
    ProtocolError,
    ValidationError,
)
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import (
    TensorData,
    TensorMetadata,
    TensorPayload,
    TensorScalar,
)
from inferseal.domain.test_cases import TestCase
from inferseal.protocols.client import create_inference_client
from inferseal.protocols.kserve_v2_rest import InferenceResponse


@dataclass(frozen=True, slots=True)
class GoldenCaseResult:
    """One test case's state and safe execution summary."""

    case_id: str
    state: CheckState
    summary: str
    diagnostic_code: str | None
    elapsed_seconds: float
    comparison_performed: bool
    mismatch_count: int

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "case_id": self.case_id,
            "state": self.state.value,
            "summary": self.summary,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "comparison_performed": self.comparison_performed,
            "mismatch_count": self.mismatch_count,
        }
        if self.diagnostic_code is not None:
            value["diagnostic_code"] = self.diagnostic_code
        return value


@dataclass(frozen=True, slots=True)
class GoldenSuiteReport:
    """Ordered result of one golden suite execution against one target."""

    target: TargetConfig
    model_signature: ModelSignature
    cases: tuple[GoldenCaseResult, ...]
    elapsed_seconds: float

    @property
    def passed(self) -> int:
        return sum(item.state is CheckState.PASS for item in self.cases)

    @property
    def failed(self) -> int:
        return sum(item.state is CheckState.FAIL for item in self.cases)

    @property
    def errored(self) -> int:
        return sum(item.state is CheckState.ERROR for item in self.cases)

    @property
    def outcome(self) -> GateOutcome:
        if self.errored:
            return GateOutcome.ERROR
        if self.failed:
            return GateOutcome.FAIL
        return GateOutcome.PASS

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": (
                "inferseal.golden-test-report.v2"
                if self.target.protocol == "kserve-v2-grpc"
                else "inferseal.golden-test-report.v1"
            ),
            "outcome": self.outcome.value,
            "target": {
                "protocol": self.target.protocol,
                "base_url": self.target.base_url,
                "model_name": self.target.model_name,
                "model_version": self.target.model_version,
            },
            "model_signature": self.model_signature.to_dict(),
            "summary": {
                "total": len(self.cases),
                "passed": self.passed,
                "failed": self.failed,
                "errored": self.errored,
                "comparison_performed": sum(
                    item.comparison_performed for item in self.cases
                ),
            },
            "cases": [item.to_dict() for item in self.cases],
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "semantics": {
                "execution_order": "sequential",
                "automatic_post_retries": False,
                "represents_model_accuracy": False,
                "cases_without_expected_outputs": "protocol-response-validation-only",
            },
        }


def _flatten(value: TensorData) -> Iterator[TensorScalar]:
    if isinstance(value, tuple):
        for item in value:
            yield from _flatten(item)
    else:
        yield value


def validate_payloads_against_metadata(
    payloads: tuple[TensorPayload, ...],
    declarations: tuple[TensorMetadata, ...],
    *,
    exact_names: bool,
    label: str,
) -> None:
    declared = {item.name: item for item in declarations}
    received = {item.name: item for item in payloads}
    if exact_names and received.keys() != declared.keys():
        missing = sorted(declared.keys() - received.keys())
        unexpected = sorted(received.keys() - declared.keys())
        raise ValidationError(
            f"{label} tensor names differ from model metadata "
            f"(missing={missing}, unexpected={unexpected})"
        )
    for name, payload in received.items():
        metadata = declared.get(name)
        if metadata is None:
            raise ValidationError(
                f"{label} tensor {name!r} is not declared by the model"
            )
        if payload.datatype != metadata.datatype:
            raise ValidationError(
                f"{label} tensor {name!r} datatype differs from model metadata"
            )
        if len(payload.shape) != len(metadata.shape):
            raise ValidationError(
                f"{label} tensor {name!r} rank differs from model metadata"
            )
        for index, (actual, expected) in enumerate(
            zip(payload.shape, metadata.shape, strict=True)
        ):
            if expected != -1 and actual != expected:
                raise ValidationError(
                    f"{label} tensor {name!r} shape dimension {index} differs from model metadata"
                )


def _compare_outputs(
    expected: tuple[TensorPayload, ...],
    actual: tuple[TensorPayload, ...],
    *,
    atol: float,
    rtol: float,
) -> int:
    expected_by_name = {item.name: item for item in expected}
    actual_by_name = {item.name: item for item in actual}
    mismatch_count = 0
    if expected_by_name.keys() != actual_by_name.keys():
        mismatch_count += len(expected_by_name.keys() ^ actual_by_name.keys())
    for name in sorted(expected_by_name.keys() & actual_by_name.keys()):
        reference = expected_by_name[name]
        observed = actual_by_name[name]
        if reference.datatype != observed.datatype or reference.shape != observed.shape:
            mismatch_count += 1
            continue
        reference_values = tuple(_flatten(reference.data))
        observed_values = tuple(_flatten(observed.data))
        if len(reference_values) != len(observed_values):
            mismatch_count += 1
            continue
        for expected_value, actual_value in zip(
            reference_values, observed_values, strict=True
        ):
            if reference.datatype in {"FP16", "BF16", "FP32", "FP64"}:
                # Datatype validation guarantees finite numeric values and excludes bool.
                difference = abs(float(actual_value) - float(expected_value))
                limit = atol + rtol * abs(float(expected_value))
                if difference > limit:
                    mismatch_count += 1
            elif (
                type(expected_value) is not type(actual_value)
                or expected_value != actual_value
            ):
                mismatch_count += 1
    return mismatch_count


def validate_response_shape(
    response: InferenceResponse,
    signature: ModelSignature,
    *,
    expected_outputs: tuple[TensorPayload, ...] | None,
) -> None:
    exact_names = expected_outputs is None
    label = "Inference response"
    validate_payloads_against_metadata(
        response.outputs,
        signature.outputs,
        exact_names=exact_names,
        label=label,
    )
    if expected_outputs is not None:
        expected_names = {item.name for item in expected_outputs}
        response_names = {item.name for item in response.outputs}
        if response_names != expected_names:
            raise ValidationError(
                "Inference response output names do not match requested expected outputs"
            )


def _run_golden_suite_with_deadline(
    target: TargetConfig,
    suite: tuple[TestCase, ...],
    *,
    policy: Policy | None = None,
    expected_signature: ModelSignature | None = None,
    environ: Mapping[str, str] | None = None,
    deadline: float | None = None,
) -> tuple[GoldenSuiteReport, tuple[str, ...], tuple[str, ...], int]:
    """Run cases sequentially, checking an optional monotonic deadline between cases."""
    if not suite:
        raise ValidationError("Golden suite must contain at least one test case")
    started = time.monotonic()
    client = create_inference_client(target, environ=environ)
    metadata = client.model_metadata()
    signature = metadata.signature
    if expected_signature is not None and contract_fingerprint(
        signature
    ) != contract_fingerprint(expected_signature):
        raise ProtocolError(
            "Model metadata changed after replay preflight; no inference requests were sent"
        )
    results: list[GoldenCaseResult] = []
    started_case_ids: list[str] = []
    not_run_case_ids: list[str] = []
    inference_requests_attempted = 0

    for case_index, case in enumerate(suite):
        if deadline is not None and time.monotonic() >= deadline:
            not_run_case_ids.extend(item.case_id for item in suite[case_index:])
            break
        started_case_ids.append(case.case_id)
        case_started = time.monotonic()
        try:
            validate_payloads_against_metadata(
                case.inputs,
                signature.inputs,
                exact_names=True,
                label="Golden case input",
            )
            if case.expected_outputs is not None:
                validate_payloads_against_metadata(
                    case.expected_outputs,
                    signature.outputs,
                    exact_names=False,
                    label="Golden case expected output",
                )
            inference_requests_attempted += 1
            response = client.infer(
                case.inputs,
                request_id=case.case_id,
                requested_outputs=(
                    None
                    if case.expected_outputs is None
                    else tuple(item.name for item in case.expected_outputs)
                ),
            )
            validate_response_shape(
                response,
                signature,
                expected_outputs=case.expected_outputs,
            )
            if case.expected_outputs is None:
                results.append(
                    GoldenCaseResult(
                        case_id=case.case_id,
                        state=CheckState.PASS,
                        summary=(
                            "Inference response validated against model metadata; "
                            "no expected outputs were supplied, so value comparison was not performed"
                        ),
                        diagnostic_code=None,
                        elapsed_seconds=time.monotonic() - case_started,
                        comparison_performed=False,
                        mismatch_count=0,
                    )
                )
            else:
                mismatch_count = _compare_outputs(
                    case.expected_outputs,
                    response.outputs,
                    atol=(
                        float(policy.atol)
                        if case.atol is None and policy is not None
                        else 0.0
                        if case.atol is None
                        else float(case.atol)
                    ),
                    rtol=(
                        float(policy.rtol)
                        if case.rtol is None and policy is not None
                        else 0.0
                        if case.rtol is None
                        else float(case.rtol)
                    ),
                )
                state = CheckState.PASS if mismatch_count == 0 else CheckState.FAIL
                results.append(
                    GoldenCaseResult(
                        case_id=case.case_id,
                        state=state,
                        summary=(
                            "Expected outputs matched within configured tolerances"
                            if state is CheckState.PASS
                            else "Observed outputs differ from expected golden outputs"
                        ),
                        diagnostic_code=(
                            None
                            if state is CheckState.PASS
                            else "GOLDEN_OUTPUT_MISMATCH"
                        ),
                        elapsed_seconds=time.monotonic() - case_started,
                        comparison_performed=True,
                        mismatch_count=mismatch_count,
                    )
                )
        except InferSealError as exc:
            grpc_status = getattr(exc, "grpc_status", None)
            case_state = (
                CheckState.FAIL
                if getattr(exc, "check_state", None) == "FAIL"
                else CheckState.ERROR
            )
            results.append(
                GoldenCaseResult(
                    case_id=case.case_id,
                    state=case_state,
                    summary=(
                        f"gRPC server rejected the inference request ({grpc_status})"
                        if grpc_status is not None
                        else f"Test case could not be verified: {exc}"
                    ),
                    diagnostic_code=exc.diagnostic_code,
                    elapsed_seconds=time.monotonic() - case_started,
                    comparison_performed=False,
                    mismatch_count=0,
                )
            )
        except Exception:
            error = InternalError("Unexpected golden test execution failure")
            results.append(
                GoldenCaseResult(
                    case_id=case.case_id,
                    state=CheckState.ERROR,
                    summary="Test case could not be verified due to an internal error",
                    diagnostic_code=error.diagnostic_code,
                    elapsed_seconds=time.monotonic() - case_started,
                    comparison_performed=False,
                    mismatch_count=0,
                )
            )

    report = GoldenSuiteReport(
        target=target,
        model_signature=signature,
        cases=tuple(results),
        elapsed_seconds=time.monotonic() - started,
    )
    return (
        report,
        tuple(started_case_ids),
        tuple(not_run_case_ids),
        inference_requests_attempted,
    )


def run_golden_suite(
    target: TargetConfig,
    suite: tuple[TestCase, ...],
    *,
    policy: Policy | None = None,
    expected_signature: ModelSignature | None = None,
    environ: Mapping[str, str] | None = None,
) -> GoldenSuiteReport:
    """Run explicit test cases sequentially, with one no-retry POST per case."""
    report, _started, _not_run, _requests = _run_golden_suite_with_deadline(
        target,
        suite,
        policy=policy,
        expected_signature=expected_signature,
        environ=environ,
    )
    return report
