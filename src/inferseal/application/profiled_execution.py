"""Versioned profile execution envelope for transparent partial coverage."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from inferseal.application.profile_selection import ProfileCaseSelection
from inferseal.domain.errors import ValidationError
from inferseal.domain.outcomes import GateOutcome

_PROFILE_OPERATIONS = {"test", "compare", "parity", "gate.golden", "gate.comparison"}


@dataclass(frozen=True, slots=True)
class ProfileOperationProgress:
    """Progress and exact inference POST count for one selected-case operation."""

    operation: str
    started_case_ids: tuple[str, ...]
    not_run_case_ids: tuple[str, ...]
    inference_requests_attempted: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.operation, str)
            or self.operation not in _PROFILE_OPERATIONS
        ):
            raise ValidationError("Profile progress contains an unknown operation")
        if not isinstance(self.started_case_ids, (tuple, list)) or not isinstance(
            self.not_run_case_ids, (tuple, list)
        ):
            raise ValidationError("Profile progress case IDs must be sequences")
        started = tuple(self.started_case_ids)
        not_run = tuple(self.not_run_case_ids)
        if any(not isinstance(item, str) or not item for item in started + not_run):
            raise ValidationError("Profile progress case IDs must be non-empty strings")
        if len(started) != len(set(started)) or len(not_run) != len(set(not_run)):
            raise ValidationError("Profile progress case IDs must be unique per state")
        if set(started) & set(not_run):
            raise ValidationError("A profile case cannot be started and not-run")
        if (
            type(self.inference_requests_attempted) is not int
            or self.inference_requests_attempted < 0
        ):
            raise ValidationError(
                "Profile request attempts must be a non-negative integer"
            )
        object.__setattr__(self, "started_case_ids", started)
        object.__setattr__(self, "not_run_case_ids", not_run)

    def to_dict(self) -> dict[str, object]:
        return {
            "operation": self.operation,
            "started_case_ids": list(self.started_case_ids),
            "not_run_case_ids": list(self.not_run_case_ids),
            "inference_requests_attempted": self.inference_requests_attempted,
        }


@dataclass(frozen=True, slots=True)
class ProfiledExecutionReport:
    """Execution report that distinguishes selected coverage from full-suite coverage."""

    __hash__ = None  # type: ignore[assignment]

    operation: str
    selection: ProfileCaseSelection
    execution_report: Mapping[str, object]
    progress: tuple[ProfileOperationProgress, ...]
    elapsed_seconds: float
    duration_budget_exceeded: bool
    input_artifact_sha256: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.operation, str) or self.operation not in {
            "test",
            "compare",
            "parity",
            "gate",
        }:
            raise ValidationError("Profiled execution operation is invalid")
        if not isinstance(self.execution_report, Mapping):
            raise ValidationError("Profiled execution report must be a mapping")
        object.__setattr__(
            self, "execution_report", MappingProxyType(dict(self.execution_report))
        )
        progress = tuple(self.progress)
        if any(not isinstance(item, ProfileOperationProgress) for item in progress):
            raise ValidationError("Profiled execution progress entries are invalid")
        object.__setattr__(self, "progress", progress)
        try:
            finite_elapsed = type(self.elapsed_seconds) in (
                int,
                float,
            ) and math.isfinite(float(self.elapsed_seconds))
        except OverflowError:
            finite_elapsed = False
        if not finite_elapsed or self.elapsed_seconds < 0:
            raise ValidationError(
                "Profiled execution elapsed time must be finite and non-negative"
            )
        if type(self.duration_budget_exceeded) is not bool:
            raise ValidationError("Profiled execution duration state must be boolean")
        if self.input_artifact_sha256 is not None and (
            not isinstance(self.input_artifact_sha256, str)
            or len(self.input_artifact_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.input_artifact_sha256)
        ):
            raise ValidationError(
                "Profiled input artifact SHA-256 must be lowercase hex"
            )

    @property
    def started_case_ids(self) -> tuple[str, ...]:
        values: list[str] = []
        for item in self.progress:
            for case_id in item.started_case_ids:
                if case_id not in values:
                    values.append(case_id)
        return tuple(values)

    @property
    def not_run_case_ids(self) -> tuple[str, ...]:
        values: list[str] = []
        for item in self.progress:
            for case_id in item.not_run_case_ids:
                if case_id not in values:
                    values.append(case_id)
        return tuple(values)

    @property
    def inference_requests_attempted(self) -> int:
        return sum(item.inference_requests_attempted for item in self.progress)

    @property
    def outcome(self) -> GateOutcome:
        if self.duration_budget_exceeded or self.not_run_case_ids:
            return GateOutcome.ERROR
        try:
            return GateOutcome(str(self.execution_report.get("outcome")))
        except ValueError:
            return GateOutcome.ERROR

    def to_dict(self) -> dict[str, object]:
        execution: dict[str, object] = {
            "report": dict(self.execution_report),
            "operation_progress": [item.to_dict() for item in self.progress],
            "summary": {
                "started_case_count": len(self.started_case_ids),
                "not_run_case_count": len(self.not_run_case_ids),
                "inference_requests_attempted": self.inference_requests_attempted,
            },
            "duration_budget": {
                "limit_seconds": self.selection.profile.max_duration_seconds,
                "elapsed_seconds": round(float(self.elapsed_seconds), 6),
                "exceeded": self.duration_budget_exceeded,
                "enforcement": "best-effort checks at case and gate-check boundaries; discovery/preflight and active network operations complete under configured endpoint timeouts; any overrun is ERROR",
            },
        }
        value: dict[str, object] = {
            "schema_version": "inferseal.profiled-execution-report.v1",
            "operation": self.operation,
            "outcome": self.outcome.value,
            "selection": self.selection.to_dict(),
            "execution": execution,
            "semantics": {
                "selection_order": "original-suite-order",
                "include_selector_logic": "case-id-or-any-label",
                "exclusions_override_inclusions": True,
                "no_random_sampling": True,
                "profiled_request_budget_scope": "selected-case-inference-posts; discovery-gets-and-benchmark-samples-use-their-own-budgets",
                "automatic_post_retries": False,
                "partial_or_budget_limited_execution_is_incomplete": True,
                "profiled_result_is_full_suite_coverage": (
                    self.selection.coverage_ratio == 1.0
                    and not self.selection.omitted_cases
                    and not self.not_run_case_ids
                    and not self.duration_budget_exceeded
                ),
            },
        }
        if self.input_artifact_sha256 is not None:
            value["input_artifact"] = {
                "sha256": self.input_artifact_sha256,
                "authenticity_verified": False,
            }
        return value
