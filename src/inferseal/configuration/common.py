"""Strict bounded JSON loading helpers shared by configuration loaders."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from inferseal.domain.errors import ConfigurationError

MAX_CONFIG_BYTES = 1_048_576


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite number {value} is not permitted")


def load_json_object(
    path: Path, *, max_bytes: int = MAX_CONFIG_BYTES
) -> dict[str, Any]:
    """Read one strict UTF-8 JSON object, rejecting duplicate keys and NaN."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ConfigurationError(f"Could not read configuration file: {path}") from exc
    if len(raw) > max_bytes:
        raise ConfigurationError(
            f"Configuration file exceeds {max_bytes} bytes: {path}"
        )
    try:
        text = raw.decode("utf-8", errors="strict")
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ConfigurationError(
            f"Configuration file is not valid strict UTF-8 JSON: {path}"
        ) from exc
    if not isinstance(parsed, dict):
        raise ConfigurationError("Configuration document must be a JSON object")
    return parsed


def require_exact_keys(
    value: dict[str, Any], *, required: set[str], optional: set[str], context: str
) -> None:
    missing = required - value.keys()
    unknown = value.keys() - required - optional
    if missing:
        raise ConfigurationError(
            f"{context} is missing required fields: {', '.join(sorted(missing))}"
        )
    if unknown:
        raise ConfigurationError(
            f"{context} contains unknown fields: {', '.join(sorted(unknown))}"
        )


def require_string(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ConfigurationError(f"{field_name} must be a non-empty trimmed string")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ConfigurationError(f"{field_name} must not contain control characters")
    return value


def require_number(value: object, field_name: str) -> float:
    if type(value) not in (int, float):
        raise ConfigurationError(f"{field_name} must be a number")
    try:
        number = float(cast(int | float, value))
    except OverflowError as exc:
        raise ConfigurationError(f"{field_name} must be finite") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise ConfigurationError(f"{field_name} must be finite")
    return number


def require_integer(value: object, field_name: str) -> int:
    if type(value) is not int:
        raise ConfigurationError(f"{field_name} must be an integer")
    return value
