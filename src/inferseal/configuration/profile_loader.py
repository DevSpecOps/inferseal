"""Strict loader for named and user-authored verification profiles."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from inferseal.domain.errors import ConfigurationError, ValidationError
from inferseal.domain.verification_profile import BUILTIN_PROFILES, VerificationProfile

PROFILE_SCHEMA = "inferseal.verification-profile.v1"
MAX_PROFILE_FILE_BYTES = 65_536
_REQUIRED_KEYS = {"schema_version", "profile_id"}
_OPTIONAL_KEYS = {
    "include_labels",
    "include_case_ids",
    "exclude_labels",
    "exclude_case_ids",
    "max_cases",
    "max_requests",
    "max_duration_seconds",
    "minimum_coverage",
    "minimum_gate_coverage",
}


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite number {value} is not permitted")


def profile_from_mapping(value: object) -> VerificationProfile:
    """Validate an already-parsed strict profile mapping."""
    if not isinstance(value, dict):
        raise ConfigurationError("Verification profile must be a JSON object")
    missing = _REQUIRED_KEYS - value.keys()
    unknown = value.keys() - _REQUIRED_KEYS - _OPTIONAL_KEYS
    if missing:
        raise ConfigurationError(
            "Verification profile is missing fields: " + ", ".join(sorted(missing))
        )
    if unknown:
        raise ConfigurationError(
            "Verification profile has unknown fields: " + ", ".join(sorted(unknown))
        )
    if value["schema_version"] != PROFILE_SCHEMA:
        raise ConfigurationError(
            f"Verification profile schema_version must equal {PROFILE_SCHEMA!r}"
        )

    selectors: dict[str, tuple[str, ...]] = {}
    for field_name in (
        "include_labels",
        "include_case_ids",
        "exclude_labels",
        "exclude_case_ids",
    ):
        raw = value.get(field_name, [])
        if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
            raise ConfigurationError(
                f"Verification profile {field_name} must be an array of strings"
            )
        selectors[field_name] = tuple(raw)

    def optional_int(field_name: str) -> int | None:
        if field_name not in value:
            return None
        raw = value[field_name]
        if type(raw) is not int:
            raise ConfigurationError(
                f"Verification profile {field_name} must be an integer"
            )
        return raw

    def optional_number(
        field_name: str, *, default: float | None = None
    ) -> float | None:
        if field_name not in value:
            return default
        raw = value[field_name]
        if type(raw) not in (int, float):
            raise ConfigurationError(
                f"Verification profile {field_name} must be numeric"
            )
        try:
            return float(raw)
        except OverflowError as exc:
            raise ConfigurationError(
                f"Verification profile {field_name} is outside the supported numeric range"
            ) from exc

    max_cases = optional_int("max_cases")
    max_requests = optional_int("max_requests")
    max_duration_seconds = optional_number("max_duration_seconds")
    minimum_coverage = optional_number("minimum_coverage", default=0.0)
    minimum_gate_coverage = optional_number("minimum_gate_coverage")

    try:
        return VerificationProfile(
            profile_id=value["profile_id"],
            **selectors,
            max_cases=max_cases,
            max_requests=max_requests,
            max_duration_seconds=max_duration_seconds,
            minimum_coverage=(0.0 if minimum_coverage is None else minimum_coverage),
            minimum_gate_coverage=minimum_gate_coverage,
        )
    except (ValidationError, TypeError) as exc:
        raise ConfigurationError(f"Verification profile is invalid: {exc}") from exc


def load_verification_profile(source: str | Path) -> VerificationProfile:
    """Load a built-in profile name or a bounded strict JSON profile file."""
    if isinstance(source, str) and source in BUILTIN_PROFILES:
        return BUILTIN_PROFILES[source]
    path = Path(source)
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_PROFILE_FILE_BYTES + 1)
        if len(raw) > MAX_PROFILE_FILE_BYTES:
            raise ConfigurationError(
                f"Verification profile exceeds {MAX_PROFILE_FILE_BYTES} bytes"
            )
    except ConfigurationError:
        raise
    except OSError as exc:
        if isinstance(source, str):
            valid_names = ", ".join(sorted(BUILTIN_PROFILES))
            raise ConfigurationError(
                f"Unknown built-in profile or unreadable profile file; "
                f"built-ins: {valid_names}"
            ) from exc
        raise ConfigurationError("Could not read verification profile file") from exc
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ConfigurationError("Verification profile must not contain a UTF-8 BOM")
    try:
        text = raw.decode("utf-8", errors="strict")
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        RecursionError,
    ) as exc:
        raise ConfigurationError(
            "Verification profile is not strict UTF-8 JSON"
        ) from exc
    return profile_from_mapping(parsed)
