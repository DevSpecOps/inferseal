"""Versioned canonical JSON primitives for reproducible evidence hashes."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping

from inferseal.domain.errors import ValidationError

CANONICALIZATION_ID = "inferseal.canonical-json.v1"


def _validate_json_value(value: object, path: str = "$") -> None:
    if value is None or type(value) in (str, int, bool):
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise ValidationError(f"Non-finite number is not valid JSON at {path}")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValidationError(f"JSON object key must be a string at {path}")
            _validate_json_value(item, f"{path}.{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{path}[{index}]")
        return
    raise ValidationError(f"Unsupported JSON value type at {path}")


def canonical_json_bytes(value: object) -> bytes:
    """Serialize JSON data with stable keys, separators and finite numbers only."""
    _validate_json_value(value)
    try:
        serialized = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return serialized.encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ValidationError(
            "Value cannot be represented as canonical UTF-8 JSON"
        ) from exc


def canonical_sha256(value: object) -> str:
    """Return the lowercase SHA-256 digest of canonical JSON bytes."""
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()
