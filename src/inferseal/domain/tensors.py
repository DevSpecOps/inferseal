"""Typed tensor metadata and JSON tensor payload values."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TypeAlias

from inferseal.domain.errors import ValidationError

TensorScalar: TypeAlias = str | int | float | bool
TensorData: TypeAlias = TensorScalar | tuple["TensorData", ...]


def _non_empty_text(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValidationError(f"{field_name} must be a non-empty, trimmed string")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValidationError(f"{field_name} must not contain control characters")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValidationError(f"{field_name} must be valid Unicode") from exc


def _freeze_tensor_data(value: object) -> TensorData:
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_tensor_data(item) for item in value)
    if type(value) in (str, int, bool):
        return value  # type: ignore[return-value]
    if type(value) is float:
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValidationError("Tensor data must not contain NaN or infinity")
        return numeric_value
    raise ValidationError("Tensor data must contain only JSON scalar values and arrays")


def _nested_shape(value: TensorData) -> tuple[int, ...]:
    if not isinstance(value, tuple):
        return ()
    if not value:
        return (0,)
    child_shapes = tuple(_nested_shape(child) for child in value)
    if any(shape != child_shapes[0] for shape in child_shapes[1:]):
        raise ValidationError("Nested tensor arrays must be rectangular")
    return (len(value), *child_shapes[0])


def _element_count(value: TensorData) -> int:
    if not isinstance(value, tuple):
        return 1
    return sum(_element_count(item) for item in value)


def _shape_element_count(shape: tuple[int, ...]) -> int:
    count = 1
    for dimension in shape:
        count *= dimension
    return count


def _normalize_shape(value: object, *, allow_dynamic: bool) -> tuple[int, ...]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError("Tensor shape must be an integer sequence")
    shape = tuple(value)
    for dimension in shape:
        if type(dimension) is not int:
            raise ValidationError("Tensor dimensions must be integers")
        if dimension < (-1 if allow_dynamic else 0):
            raise ValidationError(
                "Tensor dimensions must be non-negative (or -1 in metadata)"
            )
    return shape


@dataclass(frozen=True, slots=True)
class TensorMetadata:
    """One input/output tensor declaration from model metadata."""

    name: str
    datatype: str
    shape: tuple[int, ...]

    def __post_init__(self) -> None:
        _non_empty_text(self.name, "Tensor name")
        _non_empty_text(self.datatype, "Tensor datatype")
        object.__setattr__(
            self, "shape", _normalize_shape(self.shape, allow_dynamic=True)
        )


@dataclass(frozen=True, slots=True)
class TensorPayload:
    """A JSON-compatible tensor value used by a golden test case.

    The data tree is copied into tuples to prevent caller mutation after
    validation. Flat one-dimensional JSON arrays are accepted when their
    element count matches the declared shape.
    """

    name: str
    datatype: str
    shape: tuple[int, ...]
    data: TensorData

    def __post_init__(self) -> None:
        _non_empty_text(self.name, "Tensor name")
        _non_empty_text(self.datatype, "Tensor datatype")
        normalized_shape = _normalize_shape(self.shape, allow_dynamic=False)
        frozen_data = _freeze_tensor_data(self.data)
        expected_count = _shape_element_count(normalized_shape)
        actual_count = _element_count(frozen_data)
        actual_shape = _nested_shape(frozen_data)
        is_flat_representation = (
            len(normalized_shape) > 1
            and isinstance(frozen_data, tuple)
            and len(actual_shape) == 1
        )
        if actual_count != expected_count or not (
            actual_shape == normalized_shape or is_flat_representation
        ):
            raise ValidationError(
                f"Tensor {self.name!r} data does not match declared shape {normalized_shape!r}"
            )
        object.__setattr__(self, "shape", normalized_shape)
        object.__setattr__(self, "data", frozen_data)

    def to_dict(self) -> dict[str, object]:
        """Return a fresh JSON-serializable representation."""
        return {
            "name": self.name,
            "datatype": self.datatype,
            "shape": list(self.shape),
            "data": _thaw_tensor_data(self.data),
        }


def _thaw_tensor_data(value: TensorData) -> TensorScalar | list[object]:
    if isinstance(value, tuple):
        return [_thaw_tensor_data(item) for item in value]
    return value
