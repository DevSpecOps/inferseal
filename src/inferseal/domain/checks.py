"""Check records and fail-closed required-check coverage accounting."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from inferseal.domain.errors import ValidationError
from inferseal.domain.outcomes import CheckState, GateCoverage


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Safe summary of one executed or explicitly unexecuted check."""

    check_id: str
    category: str
    state: CheckState
    required: bool
    summary: str
    diagnostic_code: str | None = None

    def __post_init__(self) -> None:
        for label, value in (
            ("check_id", self.check_id),
            ("category", self.category),
            ("summary", self.summary),
        ):
            if not isinstance(value, str) or not value or value.strip() != value:
                raise ValidationError(
                    f"CheckResult {label} must be a non-empty trimmed string"
                )
        if not isinstance(self.state, CheckState):
            raise ValidationError("CheckResult state must be a CheckState")
        if type(self.required) is not bool:
            raise ValidationError("CheckResult required must be a boolean")
        if self.diagnostic_code is not None and (
            not isinstance(self.diagnostic_code, str)
            or not self.diagnostic_code
            or self.diagnostic_code.strip() != self.diagnostic_code
        ):
            raise ValidationError(
                "diagnostic_code must be None or a non-empty trimmed string"
            )


def calculate_coverage(
    expected_required_check_ids: Sequence[str], results: Iterable[CheckResult]
) -> GateCoverage:
    """Partition every required check into a recorded state or NOT_RUN."""
    expected = tuple(expected_required_check_ids)
    if not expected or any(not item for item in expected):
        raise ValidationError("Required check IDs must be a non-empty sequence")
    if len(expected) != len(set(expected)):
        raise ValidationError("Expected required check IDs must be unique")

    by_id: dict[str, CheckResult] = {}
    for result in results:
        if result.check_id in by_id:
            raise ValidationError(f"Duplicate check result for {result.check_id!r}")
        by_id[result.check_id] = result

    counts = {state: 0 for state in CheckState}
    expected_set = set(expected)
    unexpected_required = [
        item.check_id
        for item in by_id.values()
        if item.required and item.check_id not in expected_set
    ]
    if unexpected_required:
        raise ValidationError(
            "Unexpected required check results: "
            + ", ".join(sorted(unexpected_required))
        )

    for check_id in expected:
        matched = by_id.get(check_id)
        if matched is None:
            counts[CheckState.NOT_RUN] += 1
            continue
        if not matched.required:
            raise ValidationError(
                f"Expected required check {check_id!r} is marked optional"
            )
        counts[matched.state] += 1

    return GateCoverage(
        required_total=len(expected),
        passed=counts[CheckState.PASS],
        failed=counts[CheckState.FAIL],
        errored=counts[CheckState.ERROR],
        skipped=counts[CheckState.SKIPPED],
        not_run=counts[CheckState.NOT_RUN],
    )
