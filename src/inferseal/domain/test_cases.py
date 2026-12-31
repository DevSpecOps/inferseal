"""Typed, immutable golden inference test cases."""

from __future__ import annotations

import math
from dataclasses import dataclass

from inferseal.domain.errors import ValidationError
from inferseal.domain.tensors import TensorPayload


def _validate_tolerance(value: float | None, field_name: str) -> None:
    if value is None:
        return
    if type(value) not in (int, float) or value < 0:
        raise ValidationError(f"{field_name} must be a finite non-negative number")
    try:
        finite = math.isfinite(float(value))
    except OverflowError:
        finite = False
    if not finite:
        raise ValidationError(f"{field_name} must be a finite non-negative number")


def _validate_unique_tensors(tensors: tuple[TensorPayload, ...], label: str) -> None:
    if any(not isinstance(item, TensorPayload) for item in tensors):
        raise ValidationError(f"{label} must contain TensorPayload values")
    names = tuple(item.name for item in tensors)
    if len(names) != len(set(names)):
        raise ValidationError(f"{label} contains duplicate tensor names")


@dataclass(frozen=True, slots=True)
class TestCase:
    """One explicitly supplied inference vector and optional expected outputs."""

    case_id: str
    inputs: tuple[TensorPayload, ...]
    expected_outputs: tuple[TensorPayload, ...] | None = None
    atol: float | None = None
    rtol: float | None = None
    labels: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if (
            not isinstance(self.case_id, str)
            or not self.case_id
            or self.case_id.strip() != self.case_id
            or any(
                ord(character) < 32 or ord(character) == 127
                for character in self.case_id
            )
        ):
            raise ValidationError("Test case ID must be a non-empty trimmed string")
        inputs = tuple(self.inputs)
        if not inputs:
            raise ValidationError("A test case must contain at least one input tensor")
        _validate_unique_tensors(inputs, "Test case inputs")
        outputs = (
            None if self.expected_outputs is None else tuple(self.expected_outputs)
        )
        if outputs is not None:
            if not outputs:
                raise ValidationError("expected_outputs must be omitted or non-empty")
            _validate_unique_tensors(outputs, "Test case expected_outputs")
        _validate_tolerance(self.atol, "atol")
        _validate_tolerance(self.rtol, "rtol")
        labels = tuple(self.labels)
        if any(
            not isinstance(label, str) or not label or label.strip() != label
            for label in labels
        ):
            raise ValidationError("Labels must be non-empty trimmed strings")
        if len(labels) != len(set(labels)):
            raise ValidationError("Labels must be unique")
        object.__setattr__(self, "inputs", inputs)
        object.__setattr__(self, "expected_outputs", outputs)
        object.__setattr__(self, "labels", labels)
