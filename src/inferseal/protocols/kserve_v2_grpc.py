"""Optional KServe V2 gRPC adapter using the pinned upstream OIP protobufs."""

from __future__ import annotations

import os
import stat
import threading
import time
import weakref
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

import grpc  # type: ignore[import-untyped]

from inferseal.configuration.target import GrpcTargetConfig
from inferseal.domain.errors import (
    ConfigurationError,
    GrpcStatusError,
    ProtocolError,
    TransportError,
    ValidationError,
)
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState
from inferseal.domain.tensors import (
    BinaryTensorPayload,
    TensorData,
    TensorMetadata,
    TensorPayload,
)
from inferseal.protocols._generated import open_inference_grpc_pb2 as pb2
from inferseal.protocols._generated import open_inference_grpc_pb2_grpc as pb2_grpc
from inferseal.protocols.kserve_v2_binary import (
    decode_binary_tensor,
    encode_binary_tensor,
)
from inferseal.protocols.kserve_v2_rest import (
    HealthProbe,
    InferenceResponse,
    ModelMetadata,
    ServerMetadata,
)

_MAX_AUTHORIZATION_BYTES = 8192
_MAX_PEM_FILE_BYTES = 1_048_576
_MAX_ELEMENTS = 10_000_000
_FAIL_STATUSES = frozenset(
    {"INVALID_ARGUMENT", "NOT_FOUND", "FAILED_PRECONDITION", "OUT_OF_RANGE"}
)


def _message_type(name: str) -> Any:
    """Resolve one generated protobuf message type without static codegen coupling."""
    return getattr(pb2, name)


_TYPED_CONTENT_FIELDS = {
    "BOOL": ("bool_contents", bool),
    "UINT8": ("uint_contents", int),
    "UINT16": ("uint_contents", int),
    "UINT32": ("uint_contents", int),
    "UINT64": ("uint64_contents", int),
    "INT8": ("int_contents", int),
    "INT16": ("int_contents", int),
    "INT32": ("int_contents", int),
    "INT64": ("int64_contents", int),
    "FP32": ("fp32_contents", float),
    "FP64": ("fp64_contents", float),
    "BYTES": ("bytes_contents", bytes),
}


def _flatten(value: object) -> tuple[object, ...]:
    if isinstance(value, tuple):
        return tuple(item for child in value for item in _flatten(child))
    return (value,)


def _shape_count(shape: tuple[int, ...]) -> int:
    count = 1
    for dimension in shape:
        if type(dimension) is not int or dimension < 0:
            raise ProtocolError("gRPC tensor shape must contain non-negative integers")
        count *= dimension
        if count > _MAX_ELEMENTS:
            raise ProtocolError("gRPC tensor exceeds the configured element limit")
    return count


def _read_pem_file(path_value: str | None, label: str) -> bytes | None:
    if path_value is None:
        return None
    path = Path(path_value)
    try:
        metadata = path.stat()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_size < 1
            or metadata.st_size > _MAX_PEM_FILE_BYTES
        ):
            raise ConfigurationError(
                f"Configured {label} file must be a regular file no larger than 1 MiB"
            )
        content = path.read_bytes()
    except ConfigurationError:
        raise
    except OSError as exc:
        raise ConfigurationError(f"Configured {label} file could not be read") from exc
    if not content or len(content) > _MAX_PEM_FILE_BYTES:
        raise ConfigurationError(
            f"Configured {label} file must contain 1 byte to 1 MiB"
        )
    return content


def _decode_status(code: grpc.StatusCode) -> GrpcStatusError:
    name = code.name if code is not None else "UNKNOWN"
    return GrpcStatusError(name, "FAIL" if name in _FAIL_STATUSES else "ERROR")


def _tensor_metadata(name: str, datatype: str, shape: object) -> TensorMetadata:
    if not name or not datatype:
        raise ProtocolError(
            "gRPC model metadata contains an empty tensor name or datatype"
        )
    try:
        normalized: tuple[int, ...] = tuple(cast(Iterable[int], shape))
        return TensorMetadata(name=name, datatype=datatype, shape=normalized)
    except (TypeError, ValidationError) as exc:
        raise ProtocolError(
            "gRPC model metadata contains an invalid tensor declaration"
        ) from exc


def _fill_typed_contents(contents: Any, tensor: TensorPayload) -> None:
    declaration = _TYPED_CONTENT_FIELDS.get(tensor.datatype)
    if declaration is None:
        raise ValidationError(f"gRPC typed contents do not support {tensor.datatype}")
    field_name, expected_type = declaration
    values = _flatten(tensor.data)
    if len(values) != _shape_count(tensor.shape):
        raise ValidationError("gRPC input tensor element count does not match shape")
    destination = getattr(contents, field_name)
    if tensor.datatype == "BYTES":
        values = tuple(
            value.encode("utf-8", errors="strict") if isinstance(value, str) else value
            for value in values
        )
    try:
        destination.extend(values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError(
            f"gRPC input tensor cannot be represented as {tensor.datatype}"
        ) from exc
    if expected_type is bytes and any(type(value) is not bytes for value in values):
        raise ValidationError("gRPC BYTES tensor values must be bytes")


def _decode_typed_contents(
    name: str, datatype: str, shape: tuple[int, ...], contents: Any
) -> TensorPayload:
    declaration = _TYPED_CONTENT_FIELDS.get(datatype)
    if declaration is None:
        raise ProtocolError(f"gRPC typed contents are unavailable for {datatype}")
    field_name, _expected_type = declaration
    expected_count = _shape_count(shape)
    field_counts = {
        field: len(getattr(contents, field))
        for field in (
            "bool_contents",
            "int_contents",
            "int64_contents",
            "uint_contents",
            "uint64_contents",
            "fp32_contents",
            "fp64_contents",
            "bytes_contents",
        )
    }
    non_empty = [field for field, count in field_counts.items() if count > 0]
    if expected_count == 0:
        if non_empty:
            raise ProtocolError(
                "gRPC output contents contain data for a zero-sized tensor"
            )
        values: tuple[object, ...] = ()
    else:
        if non_empty != [field_name] or field_counts[field_name] != expected_count:
            raise ProtocolError(
                "gRPC output typed contents do not match datatype and shape"
            )
        values = tuple(getattr(contents, field_name))
    tensor_type = BinaryTensorPayload if datatype == "BYTES" else TensorPayload
    try:
        return tensor_type(
            name=name,
            datatype=datatype,
            shape=shape,
            data=cast(TensorData, values),
        )
    except ValidationError as exc:
        raise ProtocolError(
            "gRPC output tensor values violate the declared datatype"
        ) from exc


class KServeV2GrpcClient:
    """Sequential gRPC client with TLS, deadlines, size bounds and no retries."""

    def __init__(
        self,
        target: GrpcTargetConfig,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        if not isinstance(target, GrpcTargetConfig):
            raise ValidationError("KServeV2GrpcClient requires a target.v3 gRPC config")
        self._target = target
        self._environment = os.environ if environ is None else environ
        parsed = urlsplit(target.base_url)
        if parsed.hostname is None or parsed.port is None:
            raise ConfigurationError(
                "gRPC target must include a host and explicit port"
            )
        options = (
            ("grpc.max_send_message_length", target.max_request_bytes),
            ("grpc.max_receive_message_length", target.max_response_bytes),
            ("grpc.enable_retries", 0),
        )
        if parsed.scheme == "https":
            root_certificates = _read_pem_file(target.ca_bundle, "CA bundle")
            certificate_chain = _read_pem_file(
                target.client_certificate, "client certificate"
            )
            private_key = _read_pem_file(target.client_key, "client private key")
            try:
                credentials = grpc.ssl_channel_credentials(
                    root_certificates=root_certificates,
                    private_key=private_key,
                    certificate_chain=certificate_chain,
                )
                self._channel = grpc.secure_channel(
                    parsed.netloc, credentials, options=options
                )
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(
                    "Configured gRPC TLS material is invalid"
                ) from exc
        else:
            if target.auth_env is not None:
                raise ConfigurationError("gRPC bearer authentication requires TLS")
            self._channel = grpc.insecure_channel(parsed.netloc, options=options)
        stub_type = cast(Callable[..., Any], pb2_grpc.GRPCInferenceServiceStub)
        self._stub: Any = stub_type(self._channel)
        self._lock = threading.Lock()
        self._finalizer = weakref.finalize(self, self._channel.close)
        try:
            grpc.channel_ready_future(self._channel).result(
                timeout=target.connect_timeout_seconds
            )
        except grpc.FutureTimeoutError as exc:
            self.close()
            raise TransportError(
                "gRPC channel did not become ready within the configured connect timeout"
            ) from exc
        except grpc.FutureCancelledError as exc:
            self.close()
            raise TransportError("gRPC channel readiness was cancelled") from exc

    def close(self) -> None:
        """Close the underlying channel; safe to call more than once."""
        if self._finalizer.alive:
            self._finalizer()

    def __enter__(self) -> KServeV2GrpcClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def _metadata(self) -> tuple[tuple[str, str], ...] | None:
        name = self._target.auth_env
        if name is None:
            return None
        value = self._environment.get(name)
        if not isinstance(value, str) or not value:
            raise ConfigurationError(
                f"Authorization environment variable {name!r} is not set"
            )
        try:
            encoded = value.encode("ascii", errors="strict")
        except UnicodeEncodeError as exc:
            raise ConfigurationError(
                "Authorization value must be printable ASCII"
            ) from exc
        if (
            len(encoded) > _MAX_AUTHORIZATION_BYTES
            or value != value.strip()
            or any(ord(char) < 32 or ord(char) > 126 for char in value)
        ):
            raise ConfigurationError(
                "Authorization environment value is invalid or too large"
            )
        return (("authorization", value),)

    def _call(
        self, operation: Callable[..., Any], request: Any, context: str
    ) -> tuple[Any, float]:
        try:
            request_size = len(request.SerializeToString(deterministic=True))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValidationError("gRPC request could not be serialized") from exc
        if request_size > self._target.max_request_bytes:
            raise ValidationError(
                "gRPC request exceeds the configured message-byte limit"
            )
        started = time.monotonic()
        try:
            with self._lock:
                response = operation(
                    request,
                    timeout=self._target.read_timeout_seconds,
                    metadata=self._metadata(),
                )
        except grpc.RpcError as exc:
            try:
                status = exc.code()
            except Exception:
                status = grpc.StatusCode.UNKNOWN
            raise _decode_status(status) from None
        except (grpc.FutureCancelledError, grpc.FutureTimeoutError) as exc:
            raise TransportError(f"gRPC {context} call did not complete") from exc
        elapsed = time.monotonic() - started
        try:
            response_size = len(response.SerializeToString(deterministic=True))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ProtocolError(
                f"gRPC {context} response could not be serialized"
            ) from exc
        if response_size > self._target.max_response_bytes:
            raise ProtocolError(
                f"gRPC {context} response exceeds the configured message-byte limit"
            )
        return response, elapsed

    def server_live(self) -> HealthProbe:
        response, elapsed = self._call(
            self._stub.ServerLive,
            _message_type("ServerLiveRequest")(),
            "server liveness",
        )
        state = CheckState.PASS if response.live else CheckState.FAIL
        return HealthProbe(
            state=state, status_code=None, elapsed_seconds=elapsed, source="grpc"
        )

    def server_ready(self) -> HealthProbe:
        response, elapsed = self._call(
            self._stub.ServerReady,
            _message_type("ServerReadyRequest")(),
            "server readiness",
        )
        state = CheckState.PASS if response.ready else CheckState.FAIL
        return HealthProbe(
            state=state, status_code=None, elapsed_seconds=elapsed, source="grpc"
        )

    def model_ready(self) -> HealthProbe:
        request = _message_type("ModelReadyRequest")(
            name=self._target.model_name,
            version=self._target.model_version or "",
        )
        response, elapsed = self._call(
            self._stub.ModelReady, request, "model readiness"
        )
        state = CheckState.PASS if response.ready else CheckState.FAIL
        return HealthProbe(
            state=state, status_code=None, elapsed_seconds=elapsed, source="grpc"
        )

    def server_metadata(self) -> ServerMetadata:
        response, elapsed = self._call(
            self._stub.ServerMetadata,
            _message_type("ServerMetadataRequest")(),
            "server metadata",
        )
        if not response.name or not response.version:
            raise ProtocolError("gRPC server metadata omitted name or version")
        extensions = tuple(response.extensions)
        if len(extensions) != len(set(extensions)) or any(
            not item for item in extensions
        ):
            raise ProtocolError(
                "gRPC server metadata extensions must be non-empty and unique"
            )
        return ServerMetadata(
            name=response.name,
            version=response.version,
            extensions=extensions,
            status_code=None,
            elapsed_seconds=elapsed,
        )

    def model_metadata(self) -> ModelMetadata:
        request = _message_type("ModelMetadataRequest")(
            name=self._target.model_name,
            version=self._target.model_version or "",
        )
        response, elapsed = self._call(
            self._stub.ModelMetadata, request, "model metadata"
        )
        if not response.name or response.name != self._target.model_name:
            raise ProtocolError(
                "gRPC model metadata name does not match the configured target"
            )
        if (
            self._target.model_version is not None
            and response.versions
            and self._target.model_version not in response.versions
        ):
            raise ProtocolError(
                "Configured model version is not listed in gRPC model metadata"
            )
        inputs = tuple(
            _tensor_metadata(item.name, item.datatype, item.shape)
            for item in response.inputs
        )
        outputs = tuple(
            _tensor_metadata(item.name, item.datatype, item.shape)
            for item in response.outputs
        )
        try:
            signature = ModelSignature(
                model_name=response.name,
                model_version=self._target.model_version,
                platform=response.platform or None,
                inputs=inputs,
                outputs=outputs,
            )
        except ValidationError as exc:
            raise ProtocolError(
                "gRPC model metadata violates the InferSeal model signature contract"
            ) from exc
        versions = tuple(response.versions) or None
        if versions is not None and len(versions) != len(set(versions)):
            raise ProtocolError("gRPC model metadata contains duplicate versions")
        return ModelMetadata(
            signature=signature,
            versions=versions,
            status_code=None,
            elapsed_seconds=elapsed,
        )

    def infer(
        self,
        inputs: tuple[TensorPayload, ...],
        *,
        request_id: str,
        requested_outputs: tuple[str, ...] | None = None,
    ) -> InferenceResponse:
        if not inputs:
            raise ValidationError("Inference requires at least one input tensor")
        if (
            not isinstance(request_id, str)
            or not request_id
            or request_id.strip() != request_id
        ):
            raise ValidationError("Inference request_id must be non-empty and trimmed")
        names = tuple(item.name for item in inputs)
        if len(names) != len(set(names)):
            raise ValidationError("gRPC inference input tensor names must be unique")
        if requested_outputs is not None and (
            not requested_outputs
            or len(requested_outputs) != len(set(requested_outputs))
        ):
            raise ValidationError("requested_outputs must be non-empty and unique")

        use_raw = any(item.datatype in {"FP16", "BF16"} for item in inputs)
        request = _message_type("ModelInferRequest")(
            model_name=self._target.model_name,
            model_version=self._target.model_version or "",
            id=request_id,
        )
        for tensor in inputs:
            item = request.inputs.add(
                name=tensor.name, datatype=tensor.datatype, shape=tensor.shape
            )
            if not use_raw:
                _fill_typed_contents(item.contents, tensor)
        if requested_outputs is not None:
            for name in requested_outputs:
                request.outputs.add(name=name)
        if use_raw:
            # Protocol-wide invariant: when raw_input_contents is set, no input may
            # carry typed contents. Every tensor gets one row-major segment.
            remaining = self._target.max_request_bytes
            segments: list[bytes] = []
            for tensor in inputs:
                segment = encode_binary_tensor(tensor, max_bytes=max(1, remaining))
                remaining -= len(segment)
                if remaining < 0:
                    raise ValidationError(
                        "gRPC raw input tensors exceed the configured request-byte limit"
                    )
                segments.append(segment)
            request.raw_input_contents.extend(segments)

        response, elapsed = self._call(
            self._stub.ModelInfer, request, "model inference"
        )
        if not response.model_name or response.model_name != self._target.model_name:
            raise ProtocolError(
                "gRPC inference response model_name does not match target"
            )
        if (
            response.model_version
            and self._target.model_version is not None
            and response.model_version != self._target.model_version
        ):
            raise ProtocolError(
                "gRPC inference response model_version does not match target"
            )
        if response.id != request_id:
            raise ProtocolError(
                "gRPC inference response id does not match the request id"
            )
        if not response.outputs:
            raise ProtocolError(
                "gRPC inference response must contain at least one output"
            )
        output_names = tuple(item.name for item in response.outputs)
        if any(not item for item in output_names) or len(output_names) != len(
            set(output_names)
        ):
            raise ProtocolError(
                "gRPC inference response output tensor names must be non-empty and unique"
            )

        outputs: list[TensorPayload] = []
        if response.raw_output_contents:
            for output in response.outputs:
                contents = output.contents
                if any(
                    len(getattr(contents, field))
                    for field in (
                        "bool_contents",
                        "int_contents",
                        "int64_contents",
                        "uint_contents",
                        "uint64_contents",
                        "fp32_contents",
                        "fp64_contents",
                        "bytes_contents",
                    )
                ):
                    raise ProtocolError(
                        "gRPC response cannot mix raw_output_contents and typed contents"
                    )
            if len(response.raw_output_contents) != len(response.outputs):
                raise ProtocolError(
                    "gRPC raw_output_contents count must match output tensor count"
                )
            for item, segment in zip(
                response.outputs, response.raw_output_contents, strict=True
            ):
                outputs.append(
                    decode_binary_tensor(
                        name=item.name,
                        datatype=item.datatype,
                        shape=tuple(item.shape),
                        segment=bytes(segment),
                        max_elements=_MAX_ELEMENTS,
                    )
                )
        else:
            for item in response.outputs:
                if item.datatype in {"FP16", "BF16"}:
                    raise ProtocolError(
                        f"gRPC {item.datatype} output must use raw_output_contents"
                    )
                outputs.append(
                    _decode_typed_contents(
                        item.name,
                        item.datatype,
                        tuple(item.shape),
                        item.contents,
                    )
                )
        return InferenceResponse(
            model_name=response.model_name,
            model_version=response.model_version or None,
            request_id=response.id or None,
            outputs=tuple(outputs),
            status_code=None,
            elapsed_seconds=elapsed,
        )
