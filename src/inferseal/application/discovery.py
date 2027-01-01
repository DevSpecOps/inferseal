"""Read-only KServe V2 target discovery and contract-draft generation."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from inferseal import __version__
from inferseal.configuration.target import TargetConfig
from inferseal.domain.checks import CheckResult, calculate_coverage
from inferseal.domain.errors import (
    ConfigurationError,
    InferSealError,
    InternalError,
    ValidationError,
)
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState, GateCoverage, GateOutcome
from inferseal.evidence.canonical_json import CANONICALIZATION_ID, canonical_sha256
from inferseal.protocols.client import create_inference_client
from inferseal.protocols.kserve_v2_rest import (
    HealthProbe,
    ModelMetadata,
    ServerMetadata,
)

_REQUIRED_DISCOVERY_CHECKS = (
    "server.live",
    "server.ready",
    "server.metadata",
    "model.ready",
    "model.metadata",
)


@dataclass(frozen=True, slots=True)
class DiscoveryCheck:
    """One safe discovery check plus non-sensitive transport timing metadata."""

    result: CheckResult
    http_status_code: int | None = None
    elapsed_seconds: float | None = None
    source: str | None = None

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "check_id": self.result.check_id,
            "category": self.result.category,
            "state": self.result.state.value,
            "required": self.result.required,
            "summary": self.result.summary,
        }
        if self.result.diagnostic_code is not None:
            value["diagnostic_code"] = self.result.diagnostic_code
        if self.http_status_code is not None:
            value["http_status_code"] = self.http_status_code
        if self.elapsed_seconds is not None:
            value["elapsed_seconds"] = round(self.elapsed_seconds, 6)
        if self.source is not None:
            value["evidence_source"] = self.source
        return value


_GRPC_STATUS_NAMES = frozenset(
    {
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
    }
)


@dataclass(frozen=True, slots=True)
class GrpcDiscoveryCheck(DiscoveryCheck):
    """A discovery check that carries an official gRPC status without HTTP aliases."""

    grpc_status: str = field(kw_only=True)

    def __post_init__(self) -> None:
        if self.grpc_status not in _GRPC_STATUS_NAMES:
            raise ValidationError(
                "GrpcDiscoveryCheck requires a known gRPC status name"
            )
        if self.http_status_code is not None:
            raise ValidationError("GrpcDiscoveryCheck cannot carry an HTTP status code")
        if self.source != "grpc":
            raise ValidationError("GrpcDiscoveryCheck evidence source must be 'grpc'")

    def to_dict(self) -> dict[str, object]:
        value = DiscoveryCheck.to_dict(self)
        value["grpc_status"] = self.grpc_status
        return value


@dataclass(frozen=True, slots=True)
class DiscoveryReport:
    """Read-only discovery results; no live input or output tensor values."""

    target: TargetConfig
    checks: tuple[DiscoveryCheck, ...]
    server_metadata: ServerMetadata | None
    model_signature: ModelSignature | None
    elapsed_seconds: float

    @property
    def coverage(self) -> GateCoverage:
        return calculate_coverage(
            _REQUIRED_DISCOVERY_CHECKS,
            tuple(item.result for item in self.checks),
        )

    @property
    def outcome(self) -> GateOutcome:
        return self.coverage.outcome

    def to_dict(self) -> dict[str, object]:
        coverage = self.coverage
        value: dict[str, object] = {
            "schema_version": (
                "inferseal.discovery.v2"
                if self.target.protocol == "kserve-v2-grpc"
                else "inferseal.discovery.v1"
            ),
            "outcome": self.outcome.value,
            "target": {
                "protocol": self.target.protocol,
                "base_url": self.target.base_url,
                "model_name": self.target.model_name,
                "model_version": self.target.model_version,
            },
            "checks": [item.to_dict() for item in self.checks],
            "coverage": {
                "required_total": coverage.required_total,
                "passed": coverage.passed,
                "failed": coverage.failed,
                "errored": coverage.errored,
                "skipped": coverage.skipped,
                "not_run": coverage.not_run,
            },
            "elapsed_seconds": round(self.elapsed_seconds, 6),
        }
        if self.server_metadata is not None:
            value["server_metadata"] = self.server_metadata.to_dict()
        if self.model_signature is not None:
            value["model_signature"] = self.model_signature.to_dict()
        return value


def _failure_check(
    check_id: str,
    category: str,
    error: InferSealError,
) -> DiscoveryCheck:
    raw_status_code = getattr(error, "status_code", None)
    status_code = raw_status_code if isinstance(raw_status_code, int) else None
    raw_grpc_status = getattr(error, "grpc_status", None)
    grpc_status = raw_grpc_status if isinstance(raw_grpc_status, str) else None
    raw_check_state = getattr(error, "check_state", None)
    state = (
        CheckState(raw_check_state)
        if raw_check_state in {"FAIL", "ERROR"}
        else CheckState.FAIL
        if status_code is not None and 400 <= status_code < 500
        else CheckState.ERROR
    )
    if grpc_status is not None:
        summary = f"{category.capitalize()} endpoint returned gRPC status {grpc_status}"
    elif status_code is not None:
        summary = f"{category.capitalize()} endpoint returned HTTP {status_code}"
    else:
        summary = f"{category.capitalize()} check failed ({error.diagnostic_code})"
    result = CheckResult(
        check_id=check_id,
        category=category,
        state=state,
        required=True,
        summary=summary,
        diagnostic_code=error.diagnostic_code,
    )
    if grpc_status is not None:
        return GrpcDiscoveryCheck(
            result=result,
            elapsed_seconds=None,
            source="grpc",
            grpc_status=grpc_status,
        )
    return DiscoveryCheck(
        result=result,
        http_status_code=status_code,
    )


def _success_check(
    check_id: str,
    category: str,
    summary: str,
    *,
    status_code: int | None = None,
    elapsed_seconds: float | None = None,
    source: str | None = None,
    state: CheckState = CheckState.PASS,
    diagnostic_code: str | None = None,
) -> DiscoveryCheck:
    return DiscoveryCheck(
        result=CheckResult(
            check_id=check_id,
            category=category,
            state=state,
            required=True,
            summary=summary,
            diagnostic_code=diagnostic_code,
        ),
        http_status_code=status_code,
        elapsed_seconds=elapsed_seconds,
        source=source,
    )


def discover_target(
    target: TargetConfig,
    *,
    environ: Mapping[str, str] | None = None,
) -> DiscoveryReport:
    """Discover server/model metadata and readiness using read-only calls."""
    started = time.monotonic()
    checks: list[DiscoveryCheck] = []
    server_metadata: ServerMetadata | None = None
    model_signature: ModelSignature | None = None
    try:
        client = create_inference_client(target, environ=environ)
    except InferSealError as exc:
        for check_id, category in (
            ("server.live", "health"),
            ("server.ready", "health"),
            ("server.metadata", "metadata"),
            ("model.ready", "health"),
            ("model.metadata", "metadata"),
        ):
            checks.append(_failure_check(check_id, category, exc))
        return DiscoveryReport(
            target=target,
            checks=tuple(checks),
            server_metadata=None,
            model_signature=None,
            elapsed_seconds=time.monotonic() - started,
        )
    except Exception:
        unexpected = InternalError("Inference transport initialization failed")
        for check_id, category in (
            ("server.live", "health"),
            ("server.ready", "health"),
            ("server.metadata", "metadata"),
            ("model.ready", "health"),
            ("model.metadata", "metadata"),
        ):
            checks.append(_failure_check(check_id, category, unexpected))
        return DiscoveryReport(
            target=target,
            checks=tuple(checks),
            server_metadata=None,
            model_signature=None,
            elapsed_seconds=time.monotonic() - started,
        )

    operations = (
        ("server.live", "health", client.server_live),
        ("server.ready", "health", client.server_ready),
        ("server.metadata", "metadata", client.server_metadata),
        ("model.ready", "health", client.model_ready),
        ("model.metadata", "metadata", client.model_metadata),
    )
    for check_id, category, operation in operations:
        try:
            outcome = operation()
        except InferSealError as exc:
            checks.append(_failure_check(check_id, category, exc))
        except Exception:
            unexpected = InternalError("Unexpected discovery operation failure")
            checks.append(_failure_check(check_id, category, unexpected))
        else:
            if isinstance(outcome, HealthProbe):
                state = outcome.state
                if state is CheckState.PASS:
                    summary = f"{check_id.replace('.', ' ').capitalize()} probe passed"
                elif outcome.source == "http_status":
                    summary = f"{check_id.replace('.', ' ').capitalize()} probe returned HTTP {outcome.status_code}"
                elif outcome.source == "grpc":
                    summary = f"{check_id.replace('.', ' ').capitalize()} probe returned false readiness"
                else:
                    summary = f"{check_id.replace('.', ' ').capitalize()} probe returned false readiness"
                checks.append(
                    _success_check(
                        check_id,
                        category,
                        summary,
                        status_code=outcome.status_code,
                        elapsed_seconds=outcome.elapsed_seconds,
                        source=("grpc" if outcome.source == "grpc" else outcome.source),
                        state=state,
                        diagnostic_code=(
                            "HTTP_SERVER_ERROR" if state is CheckState.ERROR else None
                        ),
                    )
                )
            elif isinstance(outcome, ServerMetadata):
                server_metadata = outcome
                checks.append(
                    _success_check(
                        check_id,
                        category,
                        "Server metadata validated",
                        status_code=outcome.status_code,
                        elapsed_seconds=outcome.elapsed_seconds,
                        source=(
                            "grpc"
                            if target.protocol == "kserve-v2-grpc"
                            else "json_body"
                        ),
                    )
                )
            elif isinstance(outcome, ModelMetadata):
                model_signature = outcome.signature
                checks.append(
                    _success_check(
                        check_id,
                        category,
                        "Model metadata and tensor signature validated",
                        status_code=outcome.status_code,
                        elapsed_seconds=outcome.elapsed_seconds,
                        source=(
                            "grpc"
                            if target.protocol == "kserve-v2-grpc"
                            else "json_body"
                        ),
                    )
                )

    return DiscoveryReport(
        target=target,
        checks=tuple(checks),
        server_metadata=server_metadata,
        model_signature=model_signature,
        elapsed_seconds=time.monotonic() - started,
    )


def build_contract_draft(signature: ModelSignature) -> dict[str, object]:
    """Build a deterministic signature-only draft with no expected outputs."""
    payload: dict[str, object] = {
        "schema_version": "inferseal.contract-draft.v1",
        "status": "DRAFT",
        "model_signature": signature.to_dict(),
    }
    fingerprint = canonical_sha256(
        {
            "canonicalization": CANONICALIZATION_ID,
            "payload": payload,
        }
    )
    return {
        **payload,
        "created_by": {"name": "InferSeal", "version": __version__},
        "fingerprint": {
            "algorithm": "sha256",
            "canonicalization": CANONICALIZATION_ID,
            "value": fingerprint,
        },
    }


def write_contract_draft(path: Path, signature: ModelSignature) -> Path:
    """Create a new contract draft with exclusive-create semantics (never overwrite)."""
    if not path.parent.exists() or not path.parent.is_dir():
        raise ConfigurationError("Contract output parent directory must already exist")
    payload = (
        json.dumps(
            build_contract_draft(signature),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        + b"\n"
    )
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ConfigurationError(
            "Contract output already exists; refusing to overwrite it"
        ) from exc
    except OSError as exc:
        raise ConfigurationError("Could not create contract draft output file") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise ConfigurationError(
            "Could not finish writing contract draft output file"
        ) from exc
    return path
