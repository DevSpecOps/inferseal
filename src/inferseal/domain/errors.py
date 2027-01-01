"""Typed, safe-to-display errors raised by InferSeal."""

from __future__ import annotations


class InferSealError(Exception):
    """Base class for expected InferSeal failures.

    Boundary messages should contain safe diagnostics, never credentials or
    complete request/response payloads. Wrap low-level errors without copying
    potentially sensitive messages verbatim.
    """

    diagnostic_code = "INFERSEAL_ERROR"


class ConfigurationError(InferSealError):
    """A configuration file or value is invalid."""

    diagnostic_code = "CONFIGURATION_INVALID"


class ValidationError(InferSealError):
    """A domain value or external document violates its contract."""

    diagnostic_code = "INPUT_VALIDATION_FAILED"


class ProtocolError(InferSealError):
    """A remote endpoint returned a response outside the protocol contract."""

    diagnostic_code = "PROTOCOL_RESPONSE_INVALID"


class HttpStatusError(ProtocolError):
    """An HTTP endpoint responded with a non-success status code."""

    def __init__(self, status_code: int, context: str) -> None:
        self.status_code = status_code
        super().__init__(f"{context} endpoint returned HTTP status {status_code}")

    diagnostic_code = "HTTP_STATUS_NOT_SUCCESS"


class TransportError(InferSealError):
    """A network operation could not be completed safely."""

    diagnostic_code = "TRANSPORT_FAILED"


class IntegrityError(InferSealError):
    """An evidence artifact failed structural or integrity checks."""

    diagnostic_code = "INTEGRITY_VALIDATION_FAILED"


class InternalError(InferSealError):
    """An unexpected internal failure has been converted to a safe diagnostic."""

    diagnostic_code = "INTERNAL_ERROR"


class UnsupportedCapabilityError(InferSealError):
    """A valid protocol feature is outside the explicitly supported profile."""

    diagnostic_code = "CAPABILITY_UNSUPPORTED"


class GrpcStatusError(TransportError):
    """A gRPC RPC failure with a safe protocol status and verification class."""

    diagnostic_code = "GRPC_RPC_FAILED"

    def __init__(self, grpc_status: str, check_state: str) -> None:
        if grpc_status not in {
            "CANCELLED",
            "UNKNOWN",
            "INVALID_ARGUMENT",
            "DEADLINE_EXCEEDED",
            "NOT_FOUND",
            "ALREADY_EXISTS",
            "PERMISSION_DENIED",
            "RESOURCE_EXHAUSTED",
            "FAILED_PRECONDITION",
            "ABORTED",
            "OUT_OF_RANGE",
            "UNIMPLEMENTED",
            "INTERNAL",
            "UNAVAILABLE",
            "DATA_LOSS",
            "UNAUTHENTICATED",
        }:
            grpc_status = "UNKNOWN"
        if check_state not in {"FAIL", "ERROR"}:
            check_state = "ERROR"
        self.grpc_status = grpc_status
        self.check_state = check_state
        super().__init__(f"gRPC server returned status {grpc_status}")
