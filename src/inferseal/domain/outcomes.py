"""Shared verification, check and process outcome vocabulary."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum

from inferseal.domain.errors import ValidationError


class GateOutcome(StrEnum):
    """The only terminal outcomes of a release gate.

    PASS is a public result label, not a secret or credential.
    """

    PASS = "PASS"  # nosec B105
    FAIL = "FAIL"
    ERROR = "ERROR"


class CheckState(StrEnum):
    """Execution state of an individual check; PASS is a public status label."""

    PASS = "PASS"  # nosec B105
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"
    NOT_RUN = "NOT_RUN"


class ExitCode(IntEnum):
    """Stable CLI exit codes from the CLI specification."""

    SUCCESS = 0
    VERIFICATION_FAILED = 1
    INVALID_INPUT = 2
    EXECUTION_ERROR = 3
    INTEGRITY_ERROR = 4
    INTERNAL_ERROR = 5


@dataclass(frozen=True, slots=True)
class GateCoverage:
    """Partition of all policy-required checks for one gate evaluation."""

    required_total: int
    passed: int
    failed: int
    errored: int
    skipped: int
    not_run: int

    def __post_init__(self) -> None:
        counts = (
            self.required_total,
            self.passed,
            self.failed,
            self.errored,
            self.skipped,
            self.not_run,
        )
        if any(type(value) is not int or value < 0 for value in counts):
            raise ValidationError("Coverage counts must be non-negative integers")
        if self.required_total != sum(counts[1:]):
            raise ValidationError(
                "Coverage counts must partition required_total exactly"
            )

    @property
    def outcome(self) -> GateOutcome:
        """Return a fail-closed outcome; incomplete evidence can never PASS."""
        if self.required_total == 0:
            return GateOutcome.ERROR
        if self.errored or self.skipped or self.not_run:
            return GateOutcome.ERROR
        if self.failed:
            return GateOutcome.FAIL
        return GateOutcome.PASS
