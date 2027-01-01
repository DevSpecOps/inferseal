"""Canonical, credential-redacted fingerprints for gate input artifacts."""

from __future__ import annotations

import base64
import hashlib
from typing import Any

from inferseal.configuration.target import (
    BinaryTargetConfig,
    GrpcTargetConfig,
    TargetConfig,
)
from inferseal.domain.policy import Policy
from inferseal.domain.test_cases import TestCase
from inferseal.evidence.canonical_json import canonical_sha256


def redacted_target_document(target: TargetConfig) -> dict[str, object]:
    """Return the relevant target config without paths or auth-variable names."""
    document: dict[str, object] = {
        "protocol": target.protocol,
        "base_url": target.base_url,
        "model_name": target.model_name,
        "model_version": target.model_version,
        "connect_timeout_seconds": target.connect_timeout_seconds,
        "read_timeout_seconds": target.read_timeout_seconds,
        "max_request_bytes": target.max_request_bytes,
        "max_response_bytes": target.max_response_bytes,
        "authentication_configured": target.auth_env is not None,
        "authentication_env_name_sha256": (
            None
            if target.auth_env is None
            else hashlib.sha256(target.auth_env.encode("utf-8")).hexdigest()
        ),
        "custom_ca_bundle_configured": target.ca_bundle is not None,
        "custom_ca_bundle_path_sha256": (
            None
            if target.ca_bundle is None
            else hashlib.sha256(str(target.ca_bundle).encode("utf-8")).hexdigest()
        ),
    }
    if isinstance(target, GrpcTargetConfig):
        document["schema_version"] = "inferseal.target-fingerprint.v3"
        document["client_certificate_configured"] = (
            target.client_certificate is not None
        )
        document["client_certificate_path_sha256"] = (
            None
            if target.client_certificate is None
            else hashlib.sha256(target.client_certificate.encode("utf-8")).hexdigest()
        )
        document["client_key_configured"] = target.client_key is not None
        document["client_key_path_sha256"] = (
            None
            if target.client_key is None
            else hashlib.sha256(target.client_key.encode("utf-8")).hexdigest()
        )
    elif isinstance(target, BinaryTargetConfig):
        document["schema_version"] = "inferseal.target-fingerprint.v2"
        document["tensor_data_format"] = target.tensor_data_format
    else:
        document["schema_version"] = "inferseal.target-fingerprint.v1"
    return document


def policy_document(policy: Policy) -> dict[str, object]:
    """Return a fully materialized policy, including effective defaults."""
    return {
        "schema_version": "inferseal.policy.v1",
        "policy_id": policy.policy_id,
        "required_checks": list(policy.required_checks),
        "atol": policy.atol,
        "rtol": policy.rtol,
        "minimum_benchmark_samples": policy.minimum_benchmark_samples,
        "unsupported_check_behavior": policy.unsupported_check_behavior,
        "skipped_check_behavior": policy.skipped_check_behavior,
    }


def _json_data(value: object) -> object:
    if isinstance(value, tuple):
        return [_json_data(item) for item in value]
    if isinstance(value, bytes):
        return {"base64": base64.b64encode(value).decode("ascii")}
    return value


def _contains_bytes(value: object) -> bool:
    if isinstance(value, tuple):
        return any(_contains_bytes(item) for item in value)
    return isinstance(value, bytes)


def suite_schema_version(suite: tuple[TestCase, ...]) -> str:
    """Use suite v2 only when a value cannot be represented by suite v1 JSON."""
    for case in suite:
        for tensor in (*case.inputs, *(case.expected_outputs or ())):
            if tensor.datatype in {"FP16", "BF16"} or _contains_bytes(tensor.data):
                return "inferseal.suite.v2"
    return "inferseal.suite.v1"


def suite_document(suite: tuple[TestCase, ...]) -> dict[str, object]:
    """Return semantic JSONL content as one canonical document (values stay local)."""
    cases: list[dict[str, object]] = []
    for case in suite:
        item: dict[str, object] = {
            "case_id": case.case_id,
            "inputs": [
                {
                    "name": tensor.name,
                    "datatype": tensor.datatype,
                    "shape": list(tensor.shape),
                    "data": _json_data(tensor.data),
                }
                for tensor in case.inputs
            ],
            "labels": list(case.labels),
        }
        if case.expected_outputs is not None:
            item["expected_outputs"] = [
                {
                    "name": tensor.name,
                    "datatype": tensor.datatype,
                    "shape": list(tensor.shape),
                    "data": _json_data(tensor.data),
                }
                for tensor in case.expected_outputs
            ]
        if case.atol is not None:
            item["atol"] = case.atol
        if case.rtol is not None:
            item["rtol"] = case.rtol
        cases.append(item)
    return {"schema_version": suite_schema_version(suite), "cases": cases}


def input_fingerprints(
    *,
    policy: Policy,
    target: TargetConfig,
    suite: tuple[TestCase, ...] | None,
    contract_lock_document: dict[str, Any] | None,
    baseline_target: TargetConfig | None,
) -> dict[str, str | None]:
    """Hash the normalized policy, redacted configs and explicit data artifacts."""
    return {
        "policy_sha256": canonical_sha256(policy_document(policy)),
        "target_config_sha256": canonical_sha256(redacted_target_document(target)),
        "suite_sha256": (
            None if suite is None else canonical_sha256(suite_document(suite))
        ),
        "contract_lock_sha256": (
            None
            if contract_lock_document is None
            else canonical_sha256(contract_lock_document)
        ),
        "baseline_target_config_sha256": (
            None
            if baseline_target is None
            else canonical_sha256(redacted_target_document(baseline_target))
        ),
    }
