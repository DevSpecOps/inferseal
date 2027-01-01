"""Explicit public API exports for editor and documentation tooling."""

from inferseal import (
    CheckResult,
    CheckState,
    ExitCode,
    GateCoverage,
    GateOutcome,
    HttpStatusError,
    InferSealError,
    ModelSignature,
    Policy,
    TargetConfig,
    TensorMetadata,
    TensorPayload,
    TestCase,
    calculate_coverage,
)
from inferseal.application.benchmarking import (
    BenchmarkReport,
    nearest_rank_percentile,
    run_benchmark,
)
from inferseal.application.comparison import (
    CaseComparison,
    ComparisonReport,
    DifferenceClass,
    TensorDifference,
    compare_suite,
)
from inferseal.application.contract_lock import (
    ChangeClass,
    ContractDiff,
    ContractDifference,
    ContractLock,
    build_contract_lock,
    contract_fingerprint,
    diff_contract,
    load_contract_lock,
    write_contract_lock,
)
from inferseal.application.discovery import (
    DiscoveryCheck,
    DiscoveryReport,
    build_contract_draft,
    discover_target,
    write_contract_draft,
)
from inferseal.application.gate import GateReport, run_gate
from inferseal.application.golden_testing import (
    GoldenCaseResult,
    GoldenSuiteReport,
    run_golden_suite,
)
from inferseal.application.parity import (
    ParityCaseComparison,
    ParityMatrixReport,
    ParityPairReport,
    ParityTargetReport,
    compare_capsule_matrix,
)
from inferseal.application.replay import ReplayReport, replay_capsule
from inferseal.configuration import load_policy, load_target_config, load_test_suite
from inferseal.domain.errors import UnsupportedCapabilityError
from inferseal.evidence.capsule import (
    CapsuleVerification,
    ReplayCapsule,
    export_capsule,
    load_capsule,
    verify_capsule,
)
from inferseal.evidence.receipt_verifier import verify_gate_receipt

__all__ = [
    "BenchmarkReport",
    "CapsuleVerification",
    "ReplayCapsule",
    "ReplayReport",
    "ParityCaseComparison",
    "ParityMatrixReport",
    "ParityPairReport",
    "ParityTargetReport",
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
    "DiscoveryReport",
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
    "calculate_coverage",
    "build_contract_lock",
    "compare_suite",
    "compare_capsule_matrix",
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
    "verify_capsule",
    "verify_gate_receipt",
    "write_contract_lock",
    "load_policy",
    "load_target_config",
    "load_test_suite",
    "build_contract_draft",
    "discover_target",
    "write_contract_draft",
]
