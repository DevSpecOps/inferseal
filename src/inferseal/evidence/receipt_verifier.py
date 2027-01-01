"""Offline structural and cryptographic-integrity verification for gate receipts."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, NoReturn

from inferseal.application.contract_lock import load_contract_lock
from inferseal.configuration.policy_loader import load_policy
from inferseal.configuration.suite_loader import load_test_suite
from inferseal.configuration.target import load_transport_target_config
from inferseal.domain.errors import IntegrityError
from inferseal.evidence.canonical_json import CANONICALIZATION_ID, canonical_sha256
from inferseal.evidence.input_fingerprints import (
    policy_document,
    redacted_target_document,
    suite_document,
)

MAX_RECEIPT_BYTES = 33_554_432
_REQUIRED_ROOT_KEYS = {
    "schema_version",
    "outcome",
    "statement",
    "inferseal",
    "target",
    "policy",
    "run_parameters",
    "checks",
    "coverage",
    "details",
    "summary",
    "input_fingerprints",
    "semantics",
    "integrity",
}
_HEX_DIGEST_LENGTH = 64
_EXPECTED_FINGERPRINT_KEYS = {
    "policy_sha256",
    "target_config_sha256",
    "suite_sha256",
    "contract_lock_sha256",
    "baseline_target_config_sha256",
}


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _reject_non_finite(value: str) -> None:
    raise ValueError("non-finite number")


def _validate_finite_tree(value: object) -> None:
    if type(value) is float and not math.isfinite(value):
        _fail("Receipt contains a non-finite number")
    if isinstance(value, dict):
        for item in value.values():
            _validate_finite_tree(item)
    elif isinstance(value, list):
        for item in value:
            _validate_finite_tree(item)


def _fail(message: str) -> NoReturn:
    raise IntegrityError(message)


def _exact_keys(value: object, expected: set[str], context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"Receipt {context} must be an object")
    missing = expected - value.keys()
    extra = value.keys() - expected
    if missing or extra:
        _fail(
            f"Receipt {context} fields are invalid "
            f"(missing={sorted(missing)}, unexpected={sorted(extra)})"
        )
    return value


def _is_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == _HEX_DIGEST_LENGTH
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_receipt_target(
    value: object,
    *,
    receipt_schema: str,
) -> dict[str, Any]:
    common = {
        "schema_version",
        "protocol",
        "base_url",
        "model_name",
        "model_version",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
        "authentication_configured",
        "authentication_env_name_sha256",
        "custom_ca_bundle_configured",
        "custom_ca_bundle_path_sha256",
        "server_metadata",
    }
    version = value.get("schema_version") if isinstance(value, dict) else None
    extras: dict[str, set[str]] = {
        "inferseal.target-fingerprint.v1": set(),
        "inferseal.target-fingerprint.v2": {"tensor_data_format"},
        "inferseal.target-fingerprint.v3": {
            "client_certificate_configured",
            "client_certificate_path_sha256",
            "client_key_configured",
            "client_key_path_sha256",
        },
    }
    if version not in extras:
        _fail("Receipt target fingerprint version is unsupported")
    if (
        receipt_schema == "inferseal.gate-receipt.v1"
        and version != "inferseal.target-fingerprint.v1"
    ):
        _fail("Legacy receipt v1 must contain only target-fingerprint.v1")
    target = _exact_keys(value, common | extras[version], "target")
    expected_protocol = (
        "kserve-v2-rest"
        if version
        in {"inferseal.target-fingerprint.v1", "inferseal.target-fingerprint.v2"}
        else "kserve-v2-grpc"
    )
    if (
        target["protocol"] != expected_protocol
        or not isinstance(target["base_url"], str)
        or not isinstance(target["model_name"], str)
        or not target["model_name"]
        or type(target["authentication_configured"]) is not bool
        or type(target["custom_ca_bundle_configured"]) is not bool
        or (
            target["authentication_env_name_sha256"] is not None
            and not _is_digest(target["authentication_env_name_sha256"])
        )
        or (
            target["custom_ca_bundle_path_sha256"] is not None
            and not _is_digest(target["custom_ca_bundle_path_sha256"])
        )
        or target["authentication_configured"]
        != (target["authentication_env_name_sha256"] is not None)
        or target["custom_ca_bundle_configured"]
        != (target["custom_ca_bundle_path_sha256"] is not None)
    ):
        _fail("Receipt target identity is invalid")
    if target["model_version"] is not None and not isinstance(
        target["model_version"], str
    ):
        _fail("Receipt target model_version is invalid")
    if target["server_metadata"] is not None and not isinstance(
        target["server_metadata"], dict
    ):
        _fail("Receipt server_metadata is invalid")
    if (
        version == "inferseal.target-fingerprint.v2"
        and target["tensor_data_format"] != "binary"
    ):
        _fail("Receipt target-v2 tensor_data_format is invalid")
    if version == "inferseal.target-fingerprint.v3":
        for configured_key, digest_key in (
            ("client_certificate_configured", "client_certificate_path_sha256"),
            ("client_key_configured", "client_key_path_sha256"),
        ):
            if (
                type(target[configured_key]) is not bool
                or (
                    target[digest_key] is not None
                    and not _is_digest(target[digest_key])
                )
                or target[configured_key] != (target[digest_key] is not None)
            ):
                _fail(f"Receipt target-v3 {configured_key} is invalid")
        if target["client_certificate_configured"] != target["client_key_configured"]:
            _fail("Receipt target-v3 mutual TLS certificate and key must be paired")
    for key in ("connect_timeout_seconds", "read_timeout_seconds"):
        if type(target[key]) not in (int, float) or target[key] <= 0:
            _fail(f"Receipt target {key} is invalid")
    for key in ("max_request_bytes", "max_response_bytes"):
        if type(target[key]) is not int or target[key] < 1:
            _fail(f"Receipt target {key} is invalid")
    return target


def _validate_receipt_document(value: object) -> dict[str, Any]:
    receipt = _exact_keys(value, _REQUIRED_ROOT_KEYS, "root")
    receipt_schema = receipt["schema_version"]
    if receipt_schema not in {
        "inferseal.gate-receipt.v1",
        "inferseal.gate-receipt.v2",
    }:
        _fail("Receipt schema_version is not supported")
    if receipt["outcome"] not in {"PASS", "FAIL", "ERROR"}:
        _fail("Receipt outcome is invalid")
    expected_statement = (
        "This receipt attests only to the recorded checks, coverage and integrity "
        "of these inputs. It is not a guarantee of universal model correctness, "
        "accuracy, safety or fitness for purpose."
    )
    if receipt["statement"] != expected_statement:
        _fail("Receipt statement is invalid")

    inferseal = _exact_keys(
        receipt["inferseal"],
        {"version", "started_at", "completed_at", "elapsed_seconds"},
        "inferseal",
    )
    if not all(
        isinstance(inferseal[key], str) and inferseal[key]
        for key in ("version", "started_at", "completed_at")
    ):
        _fail("Receipt runtime metadata is invalid")
    try:
        for key in ("started_at", "completed_at"):
            datetime.fromisoformat(inferseal[key].replace("Z", "+00:00"))
    except ValueError:
        _fail("Receipt timestamps must be valid ISO-8601 values")
    if (
        type(inferseal["elapsed_seconds"]) not in (int, float)
        or inferseal["elapsed_seconds"] < 0
    ):
        _fail("Receipt elapsed_seconds is invalid")

    _validate_receipt_target(receipt["target"], receipt_schema=receipt_schema)

    policy = _exact_keys(
        receipt["policy"],
        {
            "schema_version",
            "policy_id",
            "required_checks",
            "atol",
            "rtol",
            "minimum_benchmark_samples",
            "unsupported_check_behavior",
            "skipped_check_behavior",
        },
        "policy",
    )
    required_checks = policy["required_checks"]
    if (
        policy["schema_version"] != "inferseal.policy.v1"
        or not isinstance(policy["policy_id"], str)
        or not isinstance(required_checks, list)
        or not required_checks
        or any(not isinstance(item, str) or not item for item in required_checks)
        or len(required_checks) != len(set(required_checks))
        or policy["unsupported_check_behavior"] not in {"ERROR", "FAIL"}
        or policy["skipped_check_behavior"] not in {"ERROR", "FAIL"}
        or type(policy["minimum_benchmark_samples"]) is not int
        or policy["minimum_benchmark_samples"] < 1
    ):
        _fail("Receipt policy is invalid")
    for tolerance_key in ("atol", "rtol"):
        tolerance = policy[tolerance_key]
        if type(tolerance) not in (int, float) or tolerance < 0:
            _fail(f"Receipt policy {tolerance_key} is invalid")

    run_parameters = receipt["run_parameters"]
    if not isinstance(run_parameters, dict):
        _fail("Receipt run_parameters must be an object")
    checks = receipt["checks"]
    if not isinstance(checks, list):
        _fail("Receipt checks must be an array")
    checks_by_id: dict[str, dict[str, Any]] = {}
    for index, raw_check in enumerate(checks):
        check_keys = {"check_id", "category", "state", "required", "summary"}
        if isinstance(raw_check, dict) and "diagnostic_code" in raw_check:
            check_keys.add("diagnostic_code")
        check = _exact_keys(raw_check, check_keys, f"checks[{index}]")
        if (
            not isinstance(check["check_id"], str)
            or check["check_id"] in checks_by_id
            or check["state"] not in {"PASS", "FAIL", "ERROR", "SKIPPED", "NOT_RUN"}
            or type(check["required"]) is not bool
            or not isinstance(check["category"], str)
            or not isinstance(check["summary"], str)
        ):
            _fail(f"Receipt checks[{index}] is invalid")
        if "diagnostic_code" in check and not isinstance(check["diagnostic_code"], str):
            _fail(f"Receipt checks[{index}] diagnostic_code is invalid")
        if (
            check["check_id"] not in policy["required_checks"]
            or check["required"] is not True
        ):
            _fail(
                f"Receipt check {check['check_id']} is not declared required by policy"
            )
        checks_by_id[check["check_id"]] = check

    coverage = _exact_keys(
        receipt["coverage"],
        {
            "required_total",
            "passed",
            "failed",
            "errored",
            "skipped",
            "not_run",
            "ledger",
        },
        "coverage",
    )
    ledger = coverage["ledger"]
    if not isinstance(ledger, list) or len(ledger) != len(required_checks):
        _fail("Receipt coverage ledger must have one row per required check")
    if type(coverage["required_total"]) is not int or coverage["required_total"] != len(
        required_checks
    ):
        _fail("Receipt coverage required_total does not match policy")
    counter_keys = ("passed", "failed", "errored", "skipped", "not_run")
    if any(type(coverage[key]) is not int or coverage[key] < 0 for key in counter_keys):
        _fail("Receipt coverage counters are invalid")
    if coverage["required_total"] != sum(coverage[key] for key in counter_keys):
        _fail("Receipt coverage counters do not partition required_total")
    seen_ledger: set[str] = set()
    ledger_counts = {key: 0 for key in counter_keys}
    for index, raw_row in enumerate(ledger):
        row_keys = {
            "check_id",
            "category",
            "state",
            "required",
            "summary",
        }
        row = _exact_keys(
            raw_row,
            row_keys
            | (
                (
                    {"reason"}
                    if isinstance(raw_row, dict) and "reason" in raw_row
                    else set()
                )
                | (
                    {"diagnostic_code"}
                    if isinstance(raw_row, dict) and "diagnostic_code" in raw_row
                    else set()
                )
            ),
            f"coverage.ledger[{index}]",
        )
        check_id = row["check_id"]
        state = row["state"]
        if (
            check_id != required_checks[index]
            or check_id in seen_ledger
            or state not in {"PASS", "FAIL", "ERROR", "SKIPPED", "NOT_RUN"}
            or row["required"] is not True
            or not isinstance(row["summary"], str)
            or not isinstance(row["category"], str)
        ):
            _fail(f"Receipt coverage ledger row {index} is invalid")
        seen_ledger.add(check_id)
        matching = checks_by_id.get(check_id)
        if state != "NOT_RUN" and matching is None:
            _fail(f"Receipt ledger row {check_id} has no corresponding check result")
        if matching is not None and matching["state"] != state:
            _fail(f"Receipt ledger state disagrees with check result for {check_id}")
        if state in {"SKIPPED", "NOT_RUN"} and (
            not isinstance(row.get("reason"), str) or not row["reason"]
        ):
            _fail(f"Receipt ledger row {check_id} requires a skip/not-run reason")
        if "diagnostic_code" in row and not isinstance(row["diagnostic_code"], str):
            _fail(f"Receipt ledger row {check_id} diagnostic_code is invalid")
        if state in {"PASS", "FAIL", "ERROR", "SKIPPED", "NOT_RUN"}:
            if state == "PASS":
                ledger_counts["passed"] += 1
            elif state == "FAIL":
                ledger_counts["failed"] += 1
            elif state == "ERROR":
                ledger_counts["errored"] += 1
            elif state == "SKIPPED":
                ledger_counts["skipped"] += 1
            else:
                ledger_counts["not_run"] += 1
    if any(coverage[key] != ledger_counts[key] for key in counter_keys):
        _fail("Receipt coverage counters do not match the ledger")
    if set(checks_by_id) != {
        row["check_id"] for row in ledger if row["state"] != "NOT_RUN"
    }:
        _fail("Receipt check results do not exactly match the executed coverage rows")

    summary = _exact_keys(
        receipt["summary"],
        {
            "outcome",
            "required_total",
            "passed",
            "failed",
            "errored",
            "skipped",
            "not_run",
            "check_result_count",
        },
        "summary",
    )
    if summary["outcome"] != receipt["outcome"]:
        _fail("Receipt summary outcome does not match root outcome")
    for key in ("required_total", *counter_keys):
        if summary[key] != coverage[key]:
            _fail(f"Receipt summary {key} does not match coverage")
    if summary["check_result_count"] != len(checks):
        _fail("Receipt summary check_result_count is invalid")

    ledger_states = {row["state"] for row in ledger}
    if "ERROR" in ledger_states or "NOT_RUN" in ledger_states:
        calculated_outcome = "ERROR"
    elif "SKIPPED" in ledger_states:
        calculated_outcome = policy["skipped_check_behavior"]
    elif "FAIL" in ledger_states:
        calculated_outcome = "FAIL"
    elif coverage["passed"] == coverage["required_total"]:
        calculated_outcome = "PASS"
    else:
        calculated_outcome = "ERROR"
    if receipt["outcome"] != calculated_outcome:
        _fail("Receipt outcome is inconsistent with policy and coverage")

    fingerprints = _exact_keys(
        receipt["input_fingerprints"], _EXPECTED_FINGERPRINT_KEYS, "input_fingerprints"
    )
    for key, digest in fingerprints.items():
        if digest is not None and not _is_digest(digest):
            _fail(f"Receipt input fingerprint {key} is invalid")
    if not _is_digest(fingerprints["policy_sha256"]) or not _is_digest(
        fingerprints["target_config_sha256"]
    ):
        _fail("Receipt must include policy and target configuration fingerprints")
    if not isinstance(receipt["details"], dict):
        _fail("Receipt details must be an object")
    if not isinstance(receipt["run_parameters"], dict):
        _fail("Receipt run_parameters must be an object")

    semantics = _exact_keys(
        receipt["semantics"],
        {
            "receipt_claim",
            "universal_model_correctness_claimed",
            "accuracy_claimed",
            "endpoint_rechecked_during_verify",
        },
        "semantics",
    )
    if (
        semantics["receipt_claim"] != "recorded-execution-coverage-and-integrity-only"
        or semantics["universal_model_correctness_claimed"] is not False
        or semantics["accuracy_claimed"] is not False
        or semantics["endpoint_rechecked_during_verify"] is not False
    ):
        _fail("Receipt semantics statement is invalid")

    integrity = _exact_keys(
        receipt["integrity"],
        {"algorithm", "canonicalization", "receipt_sha256"},
        "integrity",
    )
    if (
        integrity["algorithm"] != "sha256"
        or integrity["canonicalization"] != CANONICALIZATION_ID
        or not _is_digest(integrity["receipt_sha256"])
    ):
        _fail("Receipt integrity metadata is invalid")
    return receipt


def _recompute_external_fingerprints(
    receipt: dict[str, Any],
    *,
    policy_path: Path | None,
    target_path: Path | None,
    suite_path: Path | None,
    contract_lock_path: Path | None,
    baseline_target_path: Path | None,
) -> list[str]:
    supplied: list[str] = []
    fingerprints = receipt["input_fingerprints"]

    checks: tuple[tuple[str, Path | None, Callable[[Path], str]], ...] = (
        (
            "policy_sha256",
            policy_path,
            lambda path: canonical_sha256(policy_document(load_policy(path))),
        ),
        (
            "target_config_sha256",
            target_path,
            lambda path: canonical_sha256(
                redacted_target_document(load_transport_target_config(path))
            ),
        ),
        (
            "suite_sha256",
            suite_path,
            lambda path: canonical_sha256(suite_document(load_test_suite(path))),
        ),
        (
            "contract_lock_sha256",
            contract_lock_path,
            lambda path: canonical_sha256(load_contract_lock(path).to_dict()),
        ),
        (
            "baseline_target_config_sha256",
            baseline_target_path,
            lambda path: canonical_sha256(
                redacted_target_document(load_transport_target_config(path))
            ),
        ),
    )
    for key, path, calculate in checks:
        if path is None:
            continue
        expected = fingerprints[key]
        if expected is None:
            _fail(f"Receipt does not contain a fingerprint for supplied {key}")
        try:
            actual = calculate(path)
        except IntegrityError:
            raise
        except Exception as exc:
            raise IntegrityError(f"Could not verify supplied artifact {key}") from exc
        if actual != expected:
            _fail(f"Supplied artifact does not match receipt fingerprint: {key}")
        supplied.append(key)
    return supplied


def _load_verified_gate_receipt_bytes(raw: bytes) -> dict[str, Any]:
    """Parse and verify the receipt's own structure/hash from one exact byte buffer."""
    if not isinstance(raw, bytes):
        raise IntegrityError("Gate receipt bytes must be an immutable byte string")
    if len(raw) > MAX_RECEIPT_BYTES:
        _fail(f"Gate receipt exceeds the {MAX_RECEIPT_BYTES}-byte limit")
    try:
        text = raw.decode("utf-8", errors="strict")
        if text.startswith("\ufeff"):
            raise ValueError("BOM is not permitted")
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
        raise IntegrityError("Gate receipt is not strict UTF-8 JSON") from exc

    try:
        _validate_finite_tree(parsed)
        receipt = _validate_receipt_document(parsed)
    except IntegrityError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise IntegrityError("Gate receipt structure is invalid") from exc
    expected_hash = receipt["integrity"]["receipt_sha256"]
    unsigned_receipt = json.loads(json.dumps(receipt))
    del unsigned_receipt["integrity"]["receipt_sha256"]
    actual_hash = canonical_sha256(unsigned_receipt)
    if actual_hash != expected_hash:
        _fail("Gate receipt SHA-256 integrity check failed")
    return receipt


def verify_gate_receipt_bytes(
    raw: bytes,
    *,
    policy_path: Path | None = None,
    target_path: Path | None = None,
    suite_path: Path | None = None,
    contract_lock_path: Path | None = None,
    baseline_target_path: Path | None = None,
) -> dict[str, object]:
    """Verify a receipt from an exact in-memory byte buffer without reopening it."""
    receipt = _load_verified_gate_receipt_bytes(raw)
    expected_hash = receipt["integrity"]["receipt_sha256"]
    verified_artifacts = _recompute_external_fingerprints(
        receipt,
        policy_path=policy_path,
        target_path=target_path,
        suite_path=suite_path,
        contract_lock_path=contract_lock_path,
        baseline_target_path=baseline_target_path,
    )
    return {
        "schema_version": "inferseal.receipt-verification.v1",
        "outcome": "PASS",
        "receipt_sha256": expected_hash,
        "receipt_outcome": receipt["outcome"],
        "verified_artifacts": verified_artifacts,
        "endpoint_contacted": False,
        "model_correctness_or_accuracy_attested": False,
    }


def verify_gate_receipt(
    receipt_path: Path,
    *,
    policy_path: Path | None = None,
    target_path: Path | None = None,
    suite_path: Path | None = None,
    contract_lock_path: Path | None = None,
    baseline_target_path: Path | None = None,
) -> dict[str, object]:
    """Verify a receipt and any supplied original artifacts; never opens a socket."""
    try:
        size = receipt_path.stat().st_size
        if size > MAX_RECEIPT_BYTES:
            _fail(f"Gate receipt exceeds the {MAX_RECEIPT_BYTES}-byte limit")
        raw = receipt_path.read_bytes()
    except IntegrityError:
        raise
    except OSError as exc:
        raise IntegrityError("Could not read gate receipt") from exc
    return verify_gate_receipt_bytes(
        raw,
        policy_path=policy_path,
        target_path=target_path,
        suite_path=suite_path,
        contract_lock_path=contract_lock_path,
        baseline_target_path=baseline_target_path,
    )
