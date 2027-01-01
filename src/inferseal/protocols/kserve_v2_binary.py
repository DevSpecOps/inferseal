"""Strict little-endian raw tensor codec shared by KServe V2 transports."""

from __future__ import annotations

import struct
from collections.abc import Iterator

from inferseal.domain.errors import ProtocolError, ValidationError
from inferseal.domain.tensors import (
    BinaryTensorPayload,
    TensorData,
    TensorPayload,
    TensorScalar,
)

# Fixed-width KServe V2 raw tensor segments use contiguous little-endian
# values without padding or strides. BYTES use uint32 little-endian lengths.
# BF16 is supported only by the gRPC raw-content adapter, not REST binary v2.
_STRUCT_FORMATS: dict[str, str] = {
    "BOOL": "B",
    "UINT8": "B",
    "UINT16": "H",
    "UINT32": "I",
    "UINT64": "Q",
    "INT8": "b",
    "INT16": "h",
    "INT32": "i",
    "INT64": "q",
    "FP16": "e",
    "FP32": "f",
    "FP64": "d",
}
_BYTES_LENGTH_FORMAT = "<I"
_BYTES_LENGTH_SIZE = struct.calcsize(_BYTES_LENGTH_FORMAT)


def _encode_bfloat16(value: float) -> bytes:
    """Encode a finite Python float as IEEE bfloat16, round-to-nearest-even."""
    try:
        (bits,) = struct.unpack("<I", struct.pack("<f", value))
    except (OverflowError, struct.error) as exc:
        raise ValidationError("Tensor value cannot be encoded as BF16") from exc
    rounded = (bits + 0x7FFF + ((bits >> 16) & 1)) >> 16
    if rounded & 0x7F80 == 0x7F80:
        raise ValidationError("Tensor value cannot be encoded as finite BF16")
    return struct.pack("<H", rounded)


def _decode_bfloat16(segment: bytes, offset: int) -> float:
    (bits,) = struct.unpack_from("<H", segment, offset)
    if bits & 0x7F80 == 0x7F80:
        raise ProtocolError("BF16 binary tensor contains a non-finite value")
    decoded = struct.unpack("<f", struct.pack("<I", bits << 16))[0]
    return float(decoded)


def _scalars(value: TensorData) -> Iterator[TensorScalar]:
    if isinstance(value, tuple):
        for item in value:
            yield from _scalars(item)
    else:
        yield value


def _expected_element_count(shape: tuple[int, ...]) -> int:
    count = 1
    for dimension in shape:
        if type(dimension) is not int or dimension < 0:
            raise ValidationError(
                "Binary tensor dimensions must be non-negative integers"
            )
        count *= dimension
    return count


def encode_binary_tensor(
    tensor: TensorPayload,
    *,
    max_bytes: int = 64 * 1024 * 1024,
) -> bytes:
    """Encode a validated tensor into one contiguous little-endian segment."""
    if not isinstance(tensor, TensorPayload):
        raise ValidationError(
            "Binary tensor transport requires a validated tensor payload"
        )
    if type(max_bytes) is not int or not 1 <= max_bytes <= 2**31 - 1:
        raise ValidationError("max_bytes must be between 1 and 2^31-1")
    values = tuple(_scalars(tensor.data))
    expected_count = _expected_element_count(tensor.shape)
    if len(values) != expected_count:
        raise ValidationError("Binary tensor element count does not match its shape")
    if tensor.datatype == "BYTES":
        output = bytearray()
        for value in values:
            if isinstance(value, str):
                raw = value.encode("utf-8", errors="strict")
            elif isinstance(value, bytes):
                raw = value
            else:  # defensive; BinaryTensorPayload validates first
                raise ValidationError("BYTES tensor values must be strings or bytes")
            if len(raw) > 2**32 - 1:
                raise ValidationError("A BYTES tensor element exceeds uint32 length")
            required = _BYTES_LENGTH_SIZE + len(raw)
            if len(output) + required > max_bytes:
                raise ValidationError("Binary tensor segment exceeds its byte limit")
            output.extend(struct.pack(_BYTES_LENGTH_FORMAT, len(raw)))
            output.extend(raw)
        return bytes(output)

    if tensor.datatype == "BF16":
        if expected_count * 2 > max_bytes:
            raise ValidationError("Binary tensor segment exceeds its byte limit")
        output = bytearray()
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValidationError("BF16 tensor values must be numeric")
            output.extend(_encode_bfloat16(float(value)))
        return bytes(output)

    format_code = _STRUCT_FORMATS.get(tensor.datatype)
    if format_code is None:
        raise ValidationError(
            f"Unsupported KServe binary tensor datatype {tensor.datatype!r}"
        )
    item_size = struct.calcsize("<" + format_code)
    total_size = len(values) * item_size
    if total_size > max_bytes:
        raise ValidationError("Binary tensor segment exceeds its byte limit")
    output = bytearray(total_size)
    offset = 0
    for value in values:
        if tensor.datatype == "BOOL":
            scalar = 1 if value is True else 0 if value is False else value
            if type(scalar) is not int or scalar not in (0, 1):
                raise ValidationError(
                    "BOOL binary values must be exactly true/false or 0/1"
                )
        elif tensor.datatype in {"FP16", "FP32", "FP64"}:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValidationError("Floating tensor values must be numeric")
            scalar = float(value)  # Tensor model has already rejected NaN/Infinity.
        else:
            scalar = value
        try:
            struct.pack_into("<" + format_code, output, offset, scalar)
        except (OverflowError, struct.error, TypeError) as exc:
            raise ValidationError(
                f"Tensor value cannot be encoded as {tensor.datatype}"
            ) from exc
        offset += item_size
    return bytes(output)


def decode_binary_tensor(
    *,
    name: str,
    datatype: str,
    shape: tuple[int, ...],
    segment: bytes,
    max_elements: int = 10_000_000,
) -> BinaryTensorPayload:
    """Decode one exact-size KServe binary segment into a typed tensor."""
    if not isinstance(segment, bytes):
        raise ProtocolError("Binary tensor segment must be bytes")
    if type(max_elements) is not int or not 1 <= max_elements <= 100_000_000:
        raise ValidationError("max_elements must be between 1 and 100000000")
    try:
        element_count = _expected_element_count(shape)
    except ValidationError as exc:
        raise ProtocolError("Binary tensor shape is invalid") from exc
    if element_count > max_elements:
        raise ProtocolError("Binary tensor shape exceeds the configured element limit")

    values: list[TensorScalar] = []
    if datatype == "BYTES":
        offset = 0
        for _ in range(element_count):
            if len(segment) - offset < _BYTES_LENGTH_SIZE:
                raise ProtocolError(
                    "BYTES tensor segment is truncated before a length prefix"
                )
            (length,) = struct.unpack_from(_BYTES_LENGTH_FORMAT, segment, offset)
            offset += _BYTES_LENGTH_SIZE
            if length > len(segment) - offset:
                raise ProtocolError(
                    "BYTES tensor segment is truncated within an element"
                )
            values.append(segment[offset : offset + length])
            offset += length
        if offset != len(segment):
            raise ProtocolError(
                "BYTES tensor segment contains unclaimed trailing bytes"
            )
    elif datatype == "BF16":
        expected_size = element_count * 2
        if len(segment) != expected_size:
            raise ProtocolError(
                f"Binary BF16 tensor segment has {len(segment)} bytes; expected {expected_size}"
            )
        values.extend(
            _decode_bfloat16(segment, offset) for offset in range(0, expected_size, 2)
        )
    else:
        format_code = _STRUCT_FORMATS.get(datatype)
        if format_code is None:
            raise ProtocolError(
                f"Unsupported KServe binary tensor datatype {datatype!r}"
            )
        item_size = struct.calcsize("<" + format_code)
        expected_size = element_count * item_size
        if len(segment) != expected_size:
            raise ProtocolError(
                f"Binary {datatype} tensor segment has {len(segment)} bytes; expected {expected_size}"
            )
        for offset in range(0, expected_size, item_size):
            (value,) = struct.unpack_from("<" + format_code, segment, offset)
            if datatype == "BOOL":
                if value not in (0, 1):
                    raise ProtocolError(
                        "BOOL binary tensor bytes must be exactly 0 or 1"
                    )
                values.append(bool(value))
            else:
                values.append(value)

    try:
        return BinaryTensorPayload(
            name=name,
            datatype=datatype,
            shape=shape,
            data=tuple(values),
        )
    except ValidationError as exc:
        raise ProtocolError(
            "Decoded binary tensor does not match its declared metadata"
        ) from exc
