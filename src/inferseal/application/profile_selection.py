"""Deterministic, fail-closed selection of golden cases under explicit budgets."""

from __future__ import annotations

import math
from dataclasses import dataclass

from inferseal.domain.errors import ConfigurationError, InternalError, ValidationError
from inferseal.domain.test_cases import TestCase
from inferseal.domain.verification_profile import (
    MAX_PROFILE_CASES,
    MAX_PROFILE_REQUESTS,
    VerificationProfile,
)
from inferseal.evidence.canonical_json import canonical_sha256


@dataclass(frozen=True, slots=True)
class OmittedProfileCase:
    """A suite case omitted for one explicit, stable reason code."""

    case_id: str
    reason: str

    def __post_init__(self) -> None:
        if not isinstance(self.case_id, str) or not self.case_id:
            raise ValidationError("Omitted profile case ID must be non-empty")
        if not isinstance(self.reason, str) or self.reason not in {
            "EXCLUDED_BY_CASE_ID",
            "EXCLUDED_BY_LABEL",
            "NOT_SELECTED_BY_PROFILE",
            "MAX_CASES_LIMIT",
            "MAX_REQUESTS_LIMIT",
        }:
            raise ValidationError("Omitted profile case reason is invalid")

    def to_dict(self) -> dict[str, str]:
        return {"case_id": self.case_id, "reason": self.reason}


@dataclass(frozen=True, slots=True)
class ProfileCaseSelection:
    """Immutable selection result with complete omitted-case accounting."""

    __hash__ = None  # type: ignore[assignment]

    profile: VerificationProfile
    profile_sha256: str
    total_case_count: int
    eligible_case_count: int
    selected_cases: tuple[TestCase, ...]
    omitted_cases: tuple[OmittedProfileCase, ...]
    request_multiplier: int
    effective_max_requests: int
    planned_request_count: int
    coverage_ratio: float

    def __post_init__(self) -> None:
        if not isinstance(self.profile, VerificationProfile):
            raise ValidationError("Profile selection requires a VerificationProfile")
        if (
            type(self.total_case_count) is not int
            or not 1 <= self.total_case_count <= MAX_PROFILE_CASES
        ):
            raise ValidationError(
                f"Profile selection total_case_count must be between 1 and {MAX_PROFILE_CASES}"
            )
        if (
            type(self.eligible_case_count) is not int
            or not 1 <= self.eligible_case_count <= self.total_case_count
        ):
            raise ValidationError("Profile selection eligible_case_count is invalid")
        selected = tuple(self.selected_cases)
        omitted = tuple(self.omitted_cases)
        if not selected or any(not isinstance(case, TestCase) for case in selected):
            raise ValidationError(
                "Profile selection must contain selected TestCase values"
            )
        if any(not isinstance(item, OmittedProfileCase) for item in omitted):
            raise ValidationError("Profile selection omitted cases are invalid")
        all_ids = tuple(case.case_id for case in selected) + tuple(
            item.case_id for item in omitted
        )
        if len(all_ids) != self.total_case_count or len(set(all_ids)) != len(all_ids):
            raise ValidationError(
                "Profile selection must account for every suite case exactly once"
            )
        if len(selected) > self.eligible_case_count:
            raise ValidationError("Profile selection exceeds the eligible case count")
        if (
            not isinstance(self.profile_sha256, str)
            or len(self.profile_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.profile_sha256)
        ):
            raise ValidationError(
                "Profile selection fingerprint must be lowercase SHA-256"
            )
        if (
            type(self.request_multiplier) is not int
            or not 1 <= self.request_multiplier <= 8
        ):
            raise ValidationError("Profile selection request multiplier is invalid")
        if (
            type(self.effective_max_requests) is not int
            or not 1 <= self.effective_max_requests <= MAX_PROFILE_REQUESTS
        ):
            raise ValidationError("Profile selection request ceiling is invalid")
        expected_requests = len(selected) * self.request_multiplier
        if (
            type(self.planned_request_count) is not int
            or self.planned_request_count != expected_requests
        ):
            raise ValidationError(
                "Profile selection planned request count is inconsistent"
            )
        if self.planned_request_count > self.effective_max_requests:
            raise ValidationError("Profile selection exceeds its request ceiling")
        expected_coverage = len(selected) / self.total_case_count
        try:
            finite_ratio = type(self.coverage_ratio) in (int, float) and math.isfinite(
                float(self.coverage_ratio)
            )
        except OverflowError:
            finite_ratio = False
        if (
            not finite_ratio
            or abs(float(self.coverage_ratio) - expected_coverage) > 1e-12
        ):
            raise ValidationError("Profile selection coverage ratio is inconsistent")
        object.__setattr__(self, "selected_cases", selected)
        object.__setattr__(self, "omitted_cases", omitted)
        object.__setattr__(self, "coverage_ratio", expected_coverage)

    @property
    def selected_case_ids(self) -> tuple[str, ...]:
        return tuple(case.case_id for case in self.selected_cases)

    def to_dict(self) -> dict[str, object]:
        return {
            "profile": self.profile.to_dict(),
            "profile_sha256": self.profile_sha256,
            "summary": {
                "total_case_count": self.total_case_count,
                "eligible_case_count": self.eligible_case_count,
                "selected_case_count": len(self.selected_cases),
                "omitted_case_count": len(self.omitted_cases),
                "coverage_ratio": self.coverage_ratio,
                "minimum_coverage": self.profile.minimum_coverage,
                "minimum_gate_coverage": self.profile.minimum_gate_coverage,
                "request_multiplier": self.request_multiplier,
                "planned_request_count": self.planned_request_count,
                "effective_max_requests": self.effective_max_requests,
            },
            "selected_case_ids": list(self.selected_case_ids),
            "omitted_cases": [item.to_dict() for item in self.omitted_cases],
        }


def select_profile_cases(
    suite: tuple[TestCase, ...],
    profile: VerificationProfile,
    *,
    request_multiplier: int = 1,
    minimum_coverage_floor: float | None = None,
) -> ProfileCaseSelection:
    """Select cases deterministically in suite order and enforce all budgets.

    Include case-ID and label selectors are ORed. Exclusions then take
    precedence. `max_cases` and `max_requests` cap selection in original suite
    order; no random sampling is used. The request budget counts only explicit
    inference POST attempts attributable to the selected cases (discovery GETs
    and benchmark samples have their own bounded budgets).
    """
    if not isinstance(suite, tuple) or not suite:
        raise ValidationError("A profile requires a non-empty immutable test suite")
    if len(suite) > MAX_PROFILE_CASES:
        raise ValidationError(
            f"Profile suite exceeds the hard limit of {MAX_PROFILE_CASES} cases"
        )
    if any(not isinstance(case, TestCase) for case in suite):
        raise ValidationError("Profile suite must contain TestCase values")
    case_ids = tuple(case.case_id for case in suite)
    if len(case_ids) != len(set(case_ids)):
        raise ValidationError("Profile suite case IDs must be unique")
    if type(request_multiplier) is not int or not 1 <= request_multiplier <= 8:
        raise ValidationError("request_multiplier must be between 1 and 8")
    if minimum_coverage_floor is not None:
        try:
            finite_floor = type(minimum_coverage_floor) in (
                int,
                float,
            ) and math.isfinite(float(minimum_coverage_floor))
        except OverflowError:
            finite_floor = False
        if not finite_floor or not 0.0 <= minimum_coverage_floor <= 1.0:
            raise ValidationError("minimum_coverage_floor must be between 0 and 1")

    effective_coverage_floor = max(
        profile.minimum_coverage,
        0.0 if minimum_coverage_floor is None else float(minimum_coverage_floor),
    )

    include_labels = set(profile.include_labels)
    include_ids = set(profile.include_case_ids)
    exclude_labels = set(profile.exclude_labels)
    exclude_ids = set(profile.exclude_case_ids)
    has_includes = bool(include_labels or include_ids)

    eligible: list[TestCase] = []
    omitted: list[OmittedProfileCase] = []
    for case in suite:
        labels = set(case.labels)
        if case.case_id in exclude_ids:
            omitted.append(OmittedProfileCase(case.case_id, "EXCLUDED_BY_CASE_ID"))
        elif labels & exclude_labels:
            omitted.append(OmittedProfileCase(case.case_id, "EXCLUDED_BY_LABEL"))
        elif has_includes and not (
            case.case_id in include_ids or labels & include_labels
        ):
            omitted.append(OmittedProfileCase(case.case_id, "NOT_SELECTED_BY_PROFILE"))
        else:
            eligible.append(case)

    if not eligible:
        raise ConfigurationError(
            f"Profile {profile.profile_id!r} selected no eligible cases"
        )

    effective_max_requests = min(
        MAX_PROFILE_REQUESTS,
        profile.max_requests
        if profile.max_requests is not None
        else MAX_PROFILE_REQUESTS,
    )
    request_case_limit = effective_max_requests // request_multiplier
    if request_case_limit < 1:
        raise ConfigurationError(
            "Profile request budget is smaller than the requests required for one case"
        )
    case_limit = min(
        MAX_PROFILE_CASES,
        profile.max_cases if profile.max_cases is not None else MAX_PROFILE_CASES,
        request_case_limit,
    )

    selected: list[TestCase] = []
    for case in eligible:
        if len(selected) >= case_limit:
            reason = (
                "MAX_CASES_LIMIT"
                if profile.max_cases is not None and len(selected) >= profile.max_cases
                else "MAX_REQUESTS_LIMIT"
            )
            omitted.append(OmittedProfileCase(case.case_id, reason))
        else:
            selected.append(case)

    if not selected:
        raise ConfigurationError(f"Profile {profile.profile_id!r} selected no cases")

    suite_order = {case_id: index for index, case_id in enumerate(case_ids)}
    omitted.sort(key=lambda item: suite_order[item.case_id])

    coverage_ratio = len(selected) / len(suite)
    if coverage_ratio + 1e-12 < effective_coverage_floor:
        raise ConfigurationError(
            "Selected case coverage "
            f"{coverage_ratio:.6f} is below effective profile minimum "
            f"{effective_coverage_floor:.6f}; no inference requests were sent"
        )

    planned_request_count = len(selected) * request_multiplier
    if planned_request_count > effective_max_requests:
        raise InternalError("Profile selection exceeded its inference request budget")

    return ProfileCaseSelection(
        profile=profile,
        profile_sha256=canonical_sha256(profile.to_dict()),
        total_case_count=len(suite),
        eligible_case_count=len(eligible),
        selected_cases=tuple(selected),
        omitted_cases=tuple(omitted),
        request_multiplier=request_multiplier,
        effective_max_requests=effective_max_requests,
        planned_request_count=planned_request_count,
        coverage_ratio=coverage_ratio,
    )
