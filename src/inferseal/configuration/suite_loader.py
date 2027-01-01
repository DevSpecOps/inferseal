"""Strict, bounded JSONL golden-suite loader."""

from __future__ import annotations

import base64
import binascii
import json
from pathlib import Path
from typing import Any

from inferseal.domain.errors import (
    ConfigurationError,
    UnsupportedCapabilityError,
    ValidationError,
)
from inferseal.domain.tensors import BinaryTensorPayload, TensorPayload
from inferseal.domain.test_cases import TestCase

SUITE_SCHEMA = "inferseal.suite.v1"
SUITE_SCHEMA_V2 = "inferseal.suite.v2"
MAX_SUITE_BYTES = 16_777_216
MAX_SUITE_LINE_BYTES = 1_048_576
MAX_SUITE_CASES = 10_000


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite number {value} is not permitted")


def _parse_line(line: str, line_number: int) -> dict[str, Any]:
    try:
        parsed = json.loads(
            line,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        raise ConfigurationError(
            f"Golden suite line {line_number} is not strict JSON"
        ) from exc
    if not isinstance(parsed, dict):
        raise ConfigurationError(
            f"Golden suite line {line_number} must be a JSON object"
        )
    return parsed


def _exact_keys(
    value: dict[str, Any], *, required: set[str], optional: set[str], line_number: int
) -> None:
    missing = required - value.keys()
    unknown = value.keys() - required - optional
    if missing:
        raise ConfigurationError(
            f"Golden suite line {line_number} is missing fields: {', '.join(sorted(missing))}"
        )
    if unknown:
        raise ConfigurationError(
            f"Golden suite line {line_number} has unknown fields: {', '.join(sorted(unknown))}"
        )


def _tensor_from_mapping(
    value: object, line_number: int, *, binary_format: bool = False
) -> TensorPayload:
    if not isinstance(value, dict):
        raise ConfigurationError(
            f"Golden suite line {line_number} tensor must be an object"
        )
    _exact_keys(
        value,
        required={"name", "datatype", "shape", "data"},
        optional=set(),
        line_number=line_number,
    )
    name = value["name"]
    datatype = value["datatype"]
    shape = value["shape"]
    if not isinstance(name, str) or not isinstance(datatype, str):
        raise ConfigurationError(
            f"Golden suite line {line_number} tensor identity must be strings"
        )
    if not isinstance(shape, list) or any(
        type(dimension) is not int for dimension in shape
    ):
        raise ConfigurationError(
            f"Golden suite line {line_number} tensor shape must be an integer array"
        )
    raw_data = value["data"]
    if binary_format:

        def decode_bytes(item: object) -> object:
            if isinstance(item, list):
                return [decode_bytes(child) for child in item]
            if isinstance(item, dict):
                if set(item) != {"base64"} or not isinstance(item["base64"], str):
                    raise ConfigurationError(
                        f"Golden suite line {line_number} has an invalid base64 BYTES value"
                    )
                encoded = item["base64"]
                try:
                    decoded = base64.b64decode(encoded.encode("ascii"), validate=True)
                except (UnicodeEncodeError, binascii.Error, ValueError) as exc:
                    raise ConfigurationError(
                        f"Golden suite line {line_number} has invalid base64 BYTES data"
                    ) from exc
                if base64.b64encode(decoded).decode("ascii") != encoded:
                    raise ConfigurationError(
                        f"Golden suite line {line_number} BYTES base64 must use canonical encoding"
                    )
                return decoded
            return item

        raw_data = decode_bytes(raw_data)
    try:
        tensor_type = BinaryTensorPayload if binary_format else TensorPayload
        return tensor_type(
            name=name, datatype=datatype, shape=tuple(shape), data=raw_data
        )
    except ValidationError as exc:
        raise ConfigurationError(
            f"Golden suite line {line_number} tensor is invalid: {exc}"
        ) from exc


def _case_from_mapping(
    value: dict[str, Any], line_number: int, *, binary_format: bool = False
) -> TestCase:
    _exact_keys(
        value,
        required={"case_id", "inputs"},
        optional={"expected_outputs", "atol", "rtol", "labels"},
        line_number=line_number,
    )
    case_id = value["case_id"]
    raw_inputs = value["inputs"]
    raw_outputs = value.get("expected_outputs")
    if "expected_outputs" in value and not isinstance(raw_outputs, list):
        raise ConfigurationError(
            f"Golden suite line {line_number} expected_outputs must be an array when present"
        )
    if not isinstance(case_id, str):
        raise ConfigurationError(
            f"Golden suite line {line_number} case_id must be a string"
        )
    if not isinstance(raw_inputs, list):
        raise ConfigurationError(
            f"Golden suite line {line_number} inputs must be an array"
        )
    labels = value.get("labels", [])
    if not isinstance(labels, list) or any(
        not isinstance(item, str) for item in labels
    ):
        raise ConfigurationError(
            f"Golden suite line {line_number} labels must be an array of strings"
        )
    atol = value.get("atol")
    rtol = value.get("rtol")
    if "atol" in value and atol is None:
        raise ConfigurationError(
            f"Golden suite line {line_number} atol must be numeric"
        )
    if "rtol" in value and rtol is None:
        raise ConfigurationError(
            f"Golden suite line {line_number} rtol must be numeric"
        )
    if atol is not None and type(atol) not in (int, float):
        raise ConfigurationError(
            f"Golden suite line {line_number} atol must be numeric"
        )
    if rtol is not None and type(rtol) not in (int, float):
        raise ConfigurationError(
            f"Golden suite line {line_number} rtol must be numeric"
        )
    try:
        return TestCase(
            case_id=case_id,
            inputs=tuple(
                _tensor_from_mapping(item, line_number, binary_format=binary_format)
                for item in raw_inputs
            ),
            expected_outputs=None
            if raw_outputs is None
            else tuple(
                _tensor_from_mapping(item, line_number, binary_format=binary_format)
                for item in raw_outputs
            ),
            atol=atol,
            rtol=rtol,
            labels=tuple(labels),
        )
    except (ValidationError, UnsupportedCapabilityError) as exc:
        raise ConfigurationError(
            f"Golden suite line {line_number} is invalid: {exc}"
        ) from exc


def load_test_suite(path: Path) -> tuple[TestCase, ...]:
    """Stream a versioned JSONL suite with strict byte, line and case limits.

    The source file is read one bounded line at a time. Parsed cases are retained
    in the returned immutable tuple, but their total count and source bytes have
    fixed ceilings. Line 1 is the mandatory document header; every subsequent
    non-empty line represents one test case in execution order.
    """
    try:
        declared_size = path.stat().st_size
        if declared_size > MAX_SUITE_BYTES:
            raise ConfigurationError(f"Golden suite exceeds {MAX_SUITE_BYTES} bytes")
        stream = path.open("rb")
    except ConfigurationError:
        raise
    except OSError as exc:
        raise ConfigurationError(f"Could not read golden suite file: {path}") from exc

    cases: list[TestCase] = []
    total_bytes = 0
    line_number = 0
    header_seen = False
    binary_format = False
    try:
        with stream:
            while True:
                # Include room for CRLF; one extra byte beyond this limit is
                # sufficient to prove a single line exceeds the hard ceiling.
                raw_line = stream.readline(MAX_SUITE_LINE_BYTES + 3)
                if not raw_line:
                    break
                line_number += 1
                total_bytes += len(raw_line)
                if total_bytes > MAX_SUITE_BYTES:
                    raise ConfigurationError(
                        f"Golden suite exceeds {MAX_SUITE_BYTES} bytes"
                    )
                content = raw_line
                if content.endswith(b"\n"):
                    content = content[:-1]
                    if content.endswith(b"\r"):
                        content = content[:-1]
                elif content.endswith(b"\r"):
                    content = content[:-1]
                if len(content) > MAX_SUITE_LINE_BYTES:
                    raise ConfigurationError(
                        f"Golden suite line {line_number} exceeds the per-line size limit"
                    )
                try:
                    line = content.decode("utf-8", errors="strict")
                except UnicodeDecodeError as exc:
                    raise ConfigurationError(
                        "Golden suite must be UTF-8 without a byte-order mark"
                    ) from exc
                if line_number == 1 and line.startswith("\ufeff"):
                    raise ConfigurationError(
                        "Golden suite must not contain a UTF-8 byte-order mark"
                    )

                if line_number == 1:
                    if not line.strip():
                        raise ConfigurationError(
                            "Golden suite is missing its version header"
                        )
                    header = _parse_line(line, line_number)
                    _exact_keys(
                        header,
                        required={"schema_version"},
                        optional=set(),
                        line_number=line_number,
                    )
                    schema_version = header["schema_version"]
                    if schema_version not in {SUITE_SCHEMA, SUITE_SCHEMA_V2}:
                        raise ConfigurationError(
                            "Golden suite schema_version must equal "
                            f"{SUITE_SCHEMA!r} or {SUITE_SCHEMA_V2!r}"
                        )
                    binary_format = schema_version == SUITE_SCHEMA_V2
                    header_seen = True
                    continue

                if not header_seen:
                    raise ConfigurationError(
                        "Golden suite is missing its version header"
                    )
                if not line.strip():
                    continue
                cases.append(
                    _case_from_mapping(
                        _parse_line(line, line_number),
                        line_number,
                        binary_format=binary_format,
                    )
                )
                if len(cases) > MAX_SUITE_CASES:
                    raise ConfigurationError(
                        f"Golden suite exceeds {MAX_SUITE_CASES} cases"
                    )
    except OSError as exc:
        raise ConfigurationError(f"Could not read golden suite file: {path}") from exc

    if not header_seen:
        raise ConfigurationError("Golden suite is missing its version header")
    if not cases:
        raise ConfigurationError("Golden suite must contain at least one test case")
    case_ids = tuple(case.case_id for case in cases)
    if len(case_ids) != len(set(case_ids)):
        raise ConfigurationError("Golden suite contains duplicate case_id values")
    return tuple(cases)
