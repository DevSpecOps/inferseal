"""Explicit policy values for gate evaluation."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from inferseal.domain.errors import ValidationError

_CHECK_ID = re.compile(r"[a-z][a-z0-9_.-]{0,127}\Z")


def _validate_tolerance(value: float, field_name: str) -> None:
    if type(value) not in (int, float) or value < 0:
        raise ValidationError(f"{field_name} must be a finite non-negative number")
    try:
        finite = math.isfinite(float(value))
    except OverflowError:
        finite = False
    if not finite:
        raise ValidationError(f"{field_name} must be a finite non-negative number")


@dataclass(frozen=True, slots=True)
class Policy:
    """A non-vacuous policy with an explicit required-check set."""

    policy_id: str
    required_checks: tuple[str, ...]
    atol: float = 0.0
    rtol: float = 0.0
    minimum_benchmark_samples: int = 30
    unsupported_check_behavior: str = "ERROR"
    skipped_check_behavior: str = "ERROR"

    def __post_init__(self) -> None:
        if (
            not isinstance(self.policy_id, str)
            or not self.policy_id
            or self.policy_id.strip() != self.policy_id
        ):
            raise ValidationError("Policy ID must be a non-empty trimmed string")
        checks = tuple(self.required_checks)
        if not checks:
            raise ValidationError(
                "Policy must require at least one check; empty policies are invalid"
            )
        if any(
            not isinstance(check, str) or not _CHECK_ID.fullmatch(check)
            for check in checks
        ):
            raise ValidationError("Policy contains an invalid required check ID")
        if len(checks) != len(set(checks)):
            raise ValidationError("Policy required_checks must be unique")
        _validate_tolerance(self.atol, "atol")
        _validate_tolerance(self.rtol, "rtol")
        if (
            type(self.minimum_benchmark_samples) is not int
            or self.minimum_benchmark_samples < 1
        ):
            raise ValidationError(
                "minimum_benchmark_samples must be a positive integer"
            )
        object.__setattr__(self, "required_checks", checks)
        for field_name, behavior in (
            ("unsupported_check_behavior", self.unsupported_check_behavior),
            ("skipped_check_behavior", self.skipped_check_behavior),
        ):
            if not isinstance(behavior, str) or behavior not in {"ERROR", "FAIL"}:
                raise ValidationError(f"{field_name} must be 'ERROR' or 'FAIL'")
