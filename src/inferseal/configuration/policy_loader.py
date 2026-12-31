"""Strict JSON policy loader."""

from __future__ import annotations

from pathlib import Path

from inferseal.configuration.common import (
    load_json_object,
    require_exact_keys,
    require_integer,
    require_number,
    require_string,
)
from inferseal.domain.errors import ConfigurationError, ValidationError
from inferseal.domain.policy import Policy

POLICY_SCHEMA = "inferseal.policy.v1"


def policy_from_mapping(value: dict[str, object]) -> Policy:
    required = {"schema_version", "policy_id", "required_checks"}
    optional = {"atol", "rtol", "minimum_benchmark_samples"}
    require_exact_keys(value, required=required, optional=optional, context="Policy")
    if value["schema_version"] != POLICY_SCHEMA:
        raise ConfigurationError(f"schema_version must equal {POLICY_SCHEMA!r}")
    raw_checks = value["required_checks"]
    if not isinstance(raw_checks, list) or any(
        not isinstance(item, str) for item in raw_checks
    ):
        raise ConfigurationError("required_checks must be an array of strings")
    try:
        return Policy(
            policy_id=require_string(value["policy_id"], "policy_id"),
            required_checks=tuple(raw_checks),
            atol=0.0 if "atol" not in value else require_number(value["atol"], "atol"),
            rtol=0.0 if "rtol" not in value else require_number(value["rtol"], "rtol"),
            minimum_benchmark_samples=(
                30
                if "minimum_benchmark_samples" not in value
                else require_integer(
                    value["minimum_benchmark_samples"], "minimum_benchmark_samples"
                )
            ),
        )
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc


def load_policy(path: Path) -> Policy:
    """Load a policy and reject vacuous or ambiguous documents."""
    return policy_from_mapping(load_json_object(path))
