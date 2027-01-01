"""Typed tensor metadata and JSON tensor payload values."""

from __future__ import annotations

import base64
import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypeAlias

from inferseal.domain.errors import UnsupportedCapabilityError, ValidationError

TensorScalar: TypeAlias = str | bytes | int | float | bool
TensorData: TypeAlias = TensorScalar | tuple["TensorData", ...]

# Explicit JSON REST profile. FP16/BF16 are deliberately excluded because the
# protocol does not define a portable explicit-JSON numeric representation.
SUPPORTED_JSON_DATATYPES = frozenset(
    {
        "BOOL",
        "UINT8",
        "UINT16",
        "UINT32",
        "UINT64",
        "INT8",
        "INT16",
        "INT32",
        "INT64",
        "FP32",
        "FP64",
        "BYTES",
    }
)
SUPPORTED_RAW_DATATYPES = SUPPORTED_JSON_DATATYPES | {"FP16", "BF16"}
_INTEGER_RANGES = {
    "UINT8": (0, 2**8 - 1),
    "UINT16": (0, 2**16 - 1),
    "UINT32": (0, 2**32 - 1),
    "UINT64": (0, 2**64 - 1),
    "INT8": (-(2**7), 2**7 - 1),
    "INT16": (-(2**15), 2**15 - 1),
    "INT32": (-(2**31), 2**31 - 1),
    "INT64": (-(2**63), 2**63 - 1),
}
_MAX_FP32 = 3.4028234663852886e38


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
    if type(value) in (str, bytes, int, bool):
        return value  # type: ignore[return-value]
    if type(value) is float:
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValidationError("Tensor data must not contain NaN or infinity")
        return numeric_value
    raise ValidationError(
        "Tensor data must contain only supported scalar values and arrays"
    )


def _iter_scalars(value: TensorData) -> Iterator[TensorScalar]:
    if isinstance(value, tuple):
        for item in value:
            yield from _iter_scalars(item)
    else:
        yield value


def _validate_datatype_data(
    datatype: str, data: TensorData, *, allow_raw: bool = False
) -> None:
    supported = SUPPORTED_RAW_DATATYPES if allow_raw else SUPPORTED_JSON_DATATYPES
    if datatype not in supported:
        profile = "raw tensor" if allow_raw else "JSON"
        raise UnsupportedCapabilityError(
            f"{profile} tensor datatype {datatype!r} is not supported by this InferSeal profile"
        )
    for value in _iter_scalars(data):
        if datatype == "BOOL":
            valid = type(value) is bool
        elif datatype == "BYTES":
            if type(value) is bytes:
                valid = allow_raw
            elif type(value) is str:
                try:
                    value.encode("utf-8", errors="strict")
                except UnicodeEncodeError as exc:
                    raise ValidationError(
                        "BYTES tensor values must be valid Unicode"
                    ) from exc
                valid = True
            else:
                valid = False
        elif datatype in _INTEGER_RANGES:
            lower, upper = _INTEGER_RANGES[datatype]
            valid = type(value) is int and lower <= value <= upper
        elif datatype in {"FP16", "BF16", "FP32", "FP64"}:
            valid = type(value) in (int, float)
            if valid:
                try:
                    number = float(value)
                except OverflowError:
                    valid = False
                else:
                    maximum = {
                        "FP16": 65504.0,
                        "BF16": 3.3895313892515355e38,
                        "FP32": _MAX_FP32,
                    }.get(datatype)
                    valid = math.isfinite(number) and (
                        maximum is None or abs(number) <= maximum
                    )
        else:  # Defensive: the allowlist above is the only supported source.
            valid = False
        if not valid:
            raise ValidationError(
                f"Tensor data values do not match declared datatype {datatype}"
            )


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
        _validate_datatype_data(self.datatype, frozen_data)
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


def _normalize_binary_bytes(value: TensorData) -> TensorData:
    if isinstance(value, tuple):
        return tuple(_normalize_binary_bytes(item) for item in value)
    if isinstance(value, str):
        try:
            return value.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise ValidationError("BYTES tensor strings must be valid UTF-8") from exc
    return value


@dataclass(frozen=True, slots=True)
class BinaryTensorPayload(TensorPayload):
    """Tensor payload for explicit raw-content transports.

    This is used with suite-v2/capsule-v2 and transport adapters that explicitly
    support each datatype (REST binary excludes BF16; gRPC raw content supports it).
    The original ``TensorPayload`` remains restricted to the JSON datatype profile.
    """

    def __post_init__(self) -> None:
        _non_empty_text(self.name, "Tensor name")
        _non_empty_text(self.datatype, "Tensor datatype")
        normalized_shape = _normalize_shape(self.shape, allow_dynamic=False)
        frozen_data = _freeze_tensor_data(self.data)
        if self.datatype == "BYTES":
            frozen_data = _normalize_binary_bytes(frozen_data)
        _validate_datatype_data(self.datatype, frozen_data, allow_raw=True)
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


def _thaw_tensor_data(value: TensorData) -> object:
    if isinstance(value, tuple):
        return [_thaw_tensor_data(item) for item in value]
    if isinstance(value, bytes):
        return {"base64": base64.b64encode(value).decode("ascii")}
    return value
