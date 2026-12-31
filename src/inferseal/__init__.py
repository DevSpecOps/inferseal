"""InferSeal: Seal every inference. Trust every release."""

from inferseal.configuration.target import TargetConfig
from inferseal.domain import (
    CheckResult,
    CheckState,
    ExitCode,
    GateCoverage,
    GateOutcome,
    HttpStatusError,
    InferSealError,
    ModelSignature,
    Policy,
    TensorMetadata,
    TensorPayload,
    TestCase,
    UnsupportedCapabilityError,
    calculate_coverage,
)

__version__ = "0.1.0"

__all__ = [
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
]
