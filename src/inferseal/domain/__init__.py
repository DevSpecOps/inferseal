"""Framework-independent InferSeal domain types."""

from inferseal.domain.checks import CheckResult, calculate_coverage
from inferseal.domain.errors import (
    ConfigurationError,
    HttpStatusError,
    InferSealError,
    IntegrityError,
    InternalError,
    ProtocolError,
    TransportError,
    UnsupportedCapabilityError,
    ValidationError,
)
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState, ExitCode, GateCoverage, GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorMetadata, TensorPayload
from inferseal.domain.test_cases import TestCase

__all__ = [
    "CheckResult",
    "CheckState",
    "ConfigurationError",
    "ExitCode",
    "GateCoverage",
    "GateOutcome",
    "HttpStatusError",
    "InferSealError",
    "IntegrityError",
    "InternalError",
    "ModelSignature",
    "Policy",
    "ProtocolError",
    "TensorMetadata",
    "TensorPayload",
    "TestCase",
    "TransportError",
    "UnsupportedCapabilityError",
    "ValidationError",
    "calculate_coverage",
]
