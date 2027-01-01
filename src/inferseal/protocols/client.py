"""Transport-neutral KServe V2 client selection; gRPC imports remain lazy."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from inferseal.configuration.target import GrpcTargetConfig, TargetConfig
from inferseal.domain.errors import UnsupportedCapabilityError
from inferseal.domain.tensors import TensorPayload
from inferseal.protocols.kserve_v2_rest import (
    HealthProbe,
    InferenceResponse,
    ModelMetadata,
    ServerMetadata,
)


class KServeV2Client(Protocol):
    """Synchronous, sequential interface shared by the REST and gRPC adapters."""

    def server_live(self) -> HealthProbe: ...

    def server_ready(self) -> HealthProbe: ...

    def model_ready(self) -> HealthProbe: ...

    def server_metadata(self) -> ServerMetadata: ...

    def model_metadata(self) -> ModelMetadata: ...

    def infer(
        self,
        inputs: tuple[TensorPayload, ...],
        *,
        request_id: str,
        requested_outputs: tuple[str, ...] | None = None,
    ) -> InferenceResponse: ...


def create_inference_client(
    target: TargetConfig,
    *,
    environ: Mapping[str, str] | None = None,
) -> KServeV2Client:
    """Build the explicitly selected transport without importing unused extras."""
    if isinstance(target, GrpcTargetConfig):
        try:
            from inferseal.protocols.kserve_v2_grpc import KServeV2GrpcClient
        except ModuleNotFoundError as exc:
            if exc.name in {"grpc", "google", "google.protobuf"}:
                raise UnsupportedCapabilityError(
                    "KServe V2 gRPC requires the optional 'grpc' extra; "
                    "install InferSeal with inferseal[grpc]"
                ) from exc
            raise
        return KServeV2GrpcClient(target, environ=environ)

    from inferseal.protocols.kserve_v2_rest import KServeV2RestClient
    from inferseal.transport.http_client import HttpTransport

    return KServeV2RestClient(target, HttpTransport(target, environ=environ))
