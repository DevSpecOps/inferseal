"""Immutable, versioned case-selection and execution-budget profiles."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from inferseal.domain.errors import ValidationError

_PROFILE_ID = re.compile(r"[a-z][a-z0-9._-]{0,63}\Z")
MAX_PROFILE_CASES = 10_000
MAX_PROFILE_REQUESTS = 2_000
MAX_PROFILE_DURATION_SECONDS = 3_600.0


def _validate_selectors(values: tuple[str, ...], field_name: str) -> tuple[str, ...]:
    if not isinstance(values, (tuple, list)):
        raise ValidationError(f"{field_name} must be a sequence of strings")
    result = tuple(values)
    if any(
        not isinstance(value, str)
        or not value
        or value.strip() != value
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
        for value in result
    ):
        raise ValidationError(f"{field_name} must contain non-empty trimmed strings")
    if len(result) != len(set(result)):
        raise ValidationError(f"{field_name} values must be unique")
    return result


def _validate_optional_limit(value: int | None, field_name: str, maximum: int) -> None:
    if value is not None and (type(value) is not int or not 1 <= value <= maximum):
        raise ValidationError(f"{field_name} must be between 1 and {maximum}")


@dataclass(frozen=True, slots=True)
class VerificationProfile:
    """Deterministic case selectors and explicit per-run safety ceilings.

    Include selectors are combined with OR semantics. Exclusion selectors are
    applied afterwards and take precedence. An empty include selector set means
    all cases are eligible. Limits truncate in original suite order and are
    always recorded by the profile selection report.
    """

    profile_id: str
    include_labels: tuple[str, ...] = ()
    include_case_ids: tuple[str, ...] = ()
    exclude_labels: tuple[str, ...] = ()
    exclude_case_ids: tuple[str, ...] = ()
    max_cases: int | None = None
    max_requests: int | None = None
    max_duration_seconds: float | None = None
    minimum_coverage: float = 0.0
    minimum_gate_coverage: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not _PROFILE_ID.fullmatch(
            self.profile_id
        ):
            raise ValidationError("profile_id must be a lowercase identifier")
        for field_name in (
            "include_labels",
            "include_case_ids",
            "exclude_labels",
            "exclude_case_ids",
        ):
            object.__setattr__(
                self,
                field_name,
                _validate_selectors(getattr(self, field_name), field_name),
            )
        _validate_optional_limit(self.max_cases, "max_cases", MAX_PROFILE_CASES)
        _validate_optional_limit(
            self.max_requests, "max_requests", MAX_PROFILE_REQUESTS
        )
        if self.max_duration_seconds is not None:
            duration = self.max_duration_seconds
            try:
                finite_duration = type(duration) in (int, float) and math.isfinite(
                    float(duration)
                )
            except OverflowError:
                finite_duration = False
            if (
                not finite_duration
                or not 0.01 <= duration <= MAX_PROFILE_DURATION_SECONDS
            ):
                raise ValidationError(
                    "max_duration_seconds must be between 0.01 and "
                    f"{MAX_PROFILE_DURATION_SECONDS} seconds"
                )
            object.__setattr__(self, "max_duration_seconds", float(duration))
        coverage = self.minimum_coverage
        try:
            finite_coverage = type(coverage) in (int, float) and math.isfinite(
                float(coverage)
            )
        except OverflowError:
            finite_coverage = False
        if not finite_coverage or not 0.0 <= coverage <= 1.0:
            raise ValidationError("minimum_coverage must be between 0 and 1")
        object.__setattr__(self, "minimum_coverage", float(coverage))
        gate_coverage = self.minimum_gate_coverage
        if gate_coverage is not None:
            try:
                finite_gate_coverage = type(gate_coverage) in (
                    int,
                    float,
                ) and math.isfinite(float(gate_coverage))
            except OverflowError:
                finite_gate_coverage = False
            if not finite_gate_coverage or not 0.0 < gate_coverage <= 1.0:
                raise ValidationError(
                    "minimum_gate_coverage must be greater than 0 and at most 1"
                )
            object.__setattr__(self, "minimum_gate_coverage", float(gate_coverage))

    def to_dict(self) -> dict[str, object]:
        """Return a detached profile document including its schema identifier."""
        value: dict[str, object] = {
            "schema_version": "inferseal.verification-profile.v1",
            "profile_id": self.profile_id,
            "minimum_coverage": self.minimum_coverage,
        }
        for field_name in (
            "include_labels",
            "include_case_ids",
            "exclude_labels",
            "exclude_case_ids",
        ):
            selectors = getattr(self, field_name)
            if selectors:
                value[field_name] = list(selectors)
        if self.minimum_gate_coverage is not None:
            value["minimum_gate_coverage"] = self.minimum_gate_coverage
        for field_name in ("max_cases", "max_requests", "max_duration_seconds"):
            limit = getattr(self, field_name)
            if limit is not None:
                value[field_name] = limit
        return value


BUILTIN_PROFILES: dict[str, VerificationProfile] = {
    "smoke": VerificationProfile(
        profile_id="smoke",
        include_labels=("smoke",),
        max_cases=50,
        max_requests=100,
        max_duration_seconds=60.0,
        minimum_gate_coverage=0.1,
    ),
    "standard": VerificationProfile(
        profile_id="standard",
        include_labels=("smoke", "standard"),
        max_cases=250,
        max_requests=500,
        max_duration_seconds=300.0,
        minimum_gate_coverage=0.5,
    ),
    "deep": VerificationProfile(
        profile_id="deep",
        max_cases=MAX_PROFILE_CASES,
        max_requests=MAX_PROFILE_REQUESTS,
        max_duration_seconds=1_800.0,
        minimum_coverage=1.0,
        minimum_gate_coverage=1.0,
    ),
}
