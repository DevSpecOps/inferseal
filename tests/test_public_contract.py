"""Candidate 1.0 public API, CLI, runtime and schema compatibility snapshots.

These snapshots make intentional public contract changes reviewable. The exact
1.x compatibility promise is only final after the Phase 9 freeze is approved.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import inspect
import io
import tomllib
import unittest
from collections.abc import Mapping
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import MappingProxyType

import inferseal
import inferseal.public_api as public_api
from inferseal.cli import build_parser
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import InferSealError
from inferseal.domain.outcomes import CheckState, ExitCode, GateOutcome
from tests.test_schema_resources import EXPECTED_SCHEMAS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_ROOT_EXPORTS = (
    "CheckResult",
    "CheckState",
    "ExitCode",
    "GateCoverage",
    "GateOutcome",
    "HttpStatusError",
    "InferSealError",
    "ModelSignature",
    "Policy",
    "TargetConfig",
    "TensorMetadata",
    "TensorPayload",
    "TestCase",
    "UnsupportedCapabilityError",
    "__version__",
    "calculate_coverage",
)

EXPECTED_PUBLIC_API_EXPORTS = (
    "BenchmarkReport",
    "CapsuleVerification",
    "ReplayCapsule",
    "ReplayReport",
    "ParityCaseComparison",
    "ParityMatrixReport",
    "ParityPairReport",
    "ParityTargetReport",
    "OmittedProfileCase",
    "ProfileCaseSelection",
    "ProfileOperationProgress",
    "ProfiledExecutionReport",
    "VerificationProfile",
    "CaseComparison",
    "ComparisonReport",
    "DifferenceClass",
    "TensorDifference",
    "ChangeClass",
    "ContractDiff",
    "ContractDifference",
    "ContractLock",
    "GateReport",
    "GoldenCaseResult",
    "GoldenSuiteReport",
    "CheckResult",
    "CheckState",
    "DiscoveryCheck",
    "GrpcDiscoveryCheck",
    "DiscoveryReport",
    "ExitCode",
    "GateCoverage",
    "GateOutcome",
    "HttpStatusError",
    "InferSealError",
    "ModelSignature",
    "Policy",
    "TargetConfig",
    "BinaryTargetConfig",
    "GrpcTargetConfig",
    "load_transport_target_config",
    "transport_target_config_from_mapping",
    "TensorMetadata",
    "TensorPayload",
    "BinaryTensorPayload",
    "TestCase",
    "UnsupportedCapabilityError",
    "calculate_coverage",
    "build_contract_lock",
    "compare_suite",
    "compare_capsule_matrix",
    "compare_profiled_capsule_matrix",
    "compare_profiled_suite",
    "export_capsule",
    "load_capsule",
    "replay_capsule",
    "nearest_rank_percentile",
    "run_benchmark",
    "contract_fingerprint",
    "diff_contract",
    "load_contract_lock",
    "run_gate",
    "run_golden_suite",
    "run_profiled_gate",
    "run_profiled_golden_suite",
    "select_profile_cases",
    "load_verification_profile",
    "verify_capsule",
    "verify_gate_receipt",
    "SignatureOperationReport",
    "sign_evidence_artifact",
    "verify_evidence_signature",
    "write_contract_lock",
    "load_policy",
    "load_target_config",
    "load_test_suite",
    "build_contract_draft",
    "discover_target",
    "write_contract_draft",
)

# (parameter name, inspect.Parameter kind, stable default representation).
_REQUIRED = "<required>"
EXPECTED_FUNCTION_PARAMETERS = {
    "calculate_coverage": (
        ("expected_required_check_ids", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("results", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "build_contract_lock": (("signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "compare_suite": (
        ("baseline_target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("candidate_target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("atol", "KEYWORD_ONLY", "0.0"),
        ("rtol", "KEYWORD_ONLY", "0.0"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "compare_capsule_matrix": (
        ("capsule_path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("targets", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "export_capsule": (
        ("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "KEYWORD_ONLY", _REQUIRED),
        ("case_ids", "KEYWORD_ONLY", _REQUIRED),
        ("policy", "KEYWORD_ONLY", _REQUIRED),
        ("contract_lock", "KEYWORD_ONLY", _REQUIRED),
    ),
    "load_capsule": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "replay_capsule": (
        ("capsule", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "nearest_rank_percentile": (
        ("samples", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("percentile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "run_benchmark": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("case", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("request_count", "KEYWORD_ONLY", "100"),
        ("warmup_count", "KEYWORD_ONLY", "10"),
        ("max_duration_seconds", "KEYWORD_ONLY", "300.0"),
        ("environ", "KEYWORD_ONLY", "None"),
        ("clock_ns", "KEYWORD_ONLY", "None"),
    ),
    "contract_fingerprint": (("signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "diff_contract": (
        ("lock", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("live_signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "load_contract_lock": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "run_gate": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("policy", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "KEYWORD_ONLY", "None"),
        ("contract_lock_path", "KEYWORD_ONLY", "None"),
        ("baseline_target", "KEYWORD_ONLY", "None"),
        ("skip_checks", "KEYWORD_ONLY", "()"),
        ("benchmark_requests", "KEYWORD_ONLY", "100"),
        ("benchmark_warmups", "KEYWORD_ONLY", "10"),
        ("benchmark_max_duration_seconds", "KEYWORD_ONLY", "300.0"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "run_golden_suite": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("policy", "KEYWORD_ONLY", "None"),
        ("expected_signature", "KEYWORD_ONLY", "None"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "verify_capsule": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "verify_gate_receipt": (
        ("receipt_path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("policy_path", "KEYWORD_ONLY", "None"),
        ("target_path", "KEYWORD_ONLY", "None"),
        ("suite_path", "KEYWORD_ONLY", "None"),
        ("contract_lock_path", "KEYWORD_ONLY", "None"),
        ("baseline_target_path", "KEYWORD_ONLY", "None"),
    ),
    "write_contract_lock": (
        ("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "load_policy": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "load_target_config": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "load_transport_target_config": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "transport_target_config_from_mapping": (
        ("value", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "load_test_suite": (("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "build_contract_draft": (("signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "discover_target": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "write_contract_draft": (
        ("path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("signature", "POSITIONAL_OR_KEYWORD", _REQUIRED),
    ),
    "load_verification_profile": (("source", "POSITIONAL_OR_KEYWORD", _REQUIRED),),
    "select_profile_cases": (
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("profile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("request_multiplier", "KEYWORD_ONLY", "1"),
        ("minimum_coverage_floor", "KEYWORD_ONLY", "None"),
    ),
    "run_profiled_golden_suite": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("profile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("policy", "KEYWORD_ONLY", "None"),
        ("expected_signature", "KEYWORD_ONLY", "None"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "compare_profiled_suite": (
        ("baseline_target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("candidate_target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("profile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("atol", "KEYWORD_ONLY", "0.0"),
        ("rtol", "KEYWORD_ONLY", "0.0"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "compare_profiled_capsule_matrix": (
        ("capsule_path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("targets", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("profile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "run_profiled_gate": (
        ("target", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("policy", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("suite", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("profile", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("contract_lock_path", "KEYWORD_ONLY", "None"),
        ("baseline_target", "KEYWORD_ONLY", "None"),
        ("skip_checks", "KEYWORD_ONLY", "()"),
        ("benchmark_requests", "KEYWORD_ONLY", "100"),
        ("benchmark_warmups", "KEYWORD_ONLY", "10"),
        ("benchmark_max_duration_seconds", "KEYWORD_ONLY", "300.0"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "sign_evidence_artifact": (
        ("artifact_path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("artifact_kind", "KEYWORD_ONLY", _REQUIRED),
        ("private_key_paths", "KEYWORD_ONLY", _REQUIRED),
        ("output_path", "KEYWORD_ONLY", _REQUIRED),
        ("password_env", "KEYWORD_ONLY", "None"),
        ("environ", "KEYWORD_ONLY", "None"),
    ),
    "verify_evidence_signature": (
        ("artifact_path", "POSITIONAL_OR_KEYWORD", _REQUIRED),
        ("artifact_kind", "KEYWORD_ONLY", _REQUIRED),
        ("signature_path", "KEYWORD_ONLY", _REQUIRED),
        ("trust_policy_path", "KEYWORD_ONLY", _REQUIRED),
    ),
}

EXPECTED_FUNCTION_SIGNATURES = {
    "calculate_coverage": "(expected_required_check_ids: 'Sequence[str]', results: 'Iterable[CheckResult]') -> 'GateCoverage'",
    "build_contract_lock": "(signature: 'ModelSignature') -> 'ContractLock'",
    "compare_suite": "(baseline_target: 'TargetConfig', candidate_target: 'TargetConfig', suite: 'tuple[TestCase, ...]', *, atol: 'float' = 0.0, rtol: 'float' = 0.0, environ: 'Mapping[str, str] | None' = None) -> 'ComparisonReport'",
    "compare_capsule_matrix": "(capsule_path: 'Path', targets: 'Mapping[str, TargetConfig]', *, environ: 'Mapping[str, str] | None' = None) -> 'ParityMatrixReport'",
    "export_capsule": "(path: 'Path', *, suite: 'tuple[TestCase, ...]', case_ids: 'tuple[str, ...]', policy: 'Policy', contract_lock: 'ContractLock') -> 'dict[str, object]'",
    "load_capsule": "(path: 'Path') -> 'ReplayCapsule'",
    "replay_capsule": "(capsule: 'ReplayCapsule', target: 'TargetConfig', *, environ: 'Mapping[str, str] | None' = None) -> 'ReplayReport'",
    "nearest_rank_percentile": "(samples: 'tuple[int, ...]', percentile: 'float') -> 'int'",
    "run_benchmark": "(target: 'TargetConfig', case: 'TestCase', *, request_count: 'int' = 100, warmup_count: 'int' = 10, max_duration_seconds: 'float' = 300.0, environ: 'Mapping[str, str] | None' = None, clock_ns: 'Callable[[], int] | None' = None) -> 'BenchmarkReport'",
    "contract_fingerprint": "(signature: 'ModelSignature') -> 'str'",
    "diff_contract": "(lock: 'ContractLock', live_signature: 'ModelSignature') -> 'ContractDiff'",
    "load_contract_lock": "(path: 'Path') -> 'ContractLock'",
    "run_gate": "(target: 'TargetConfig', policy: 'Policy', *, suite: 'tuple[TestCase, ...] | None' = None, contract_lock_path: 'Path | None' = None, baseline_target: 'TargetConfig | None' = None, skip_checks: 'Sequence[str]' = (), benchmark_requests: 'int' = 100, benchmark_warmups: 'int' = 10, benchmark_max_duration_seconds: 'float' = 300.0, environ: 'Mapping[str, str] | None' = None) -> 'GateReport'",
    "run_golden_suite": "(target: 'TargetConfig', suite: 'tuple[TestCase, ...]', *, policy: 'Policy | None' = None, expected_signature: 'ModelSignature | None' = None, environ: 'Mapping[str, str] | None' = None) -> 'GoldenSuiteReport'",
    "verify_capsule": "(path: 'Path') -> 'CapsuleVerification'",
    "verify_gate_receipt": "(receipt_path: 'Path', *, policy_path: 'Path | None' = None, target_path: 'Path | None' = None, suite_path: 'Path | None' = None, contract_lock_path: 'Path | None' = None, baseline_target_path: 'Path | None' = None) -> 'dict[str, object]'",
    "write_contract_lock": "(path: 'Path', signature: 'ModelSignature') -> 'Path'",
    "load_policy": "(path: 'Path') -> 'Policy'",
    "load_target_config": "(path: 'Path') -> 'TargetConfig'",
    "load_transport_target_config": "(path: 'Path') -> 'TargetConfig'",
    "transport_target_config_from_mapping": "(value: 'dict[str, object]') -> 'TargetConfig'",
    "load_test_suite": "(path: 'Path') -> 'tuple[TestCase, ...]'",
    "build_contract_draft": "(signature: 'ModelSignature') -> 'dict[str, object]'",
    "discover_target": "(target: 'TargetConfig', *, environ: 'Mapping[str, str] | None' = None) -> 'DiscoveryReport'",
    "write_contract_draft": "(path: 'Path', signature: 'ModelSignature') -> 'Path'",
    "load_verification_profile": "(source: 'str | Path') -> 'VerificationProfile'",
    "select_profile_cases": "(suite: 'tuple[TestCase, ...]', profile: 'VerificationProfile', *, request_multiplier: 'int' = 1, minimum_coverage_floor: 'float | None' = None) -> 'ProfileCaseSelection'",
    "run_profiled_golden_suite": "(target: 'TargetConfig', suite: 'tuple[TestCase, ...]', profile: 'VerificationProfile', *, policy: 'Policy | None' = None, expected_signature: 'ModelSignature | None' = None, environ: 'Mapping[str, str] | None' = None) -> 'ProfiledExecutionReport'",
    "compare_profiled_suite": "(baseline_target: 'TargetConfig', candidate_target: 'TargetConfig', suite: 'tuple[TestCase, ...]', profile: 'VerificationProfile', *, atol: 'float' = 0.0, rtol: 'float' = 0.0, environ: 'Mapping[str, str] | None' = None) -> 'ProfiledExecutionReport'",
    "compare_profiled_capsule_matrix": "(capsule_path: 'Path', targets: 'Mapping[str, TargetConfig]', profile: 'VerificationProfile', *, environ: 'Mapping[str, str] | None' = None) -> 'ProfiledExecutionReport'",
    "run_profiled_gate": "(target: 'TargetConfig', policy: 'Policy', suite: 'tuple[TestCase, ...]', profile: 'VerificationProfile', *, contract_lock_path: 'Path | None' = None, baseline_target: 'TargetConfig | None' = None, skip_checks: 'tuple[str, ...]' = (), benchmark_requests: 'int' = 100, benchmark_warmups: 'int' = 10, benchmark_max_duration_seconds: 'float' = 300.0, environ: 'Mapping[str, str] | None' = None) -> 'ProfiledExecutionReport'",
    "sign_evidence_artifact": "(artifact_path: 'Path', *, artifact_kind: 'str', private_key_paths: 'Sequence[Path]', output_path: 'Path', password_env: 'str | None' = None, environ: 'Mapping[str, str] | None' = None) -> 'SignatureOperationReport'",
    "verify_evidence_signature": "(artifact_path: 'Path', *, artifact_kind: 'str', signature_path: 'Path', trust_policy_path: 'Path') -> 'SignatureOperationReport'",
}

EXPECTED_FUNCTION_RETURN_ANNOTATIONS = {
    "calculate_coverage": "GateCoverage",
    "build_contract_lock": "ContractLock",
    "compare_suite": "ComparisonReport",
    "compare_capsule_matrix": "ParityMatrixReport",
    "export_capsule": "dict[str, object]",
    "load_capsule": "ReplayCapsule",
    "replay_capsule": "ReplayReport",
    "nearest_rank_percentile": "int",
    "run_benchmark": "BenchmarkReport",
    "contract_fingerprint": "str",
    "diff_contract": "ContractDiff",
    "load_contract_lock": "ContractLock",
    "run_gate": "GateReport",
    "run_golden_suite": "GoldenSuiteReport",
    "verify_capsule": "CapsuleVerification",
    "verify_gate_receipt": "dict[str, object]",
    "write_contract_lock": "Path",
    "load_policy": "Policy",
    "load_target_config": "TargetConfig",
    "load_transport_target_config": "TargetConfig",
    "transport_target_config_from_mapping": "TargetConfig",
    "load_test_suite": "tuple[TestCase, ...]",
    "build_contract_draft": "dict[str, object]",
    "discover_target": "DiscoveryReport",
    "write_contract_draft": "Path",
    "load_verification_profile": "VerificationProfile",
    "select_profile_cases": "ProfileCaseSelection",
    "run_profiled_golden_suite": "ProfiledExecutionReport",
    "compare_profiled_suite": "ProfiledExecutionReport",
    "compare_profiled_capsule_matrix": "ProfiledExecutionReport",
    "run_profiled_gate": "ProfiledExecutionReport",
    "sign_evidence_artifact": "SignatureOperationReport",
    "verify_evidence_signature": "SignatureOperationReport",
}

EXPECTED_DATACLASS_FIELDS = {
    "BinaryTargetConfig": (
        "base_url",
        "model_name",
        "model_version",
        "auth_env",
        "ca_bundle",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
        "protocol",
        "tensor_data_format",
    ),
    "GrpcTargetConfig": (
        "base_url",
        "model_name",
        "model_version",
        "auth_env",
        "ca_bundle",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
        "protocol",
        "client_certificate",
        "client_key",
    ),
    "BinaryTensorPayload": ("name", "datatype", "shape", "data"),
    "BenchmarkReport": (
        "target",
        "case_id",
        "requested_samples",
        "requested_warmups",
        "completed_samples_ns",
        "completed_warmups",
        "model_signature",
        "elapsed_seconds",
        "max_duration_seconds",
        "diagnostic_code",
        "error_summary",
        "budget_exceeded",
    ),
    "CapsuleVerification": (
        "capsule_sha256",
        "archive_bytes",
        "case_ids",
        "policy_id",
        "contract_fingerprint",
        "member_count",
    ),
    "ReplayCapsule": (
        "manifest",
        "suite",
        "policy",
        "contract_lock",
        "capsule_sha256",
        "archive_bytes",
    ),
    "ReplayReport": (
        "capsule",
        "target",
        "discovery",
        "contract_diff",
        "golden_report",
        "outcome",
        "started_at",
        "completed_at",
        "elapsed_seconds",
        "diagnostic_code",
        "summary",
    ),
    "ParityTargetReport": (
        "target_id",
        "discovery",
        "capsule_contract_diff",
        "contract_fingerprint",
        "invalid_case_ids",
        "metadata_freshness_outcome",
        "refreshed_contract_fingerprint",
        "freshness_diagnostic_code",
    ),
    "ParityCaseComparison": (
        "case_id",
        "state",
        "classification",
        "summary",
        "left_status_code",
        "right_status_code",
        "left_diagnostic_code",
        "right_diagnostic_code",
        "differences",
        "left_model_name",
        "right_model_name",
        "left_model_version",
        "right_model_version",
    ),
    "ParityPairReport": (
        "left_target_id",
        "right_target_id",
        "execution_status",
        "contract_diff",
        "cases",
    ),
    "ParityMatrixReport": (
        "capsule_sha256",
        "capsule_contract_fingerprint",
        "policy_id",
        "case_ids",
        "targets",
        "pairs",
        "requests_attempted",
        "elapsed_seconds",
        "diagnostic_code",
    ),
    "OmittedProfileCase": ("case_id", "reason"),
    "ProfileCaseSelection": (
        "profile",
        "profile_sha256",
        "total_case_count",
        "eligible_case_count",
        "selected_cases",
        "omitted_cases",
        "request_multiplier",
        "effective_max_requests",
        "planned_request_count",
        "coverage_ratio",
    ),
    "ProfileOperationProgress": (
        "operation",
        "started_case_ids",
        "not_run_case_ids",
        "inference_requests_attempted",
    ),
    "ProfiledExecutionReport": (
        "operation",
        "selection",
        "execution_report",
        "progress",
        "elapsed_seconds",
        "duration_budget_exceeded",
        "input_artifact_sha256",
    ),
    "VerificationProfile": (
        "profile_id",
        "include_labels",
        "include_case_ids",
        "exclude_labels",
        "exclude_case_ids",
        "max_cases",
        "max_requests",
        "max_duration_seconds",
        "minimum_coverage",
        "minimum_gate_coverage",
    ),
    "SignatureOperationReport": (
        "operation",
        "artifact_kind",
        "artifact_schema_version",
        "artifact_sha256",
        "artifact_size_bytes",
        "signature_count",
        "signature_key_ids",
        "verified_key_ids",
        "threshold",
        "distinct_trusted_key_count",
        "sidecar_written",
    ),
    "CaseComparison": (
        "case_id",
        "state",
        "classification",
        "summary",
        "baseline_status_code",
        "candidate_status_code",
        "baseline_diagnostic_code",
        "candidate_diagnostic_code",
        "differences",
        "baseline_model_name",
        "candidate_model_name",
        "baseline_model_version",
        "candidate_model_version",
    ),
    "ComparisonReport": (
        "baseline_discovery",
        "candidate_discovery",
        "contract_diff",
        "cases",
        "elapsed_seconds",
        "atol",
        "rtol",
        "diagnostic_code",
        "error_summary",
    ),
    "TensorDifference": (
        "tensor_name",
        "classification",
        "summary",
        "mismatch_count",
        "changed_count",
        "baseline_datatype",
        "candidate_datatype",
        "baseline_shape",
        "candidate_shape",
        "atol",
        "rtol",
        "max_absolute_difference",
        "max_relative_difference",
        "max_absolute_index",
    ),
    "ContractDiff": ("baseline_fingerprint", "candidate_fingerprint", "differences"),
    "ContractDifference": ("path", "change", "classification", "baseline", "candidate"),
    "ContractLock": ("signature", "fingerprint"),
    "GateReport": (
        "outcome",
        "policy",
        "target",
        "results",
        "details",
        "coverage",
        "fingerprints",
        "discovery",
        "started_at",
        "completed_at",
        "elapsed_seconds",
        "run_parameters",
    ),
    "GoldenCaseResult": (
        "case_id",
        "state",
        "summary",
        "diagnostic_code",
        "elapsed_seconds",
        "comparison_performed",
        "mismatch_count",
    ),
    "GoldenSuiteReport": ("target", "model_signature", "cases", "elapsed_seconds"),
    "CheckResult": (
        "check_id",
        "category",
        "state",
        "required",
        "summary",
        "diagnostic_code",
    ),
    "DiscoveryCheck": ("result", "http_status_code", "elapsed_seconds", "source"),
    "GrpcDiscoveryCheck": (
        "result",
        "http_status_code",
        "elapsed_seconds",
        "source",
        "grpc_status",
    ),
    "DiscoveryReport": (
        "target",
        "checks",
        "server_metadata",
        "model_signature",
        "elapsed_seconds",
    ),
    "GateCoverage": (
        "required_total",
        "passed",
        "failed",
        "errored",
        "skipped",
        "not_run",
    ),
    "ModelSignature": ("model_name", "inputs", "outputs", "model_version", "platform"),
    "Policy": (
        "policy_id",
        "required_checks",
        "atol",
        "rtol",
        "minimum_benchmark_samples",
        "unsupported_check_behavior",
        "skipped_check_behavior",
    ),
    "TargetConfig": (
        "base_url",
        "model_name",
        "model_version",
        "auth_env",
        "ca_bundle",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
        "protocol",
    ),
    "TensorMetadata": ("name", "datatype", "shape"),
    "TensorPayload": ("name", "datatype", "shape", "data"),
    "TestCase": ("case_id", "inputs", "expected_outputs", "atol", "rtol", "labels"),
}

EXPECTED_DATACLASS_CONSTRUCTORS = {
    "BinaryTargetConfig": "(base_url: 'str', model_name: 'str', model_version: 'str | None' = None, auth_env: 'str | None' = None, ca_bundle: 'str | None' = None, connect_timeout_seconds: 'float' = 5.0, read_timeout_seconds: 'float' = 30.0, max_request_bytes: 'int' = 1048576, max_response_bytes: 'int' = 8388608, protocol: 'str' = 'kserve-v2-rest', tensor_data_format: 'str' = 'binary') -> None",
    "GrpcTargetConfig": "(base_url: 'str', model_name: 'str', model_version: 'str | None' = None, auth_env: 'str | None' = None, ca_bundle: 'str | None' = None, connect_timeout_seconds: 'float' = 5.0, read_timeout_seconds: 'float' = 30.0, max_request_bytes: 'int' = 1048576, max_response_bytes: 'int' = 8388608, protocol: 'str' = 'kserve-v2-grpc', client_certificate: 'str | None' = None, client_key: 'str | None' = None) -> None",
    "BinaryTensorPayload": "(name: 'str', datatype: 'str', shape: 'tuple[int, ...]', data: 'TensorData') -> None",
    "BenchmarkReport": "(target: 'TargetConfig', case_id: 'str', requested_samples: 'int', requested_warmups: 'int', completed_samples_ns: 'tuple[int, ...]', completed_warmups: 'int', model_signature: 'ModelSignature | None', elapsed_seconds: 'float', max_duration_seconds: 'float', diagnostic_code: 'str | None' = None, error_summary: 'str | None' = None, budget_exceeded: 'bool' = False) -> None",
    "CapsuleVerification": "(capsule_sha256: 'str', archive_bytes: 'int', case_ids: 'tuple[str, ...]', policy_id: 'str', contract_fingerprint: 'str', member_count: 'int') -> None",
    "ReplayCapsule": "(manifest: 'Mapping[str, Any]', suite: 'tuple[TestCase, ...]', policy: 'Policy', contract_lock: 'ContractLock', capsule_sha256: 'str', archive_bytes: 'int') -> None",
    "ReplayReport": "(capsule: 'ReplayCapsule', target: 'TargetConfig', discovery: 'DiscoveryReport | None', contract_diff: 'ContractDiff | None', golden_report: 'GoldenSuiteReport | None', outcome: 'GateOutcome', started_at: 'str', completed_at: 'str', elapsed_seconds: 'float', diagnostic_code: 'str | None' = None, summary: 'str' = '') -> None",
    "ParityTargetReport": "(target_id: 'str', discovery: 'DiscoveryReport', capsule_contract_diff: 'ContractDiff | None', contract_fingerprint: 'str | None', invalid_case_ids: 'tuple[str, ...]' = (), metadata_freshness_outcome: 'str' = 'NOT_RUN', refreshed_contract_fingerprint: 'str | None' = None, freshness_diagnostic_code: 'str | None' = None) -> None",
    "ParityCaseComparison": "(case_id: 'str', state: 'CheckState', classification: 'DifferenceClass', summary: 'str', left_status_code: 'int | None', right_status_code: 'int | None', left_diagnostic_code: 'str | None', right_diagnostic_code: 'str | None', differences: 'tuple[TensorDifference, ...]', left_model_name: 'str | None' = None, right_model_name: 'str | None' = None, left_model_version: 'str | None' = None, right_model_version: 'str | None' = None) -> None",
    "ParityPairReport": "(left_target_id: 'str', right_target_id: 'str', execution_status: 'str', contract_diff: 'ContractDiff | None', cases: 'tuple[ParityCaseComparison, ...]') -> None",
    "ParityMatrixReport": "(capsule_sha256: 'str', capsule_contract_fingerprint: 'str', policy_id: 'str', case_ids: 'tuple[str, ...]', targets: 'tuple[ParityTargetReport, ...]', pairs: 'tuple[ParityPairReport, ...]', requests_attempted: 'int', elapsed_seconds: 'float', diagnostic_code: 'str | None' = None) -> None",
    "OmittedProfileCase": "(case_id: 'str', reason: 'str') -> None",
    "ProfileCaseSelection": "(profile: 'VerificationProfile', profile_sha256: 'str', total_case_count: 'int', eligible_case_count: 'int', selected_cases: 'tuple[TestCase, ...]', omitted_cases: 'tuple[OmittedProfileCase, ...]', request_multiplier: 'int', effective_max_requests: 'int', planned_request_count: 'int', coverage_ratio: 'float') -> None",
    "ProfileOperationProgress": "(operation: 'str', started_case_ids: 'tuple[str, ...]', not_run_case_ids: 'tuple[str, ...]', inference_requests_attempted: 'int') -> None",
    "ProfiledExecutionReport": "(operation: 'str', selection: 'ProfileCaseSelection', execution_report: 'Mapping[str, object]', progress: 'tuple[ProfileOperationProgress, ...]', elapsed_seconds: 'float', duration_budget_exceeded: 'bool', input_artifact_sha256: 'str | None' = None) -> None",
    "VerificationProfile": "(profile_id: 'str', include_labels: 'tuple[str, ...]' = (), include_case_ids: 'tuple[str, ...]' = (), exclude_labels: 'tuple[str, ...]' = (), exclude_case_ids: 'tuple[str, ...]' = (), max_cases: 'int | None' = None, max_requests: 'int | None' = None, max_duration_seconds: 'float | None' = None, minimum_coverage: 'float' = 0.0, minimum_gate_coverage: 'float | None' = None) -> None",
    "SignatureOperationReport": "(operation: 'str', artifact_kind: 'str', artifact_schema_version: 'str', artifact_sha256: 'str', artifact_size_bytes: 'int', signature_count: 'int', signature_key_ids: 'tuple[str, ...]' = (), verified_key_ids: 'tuple[str, ...]' = (), threshold: 'int | None' = None, distinct_trusted_key_count: 'int | None' = None, sidecar_written: 'bool | None' = None) -> None",
    "CaseComparison": "(case_id: 'str', state: 'CheckState', classification: 'DifferenceClass', summary: 'str', baseline_status_code: 'int | None', candidate_status_code: 'int | None', baseline_diagnostic_code: 'str | None', candidate_diagnostic_code: 'str | None', differences: 'tuple[TensorDifference, ...]', baseline_model_name: 'str | None' = None, candidate_model_name: 'str | None' = None, baseline_model_version: 'str | None' = None, candidate_model_version: 'str | None' = None) -> None",
    "ComparisonReport": "(baseline_discovery: 'DiscoveryReport', candidate_discovery: 'DiscoveryReport', contract_diff: 'ContractDiff | None', cases: 'tuple[CaseComparison, ...]', elapsed_seconds: 'float', atol: 'float', rtol: 'float', diagnostic_code: 'str | None' = None, error_summary: 'str | None' = None) -> None",
    "TensorDifference": "(tensor_name: 'str', classification: 'DifferenceClass', summary: 'str', mismatch_count: 'int' = 0, changed_count: 'int' = 0, baseline_datatype: 'str | None' = None, candidate_datatype: 'str | None' = None, baseline_shape: 'tuple[int, ...] | None' = None, candidate_shape: 'tuple[int, ...] | None' = None, atol: 'float' = 0.0, rtol: 'float' = 0.0, max_absolute_difference: 'int | float | None' = None, max_relative_difference: 'float | None' = None, max_absolute_index: 'str | None' = None) -> None",
    "ContractDiff": "(baseline_fingerprint: 'str', candidate_fingerprint: 'str', differences: 'tuple[ContractDifference, ...]') -> None",
    "ContractDifference": "(path: 'str', change: 'str', classification: 'ChangeClass', baseline: 'object', candidate: 'object') -> None",
    "ContractLock": "(signature: 'ModelSignature', fingerprint: 'str') -> None",
    "GateReport": "(outcome: 'GateOutcome', policy: 'Policy', target: 'TargetConfig', results: 'tuple[CheckResult, ...]', details: 'Mapping[str, object]', coverage: 'GateCoverage', fingerprints: 'Mapping[str, str | None]', discovery: 'DiscoveryReport | None', started_at: 'str', completed_at: 'str', elapsed_seconds: 'float', run_parameters: 'Mapping[str, object]') -> None",
    "GoldenCaseResult": "(case_id: 'str', state: 'CheckState', summary: 'str', diagnostic_code: 'str | None', elapsed_seconds: 'float', comparison_performed: 'bool', mismatch_count: 'int') -> None",
    "GoldenSuiteReport": "(target: 'TargetConfig', model_signature: 'ModelSignature', cases: 'tuple[GoldenCaseResult, ...]', elapsed_seconds: 'float') -> None",
    "CheckResult": "(check_id: 'str', category: 'str', state: 'CheckState', required: 'bool', summary: 'str', diagnostic_code: 'str | None' = None) -> None",
    "DiscoveryCheck": "(result: 'CheckResult', http_status_code: 'int | None' = None, elapsed_seconds: 'float | None' = None, source: 'str | None' = None) -> None",
    "GrpcDiscoveryCheck": "(result: 'CheckResult', http_status_code: 'int | None' = None, elapsed_seconds: 'float | None' = None, source: 'str | None' = None, *, grpc_status: 'str') -> None",
    "DiscoveryReport": "(target: 'TargetConfig', checks: 'tuple[DiscoveryCheck, ...]', server_metadata: 'ServerMetadata | None', model_signature: 'ModelSignature | None', elapsed_seconds: 'float') -> None",
    "GateCoverage": "(required_total: 'int', passed: 'int', failed: 'int', errored: 'int', skipped: 'int', not_run: 'int') -> None",
    "ModelSignature": "(model_name: 'str', inputs: 'tuple[TensorMetadata, ...]', outputs: 'tuple[TensorMetadata, ...]', model_version: 'str | None' = None, platform: 'str | None' = None) -> None",
    "Policy": "(policy_id: 'str', required_checks: 'tuple[str, ...]', atol: 'float' = 0.0, rtol: 'float' = 0.0, minimum_benchmark_samples: 'int' = 30, unsupported_check_behavior: 'str' = 'ERROR', skipped_check_behavior: 'str' = 'ERROR') -> None",
    "TargetConfig": "(base_url: 'str', model_name: 'str', model_version: 'str | None' = None, auth_env: 'str | None' = None, ca_bundle: 'str | None' = None, connect_timeout_seconds: 'float' = 5.0, read_timeout_seconds: 'float' = 30.0, max_request_bytes: 'int' = 1048576, max_response_bytes: 'int' = 8388608, protocol: 'str' = 'kserve-v2-rest') -> None",
    "TensorMetadata": "(name: 'str', datatype: 'str', shape: 'tuple[int, ...]') -> None",
    "TensorPayload": "(name: 'str', datatype: 'str', shape: 'tuple[int, ...]', data: 'TensorData') -> None",
    "TestCase": "(case_id: 'str', inputs: 'tuple[TensorPayload, ...]', expected_outputs: 'tuple[TensorPayload, ...] | None' = None, atol: 'float | None' = None, rtol: 'float | None' = None, labels: 'tuple[str, ...]' = ()) -> None",
}

EXPECTED_UNHASHABLE_DATACLASSES = {
    "ContractDifference",
    "ContractDiff",
    "ComparisonReport",
    "GateReport",
    "ReplayCapsule",
    "ReplayReport",
    "ParityTargetReport",
    "ParityPairReport",
    "ParityMatrixReport",
    "ProfileCaseSelection",
    "ProfiledExecutionReport",
}

EXPECTED_COMMAND_PATHS = {
    "discover",
    "inspect",
    "contract freeze",
    "contract diff",
    "test",
    "benchmark",
    "compare",
    "parity",
    "gate",
    "verify",
    "capsule export",
    "capsule verify",
    "replay",
    "sign",
    "verify-signature",
}

EXPECTED_OPTIONS = {
    "discover": {"--target", "--contract-out", "--format"},
    "inspect": {"--target", "--contract-out", "--format"},
    "contract freeze": {"--target", "--out", "--format"},
    "contract diff": {"--target", "--lock", "--format"},
    "test": {"--target", "--suite", "--profile", "--report", "--format"},
    "benchmark": {
        "--target",
        "--suite",
        "--case-id",
        "--requests",
        "--warmup",
        "--max-duration-seconds",
        "--format",
    },
    "compare": {
        "--baseline-target",
        "--candidate-target",
        "--suite",
        "--atol",
        "--rtol",
        "--profile",
        "--report",
        "--max-mismatch-examples",
        "--format",
    },
    "parity": {"--capsule", "--target", "--profile", "--report", "--format"},
    "gate": {
        "--target",
        "--policy",
        "--suite",
        "--contract-lock",
        "--baseline-target",
        "--skip-check",
        "--benchmark-requests",
        "--benchmark-warmups",
        "--benchmark-max-duration-seconds",
        "--profile",
        "--report",
        "--format",
    },
    "verify": {
        "--receipt",
        "--policy",
        "--target",
        "--suite",
        "--contract-lock",
        "--baseline-target",
        "--format",
    },
    "capsule export": {
        "--suite",
        "--case-id",
        "--policy",
        "--contract-lock",
        "--out",
        "--format",
    },
    "capsule verify": {"capsule", "--format"},
    "replay": {"--capsule", "--target", "--report", "--format"},
    "sign": {
        "--artifact",
        "--artifact-kind",
        "--private-key",
        "--out",
        "--password-env",
        "--format",
    },
    "verify-signature": {
        "--artifact",
        "--artifact-kind",
        "--signature",
        "--trust-policy",
        "--format",
    },
}


def _leaf_parsers(
    parser: argparse.ArgumentParser, prefix: str = ""
) -> dict[str, argparse.ArgumentParser]:
    leaves: dict[str, argparse.ArgumentParser] = {}
    for action in parser._actions:
        if not isinstance(action, argparse._SubParsersAction):
            continue
        for name, child in action.choices.items():
            path = f"{prefix} {name}".strip()
            if any(
                isinstance(item, argparse._SubParsersAction) for item in child._actions
            ):
                leaves.update(_leaf_parsers(child, path))
            else:
                leaves[path] = child
    return leaves


def _parameter_snapshot(function: object) -> tuple[tuple[str, str, str], ...]:
    signature = inspect.signature(function)
    result = []
    for parameter in signature.parameters.values():
        default = (
            _REQUIRED
            if parameter.default is inspect.Parameter.empty
            else repr(parameter.default)
        )
        result.append((parameter.name, parameter.kind.name, default))
    return tuple(result)


EXPECTED_DATACLASS_FIELD_TYPES = {
    "BinaryTargetConfig": (
        "str",
        "str",
        "str | None",
        "str | None",
        "str | None",
        "float",
        "float",
        "int",
        "int",
        "str",
        "str",
    ),
    "GrpcTargetConfig": (
        "str",
        "str",
        "str | None",
        "str | None",
        "str | None",
        "float",
        "float",
        "int",
        "int",
        "str",
        "str | None",
        "str | None",
    ),
    "BinaryTensorPayload": ("str", "str", "tuple[int, ...]", "TensorData"),
    "BenchmarkReport": (
        "TargetConfig",
        "str",
        "int",
        "int",
        "tuple[int, ...]",
        "int",
        "ModelSignature | None",
        "float",
        "float",
        "str | None",
        "str | None",
        "bool",
    ),
    "CapsuleVerification": ("str", "int", "tuple[str, ...]", "str", "str", "int"),
    "ReplayCapsule": (
        "Mapping[str, Any]",
        "tuple[TestCase, ...]",
        "Policy",
        "ContractLock",
        "str",
        "int",
    ),
    "ReplayReport": (
        "ReplayCapsule",
        "TargetConfig",
        "DiscoveryReport | None",
        "ContractDiff | None",
        "GoldenSuiteReport | None",
        "GateOutcome",
        "str",
        "str",
        "float",
        "str | None",
        "str",
    ),
    "ParityTargetReport": (
        "str",
        "DiscoveryReport",
        "ContractDiff | None",
        "str | None",
        "tuple[str, ...]",
        "str",
        "str | None",
        "str | None",
    ),
    "ParityCaseComparison": (
        "str",
        "CheckState",
        "DifferenceClass",
        "str",
        "int | None",
        "int | None",
        "str | None",
        "str | None",
        "tuple[TensorDifference, ...]",
        "str | None",
        "str | None",
        "str | None",
        "str | None",
    ),
    "ParityPairReport": (
        "str",
        "str",
        "str",
        "ContractDiff | None",
        "tuple[ParityCaseComparison, ...]",
    ),
    "ParityMatrixReport": (
        "str",
        "str",
        "str",
        "tuple[str, ...]",
        "tuple[ParityTargetReport, ...]",
        "tuple[ParityPairReport, ...]",
        "int",
        "float",
        "str | None",
    ),
    "OmittedProfileCase": ("str", "str"),
    "ProfileCaseSelection": (
        "VerificationProfile",
        "str",
        "int",
        "int",
        "tuple[TestCase, ...]",
        "tuple[OmittedProfileCase, ...]",
        "int",
        "int",
        "int",
        "float",
    ),
    "ProfileOperationProgress": ("str", "tuple[str, ...]", "tuple[str, ...]", "int"),
    "ProfiledExecutionReport": (
        "str",
        "ProfileCaseSelection",
        "Mapping[str, object]",
        "tuple[ProfileOperationProgress, ...]",
        "float",
        "bool",
        "str | None",
    ),
    "VerificationProfile": (
        "str",
        "tuple[str, ...]",
        "tuple[str, ...]",
        "tuple[str, ...]",
        "tuple[str, ...]",
        "int | None",
        "int | None",
        "float | None",
        "float",
        "float | None",
    ),
    "SignatureOperationReport": (
        "str",
        "str",
        "str",
        "str",
        "int",
        "int",
        "tuple[str, ...]",
        "tuple[str, ...]",
        "int | None",
        "int | None",
        "bool | None",
    ),
    "CaseComparison": (
        "str",
        "CheckState",
        "DifferenceClass",
        "str",
        "int | None",
        "int | None",
        "str | None",
        "str | None",
        "tuple[TensorDifference, ...]",
        "str | None",
        "str | None",
        "str | None",
        "str | None",
    ),
    "ComparisonReport": (
        "DiscoveryReport",
        "DiscoveryReport",
        "ContractDiff | None",
        "tuple[CaseComparison, ...]",
        "float",
        "float",
        "float",
        "str | None",
        "str | None",
    ),
    "TensorDifference": (
        "str",
        "DifferenceClass",
        "str",
        "int",
        "int",
        "str | None",
        "str | None",
        "tuple[int, ...] | None",
        "tuple[int, ...] | None",
        "float",
        "float",
        "int | float | None",
        "float | None",
        "str | None",
    ),
    "ContractDiff": ("str", "str", "tuple[ContractDifference, ...]"),
    "ContractDifference": ("str", "str", "ChangeClass", "object", "object"),
    "ContractLock": ("ModelSignature", "str"),
    "GateReport": (
        "GateOutcome",
        "Policy",
        "TargetConfig",
        "tuple[CheckResult, ...]",
        "Mapping[str, object]",
        "GateCoverage",
        "Mapping[str, str | None]",
        "DiscoveryReport | None",
        "str",
        "str",
        "float",
        "Mapping[str, object]",
    ),
    "GoldenCaseResult": (
        "str",
        "CheckState",
        "str",
        "str | None",
        "float",
        "bool",
        "int",
    ),
    "GoldenSuiteReport": (
        "TargetConfig",
        "ModelSignature",
        "tuple[GoldenCaseResult, ...]",
        "float",
    ),
    "CheckResult": ("str", "str", "CheckState", "bool", "str", "str | None"),
    "DiscoveryCheck": ("CheckResult", "int | None", "float | None", "str | None"),
    "GrpcDiscoveryCheck": (
        "CheckResult",
        "int | None",
        "float | None",
        "str | None",
        "str",
    ),
    "DiscoveryReport": (
        "TargetConfig",
        "tuple[DiscoveryCheck, ...]",
        "ServerMetadata | None",
        "ModelSignature | None",
        "float",
    ),
    "GateCoverage": ("int", "int", "int", "int", "int", "int"),
    "ModelSignature": (
        "str",
        "tuple[TensorMetadata, ...]",
        "tuple[TensorMetadata, ...]",
        "str | None",
        "str | None",
    ),
    "Policy": ("str", "tuple[str, ...]", "float", "float", "int", "str", "str"),
    "TargetConfig": (
        "str",
        "str",
        "str | None",
        "str | None",
        "str | None",
        "float",
        "float",
        "int",
        "int",
        "str",
    ),
    "TensorMetadata": ("str", "str", "tuple[int, ...]"),
    "TensorPayload": ("str", "str", "tuple[int, ...]", "TensorData"),
    "TestCase": (
        "str",
        "tuple[TensorPayload, ...]",
        "tuple[TensorPayload, ...] | None",
        "float | None",
        "float | None",
        "tuple[str, ...]",
    ),
}


class PythonApiCompatibilityTests(unittest.TestCase):
    def test_root_and_aggregate_export_lists_are_explicit_and_stable(self) -> None:
        self.assertEqual(tuple(inferseal.__all__), EXPECTED_ROOT_EXPORTS)
        self.assertEqual(tuple(public_api.__all__), EXPECTED_PUBLIC_API_EXPORTS)
        for name in EXPECTED_ROOT_EXPORTS:
            self.assertTrue(hasattr(inferseal, name), name)
        for name in EXPECTED_PUBLIC_API_EXPORTS:
            self.assertTrue(hasattr(public_api, name), name)

    def test_api_specification_names_every_exported_symbol(self) -> None:
        document = (
            ROOT / "docs" / "specifications" / "API_SPECIFICATION.md"
        ).read_text(encoding="utf-8")
        for name in (*EXPECTED_ROOT_EXPORTS, *EXPECTED_PUBLIC_API_EXPORTS):
            with self.subTest(symbol=name):
                self.assertIn(f"`{name}`", document)
        self.assertIn("There is no `InferSeal` class", document)

    def test_public_application_function_complete_signatures_are_stable(self) -> None:
        self.assertEqual(
            set(EXPECTED_FUNCTION_SIGNATURES), set(EXPECTED_FUNCTION_PARAMETERS)
        )
        for name, expected in EXPECTED_FUNCTION_SIGNATURES.items():
            with self.subTest(function=name):
                self.assertEqual(
                    str(inspect.signature(getattr(public_api, name))), expected
                )

    def test_public_application_function_parameter_contracts(self) -> None:
        actual_function_names = {
            name
            for name in public_api.__all__
            if callable(getattr(public_api, name))
            and not inspect.isclass(getattr(public_api, name))
        }
        self.assertEqual(actual_function_names, set(EXPECTED_FUNCTION_PARAMETERS))
        for name, expected in EXPECTED_FUNCTION_PARAMETERS.items():
            with self.subTest(function=name):
                self.assertEqual(
                    _parameter_snapshot(getattr(public_api, name)), expected
                )

    def test_public_application_function_return_annotations_are_stable(self) -> None:
        self.assertEqual(
            set(EXPECTED_FUNCTION_RETURN_ANNOTATIONS),
            set(EXPECTED_FUNCTION_PARAMETERS),
        )
        for name, expected in EXPECTED_FUNCTION_RETURN_ANNOTATIONS.items():
            with self.subTest(function=name):
                self.assertEqual(
                    str(inspect.signature(getattr(public_api, name)).return_annotation),
                    expected,
                )

    def test_public_dataclass_field_order_and_frozen_status_are_stable(self) -> None:
        actual_types = {
            name
            for name in public_api.__all__
            if inspect.isclass(getattr(public_api, name))
            and dataclasses.is_dataclass(getattr(public_api, name))
        }
        self.assertEqual(actual_types, set(EXPECTED_DATACLASS_FIELDS))
        for name, expected_fields in EXPECTED_DATACLASS_FIELDS.items():
            with self.subTest(dataclass=name):
                value_type = getattr(public_api, name)
                self.assertEqual(
                    tuple(field.name for field in dataclasses.fields(value_type)),
                    expected_fields,
                )
                self.assertEqual(
                    str(inspect.signature(value_type)),
                    EXPECTED_DATACLASS_CONSTRUCTORS[name],
                )
                self.assertTrue(value_type.__dataclass_params__.eq)
                self.assertIsNot(value_type.__eq__, object.__eq__)
                self.assertTrue(
                    all(field.init for field in dataclasses.fields(value_type))
                )
                self.assertTrue(
                    all(field.compare for field in dataclasses.fields(value_type))
                )
                if name in EXPECTED_UNHASHABLE_DATACLASSES:
                    self.assertIsNone(value_type.__hash__)
                else:
                    self.assertIsNotNone(value_type.__hash__)
                actual_types = tuple(
                    str(field.type) for field in dataclasses.fields(value_type)
                )
                self.assertEqual(actual_types, EXPECTED_DATACLASS_FIELD_TYPES[name])
                self.assertTrue(value_type.__dataclass_params__.frozen)

    def test_hashability_contract_is_explicit_for_public_value_objects(self) -> None:
        target = TargetConfig(base_url="https://example.test", model_name="model")
        tensor = public_api.TensorMetadata(name="x", datatype="FP32", shape=(1,))
        signature = public_api.ModelSignature(
            model_name="model", inputs=(tensor,), outputs=(tensor,)
        )
        payload = public_api.TensorPayload(
            name="x", datatype="FP32", shape=(1,), data=(1.0,)
        )
        case = public_api.TestCase(case_id="case-1", inputs=(payload,))
        check = public_api.CheckResult(
            check_id="server.ready",
            category="health",
            state=CheckState.PASS,
            required=True,
            summary="ready",
        )
        discovery_check = public_api.DiscoveryCheck(result=check)
        grpc_discovery_check = public_api.GrpcDiscoveryCheck(
            result=check, source="grpc", grpc_status="NOT_FOUND"
        )
        discovery = public_api.DiscoveryReport(
            target=target,
            checks=(discovery_check,),
            server_metadata=None,
            model_signature=signature,
            elapsed_seconds=0.1,
        )
        policy = public_api.Policy(
            policy_id="release", required_checks=("server.ready",)
        )
        golden_case = public_api.GoldenCaseResult(
            case_id="case-1",
            state=CheckState.PASS,
            summary="passed",
            diagnostic_code=None,
            elapsed_seconds=0.1,
            comparison_performed=False,
            mismatch_count=0,
        )
        tensor_difference = public_api.TensorDifference(
            tensor_name="y",
            classification=public_api.DifferenceClass.IDENTICAL,
            summary="identical",
        )
        case_comparison = public_api.CaseComparison(
            case_id="case-1",
            state=CheckState.PASS,
            classification=public_api.DifferenceClass.IDENTICAL,
            summary="identical",
            baseline_status_code=200,
            candidate_status_code=200,
            baseline_diagnostic_code=None,
            candidate_diagnostic_code=None,
            differences=(tensor_difference,),
        )
        values = {
            "BenchmarkReport": public_api.BenchmarkReport(
                target, "case-1", 1, 0, (100,), 0, None, 0.1, 5.0
            ),
            "CapsuleVerification": public_api.CapsuleVerification(
                "0" * 64, 128, ("case-1",), "release", "1" * 64, 4
            ),
            "CaseComparison": case_comparison,
            "ParityCaseComparison": public_api.ParityCaseComparison(
                case_id="case-1",
                state=CheckState.PASS,
                classification=public_api.DifferenceClass.IDENTICAL,
                summary="identical",
                left_status_code=200,
                right_status_code=200,
                left_diagnostic_code=None,
                right_diagnostic_code=None,
                differences=(tensor_difference,),
            ),
            "TensorDifference": tensor_difference,
            "OmittedProfileCase": public_api.OmittedProfileCase(
                "case-2", "NOT_SELECTED_BY_PROFILE"
            ),
            "ProfileOperationProgress": public_api.ProfileOperationProgress(
                "test", ("case-1",), (), 1
            ),
            "VerificationProfile": public_api.VerificationProfile("snapshot"),
            "SignatureOperationReport": public_api.SignatureOperationReport(
                "verify",
                "gate-receipt",
                "inferseal.gate-receipt.v1",
                "a" * 64,
                1024,
                1,
                verified_key_ids=("sha256:" + "b" * 64,),
                threshold=1,
                distinct_trusted_key_count=1,
            ),
            "ContractLock": public_api.build_contract_lock(signature),
            "GoldenCaseResult": golden_case,
            "GoldenSuiteReport": public_api.GoldenSuiteReport(
                target, signature, (golden_case,), 0.1
            ),
            "CheckResult": check,
            "DiscoveryCheck": discovery_check,
            "GrpcDiscoveryCheck": grpc_discovery_check,
            "DiscoveryReport": discovery,
            "GateCoverage": public_api.GateCoverage(1, 1, 0, 0, 0, 0),
            "ModelSignature": signature,
            "Policy": policy,
            "TargetConfig": target,
            "BinaryTargetConfig": public_api.BinaryTargetConfig(
                base_url="https://example.test", model_name="model"
            ),
            "GrpcTargetConfig": public_api.GrpcTargetConfig(
                base_url="https://example.test:9001", model_name="model"
            ),
            "TensorMetadata": tensor,
            "TensorPayload": payload,
            "BinaryTensorPayload": public_api.BinaryTensorPayload(
                "x", "FP16", (1,), [1.0]
            ),
            "TestCase": case,
        }
        self.assertEqual(
            set(values),
            set(EXPECTED_DATACLASS_FIELDS) - EXPECTED_UNHASHABLE_DATACLASSES,
        )
        for name, value in values.items():
            with self.subTest(value_type=name):
                self.assertIsNotNone(type(value).__hash__)
                self.assertIsInstance(hash(value), int)
                self.assertEqual(value, copy.copy(value))
        for name in EXPECTED_UNHASHABLE_DATACLASSES:
            with self.subTest(value_type=name):
                value_type = getattr(public_api, name)
                self.assertIsNone(value_type.__hash__)
                with self.assertRaises(TypeError):
                    hash(object.__new__(value_type))

    def test_mapping_bearing_value_objects_expose_defensive_read_only_root_mappings(
        self,
    ) -> None:
        target = TargetConfig(base_url="https://example.test", model_name="model")
        tensor = public_api.TensorMetadata(name="x", datatype="FP32", shape=(1,))
        signature = public_api.ModelSignature(
            model_name="model", inputs=(tensor,), outputs=(tensor,)
        )
        payload = public_api.TensorPayload(
            name="x", datatype="FP32", shape=(1,), data=(1.0,)
        )
        case = public_api.TestCase(case_id="case-1", inputs=(payload,))
        policy = public_api.Policy(
            policy_id="release", required_checks=("server.ready",)
        )
        lock = public_api.build_contract_lock(signature)

        manifest = {"schema_version": "inferseal.capsule.v1", "case_count": 1}
        capsule = public_api.ReplayCapsule(
            manifest=manifest,
            suite=(case,),
            policy=policy,
            contract_lock=lock,
            capsule_sha256="0" * 64,
            archive_bytes=128,
        )
        self.assertIsInstance(capsule.manifest, MappingProxyType)
        self.assertIsInstance(capsule.manifest, Mapping)
        manifest["added_after_creation"] = True
        self.assertNotIn("added_after_creation", capsule.manifest)
        with self.assertRaises(TypeError):
            capsule.manifest["caller_mutation"] = True  # type: ignore[index]

        details = {"server": {"state": "ready"}}
        fingerprints = {"target_config_sha256": "1" * 64}
        run_parameters = {"benchmark_requests": 10}
        gate = public_api.GateReport(
            outcome=GateOutcome.PASS,
            policy=policy,
            target=target,
            results=(),
            details=details,
            coverage=public_api.GateCoverage(0, 0, 0, 0, 0, 0),
            fingerprints=fingerprints,
            discovery=None,
            started_at="2026-12-31T00:00:00Z",
            completed_at="2026-12-31T00:00:01Z",
            elapsed_seconds=1.0,
            run_parameters=run_parameters,
        )
        self.assertIsInstance(gate.details, MappingProxyType)
        self.assertIsInstance(gate.fingerprints, MappingProxyType)
        self.assertIsInstance(gate.run_parameters, MappingProxyType)
        details["added_after_creation"] = "ignored"
        fingerprints.clear()
        run_parameters["benchmark_requests"] = 999
        self.assertNotIn("added_after_creation", gate.details)
        self.assertIn("target_config_sha256", gate.fingerprints)
        self.assertEqual(gate.run_parameters["benchmark_requests"], 10)
        with self.assertRaises(TypeError):
            gate.details["caller_mutation"] = True  # type: ignore[index]
        with self.assertRaises(TypeError):
            gate.fingerprints["caller_mutation"] = "x"  # type: ignore[index]
        with self.assertRaises(TypeError):
            gate.run_parameters["caller_mutation"] = True  # type: ignore[index]

    def test_outcome_exit_code_and_exception_contract(self) -> None:
        self.assertEqual(
            [item.value for item in GateOutcome], ["PASS", "FAIL", "ERROR"]
        )
        self.assertEqual(
            [item.value for item in CheckState],
            ["PASS", "FAIL", "ERROR", "SKIPPED", "NOT_RUN"],
        )
        self.assertEqual(
            {item.name: item.value for item in ExitCode},
            {
                "SUCCESS": 0,
                "VERIFICATION_FAILED": 1,
                "INVALID_INPUT": 2,
                "EXECUTION_ERROR": 3,
                "INTEGRITY_ERROR": 4,
                "INTERNAL_ERROR": 5,
            },
        )
        self.assertTrue(issubclass(public_api.HttpStatusError, InferSealError))
        self.assertTrue(
            issubclass(public_api.UnsupportedCapabilityError, InferSealError)
        )

    def test_frozen_value_object_attribute_assignment_is_rejected(self) -> None:
        target = TargetConfig(base_url="https://example.test", model_name="model")
        with self.assertRaises(FrozenInstanceError):
            target.model_name = "other"  # type: ignore[misc]

    def test_python_metadata_matches_the_declared_cpython_test_matrix(self) -> None:
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]
        self.assertEqual(project["requires-python"], ">=3.11,<3.16")
        self.assertEqual(project["dependencies"], [])
        self.assertIn(
            "Programming Language :: Python :: 3 :: Only", project["classifiers"]
        )
        self.assertIn(
            "Programming Language :: Python :: Implementation :: CPython",
            project["classifiers"],
        )
        for minor in ("3.11", "3.12", "3.13", "3.14", "3.15"):
            self.assertIn(
                f"Programming Language :: Python :: {minor}", project["classifiers"]
            )


class CliCompatibilityTests(unittest.TestCase):
    def test_global_help_and_version_flags_are_stable(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as raised:
                from inferseal.cli import main

                main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        help_text = stdout.getvalue()
        self.assertIn("usage: inferseal", help_text)
        for command in (
            "discover",
            "contract",
            "test",
            "benchmark",
            "compare",
            "parity",
            "gate",
            "verify",
            "capsule",
            "replay",
        ):
            self.assertIn(command, help_text)
        self.assertIn("--version", help_text)

    def test_public_command_tree_and_aliases_are_stable(self) -> None:
        root = build_parser()
        leaves = _leaf_parsers(root)
        self.assertEqual(set(leaves), EXPECTED_COMMAND_PATHS)
        self.assertIs(leaves["discover"], leaves["inspect"])

    def test_leaf_option_names_and_machine_format_defaults_are_stable(self) -> None:
        leaves = _leaf_parsers(build_parser())
        for path, parser in leaves.items():
            with self.subTest(command=path):
                actual_options = {
                    option
                    for action in parser._actions
                    if action.dest != "help"
                    for option in action.option_strings
                }
                positional = {
                    action.dest
                    for action in parser._actions
                    if not action.option_strings and action.dest != "help"
                }
                actual = actual_options | positional
                self.assertEqual(actual, EXPECTED_OPTIONS[path])
                format_action = next(
                    action
                    for action in parser._actions
                    if "--format" in action.option_strings
                )
                self.assertEqual(format_action.choices, ("human", "json"))
                self.assertEqual(format_action.default, "human")
                self.assertFalse(format_action.required)

    def test_cli_defaults_and_repeatable_options_are_stable(self) -> None:
        leaves = _leaf_parsers(build_parser())
        defaults = {
            "benchmark": {
                "--requests": 100,
                "--warmup": 10,
                "--max-duration-seconds": 300.0,
            },
            "compare": {"--atol": 0.0, "--rtol": 0.0},
            "gate": {
                "--benchmark-requests": 100,
                "--benchmark-warmups": 10,
                "--benchmark-max-duration-seconds": 300.0,
                "--skip-check": [],
            },
        }
        for path, options in defaults.items():
            for option, expected in options.items():
                action = next(
                    item
                    for item in leaves[path]._actions
                    if option in item.option_strings
                )
                self.assertEqual(action.default, expected, (path, option))
        for path, option in (
            ("gate", "--skip-check"),
            ("capsule export", "--case-id"),
        ):
            action = next(
                item for item in leaves[path]._actions if option in item.option_strings
            )
            self.assertIsInstance(action, argparse._AppendAction)


class SchemaCompatibilityTests(unittest.TestCase):
    def test_v1_schema_resource_names_and_ids_are_frozen(self) -> None:
        schema_dir = ROOT / "src" / "inferseal" / "schemas"
        actual_names = {item.name for item in schema_dir.glob("*.json")}
        self.assertEqual(actual_names, set(EXPECTED_SCHEMAS))
        for name, expected_id in EXPECTED_SCHEMAS.items():
            with self.subTest(schema=name):
                import json

                document = json.loads((schema_dir / name).read_text(encoding="utf-8"))
                self.assertEqual(document.get("$id"), expected_id)
                self.assertEqual(
                    document.get("$schema"),
                    "https://json-schema.org/draft/2020-12/schema",
                )
