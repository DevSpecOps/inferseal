"""KServe / Open Inference Protocol V2 REST metadata and health adapter."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from inferseal.configuration.target import BinaryTargetConfig, TargetConfig
from inferseal.domain.errors import HttpStatusError, ProtocolError, ValidationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState
from inferseal.domain.tensors import BinaryTensorPayload, TensorMetadata, TensorPayload
from inferseal.protocols.kserve_v2_binary import (
    decode_binary_tensor,
    encode_binary_tensor,
)
from inferseal.transport.http_client import HttpResponse, HttpTransport


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite number {value} is not permitted")


def _parse_json_object(response: HttpResponse, context: str) -> dict[str, Any]:
    if not response.body:
        raise ProtocolError(f"{context} endpoint returned an empty JSON body")
    content_type = (
        response.headers.get("content-type", "")
        .split(";", maxsplit=1)[0]
        .strip()
        .lower()
    )
    if (
        content_type
        and content_type != "application/json"
        and not content_type.endswith("+json")
    ):
        raise ProtocolError(f"{context} endpoint returned a non-JSON Content-Type")
    try:
        text = response.body.decode("utf-8", errors="strict")
        value = json.loads(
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
        raise ProtocolError(
            f"{context} endpoint returned invalid strict UTF-8 JSON"
        ) from exc
    if not isinstance(value, dict):
        raise ProtocolError(f"{context} endpoint response must be a JSON object")
    return value


def _required_string(value: object, field: str, context: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value.strip() != value
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
    ):
        raise ProtocolError(
            f"{context} metadata field {field!r} must be a non-empty string"
        )
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ProtocolError(
            f"{context} metadata field {field!r} contains invalid Unicode"
        ) from exc
    return value


def _required_string_list(value: object, field: str, context: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ProtocolError(f"{context} metadata field {field!r} must be an array")
    items = tuple(_required_string(item, field, context) for item in value)
    if len(items) != len(set(items)):
        raise ProtocolError(f"{context} metadata field {field!r} contains duplicates")
    return items


@dataclass(frozen=True, slots=True)
class ServerMetadata:
    """Protocol-defined server metadata; extension names remain inert strings."""

    name: str
    version: str
    extensions: tuple[str, ...]
    status_code: int | None
    elapsed_seconds: float

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "version": self.version,
            "extensions": list(self.extensions),
        }


@dataclass(frozen=True, slots=True)
class ModelMetadata:
    """Protocol model signature plus optional advertised model versions."""

    signature: ModelSignature
    versions: tuple[str, ...] | None
    status_code: int | None
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class HealthProbe:
    """Health state derived from the HTTP status and an optional JSON body."""

    state: CheckState
    status_code: int | None
    elapsed_seconds: float
    source: str


@dataclass(frozen=True, slots=True)
class InferenceResponse:
    """Validated JSON inference response with typed output tensors."""

    model_name: str | None
    model_version: str | None
    request_id: str | None
    outputs: tuple[TensorPayload, ...]
    status_code: int | None
    elapsed_seconds: float


def _parse_binary_response(
    response: HttpResponse,
    *,
    expected_model_name: str,
    expected_model_version: str | None,
    expected_request_id: str,
) -> InferenceResponse:
    """Split and validate one strict KServe JSON-header + binary-segment response."""
    content_type = response.headers.get("content-type")
    if (
        not isinstance(content_type, str)
        or content_type.split(";", 1)[0].strip().lower() != "application/octet-stream"
    ):
        raise ProtocolError(
            "Binary inference response Content-Type must be application/octet-stream"
        )
    content_length = response.headers.get("content-length")
    if (
        not isinstance(content_length, str)
        or not content_length.isascii()
        or not content_length.isdecimal()
        or len(content_length) > 20
        or int(content_length) != len(response.body)
    ):
        raise ProtocolError(
            "Binary inference response Content-Length does not match the body"
        )
    raw_header_length = response.headers.get("inference-header-content-length")
    if (
        not isinstance(raw_header_length, str)
        or not raw_header_length.isascii()
        or not raw_header_length.isdecimal()
        or len(raw_header_length) > 20
    ):
        raise ProtocolError(
            "Binary inference response is missing a valid Inference-Header-Content-Length"
        )
    header_length = int(raw_header_length)
    if header_length <= 0 or header_length > len(response.body):
        raise ProtocolError(
            "Binary inference response header length is outside the body"
        )
    header_bytes = response.body[:header_length]
    binary_bytes = response.body[header_length:]
    try:
        value = json.loads(
            header_bytes.decode("utf-8", errors="strict"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        RecursionError,
    ) as exc:
        raise ProtocolError(
            "Binary inference response header is not strict UTF-8 JSON"
        ) from exc
    if not isinstance(value, dict):
        raise ProtocolError("Binary inference response header must be a JSON object")
    allowed_fields = {"id", "model_name", "model_version", "parameters", "outputs"}
    unknown = value.keys() - allowed_fields
    if unknown:
        raise ProtocolError(
            "Binary inference response has unknown fields: "
            + ", ".join(sorted(unknown))
        )
    if "parameters" in value and not isinstance(value["parameters"], dict):
        raise ProtocolError("Binary inference response parameters must be an object")
    model_name = _required_string(
        value.get("model_name"), "model_name", "binary inference"
    )
    if model_name != expected_model_name:
        raise ProtocolError(
            "Binary inference response model_name does not match target"
        )
    model_version: str | None = None
    if "model_version" in value:
        model_version = _required_string(
            value["model_version"], "model_version", "binary inference"
        )
        if (
            expected_model_version is not None
            and model_version != expected_model_version
        ):
            raise ProtocolError(
                "Binary inference response model_version does not match target"
            )
    response_id = _required_string(value.get("id"), "id", "binary inference")
    if response_id != expected_request_id:
        raise ProtocolError("Binary inference response id does not match request id")
    raw_outputs = value.get("outputs")
    if not isinstance(raw_outputs, list) or not raw_outputs:
        raise ProtocolError(
            "Binary inference response outputs must be a non-empty array"
        )

    outputs: list[TensorPayload] = []
    offset = 0
    for index, raw_output in enumerate(raw_outputs):
        if not isinstance(raw_output, dict):
            raise ProtocolError(
                f"Binary inference output {index} must be a JSON object"
            )
        allowed_output_fields = {"name", "shape", "datatype", "data", "parameters"}
        unknown_output_fields = raw_output.keys() - allowed_output_fields
        if unknown_output_fields:
            raise ProtocolError(
                f"Binary inference output {index} has unknown fields: "
                + ", ".join(sorted(unknown_output_fields))
            )
        name = _required_string(
            raw_output.get("name"), "name", "binary inference output"
        )
        datatype = _required_string(
            raw_output.get("datatype"), "datatype", "binary inference output"
        )
        if datatype == "BF16":
            raise ProtocolError(
                "KServe V2 REST binary transport does not support BF16; use the gRPC raw-content transport"
            )
        raw_shape = raw_output.get("shape")
        if not isinstance(raw_shape, list) or any(
            type(dimension) is not int or dimension < 0 for dimension in raw_shape
        ):
            raise ProtocolError(
                f"Binary inference output {index} shape must contain non-negative integers"
            )
        shape = tuple(raw_shape)
        parameters = raw_output.get("parameters", {})
        if not isinstance(parameters, dict):
            raise ProtocolError(
                f"Binary inference output {index} parameters must be an object"
            )
        if "binary_data_size" in parameters:
            if "data" in raw_output:
                raise ProtocolError(
                    f"Binary inference output {index} cannot contain both data and binary_data_size"
                )
            size = parameters["binary_data_size"]
            if type(size) is not int or size < 0:
                raise ProtocolError(
                    f"Binary inference output {index} binary_data_size must be a non-negative integer"
                )
            if size > len(binary_bytes) - offset:
                raise ProtocolError(
                    f"Binary inference output {index} segment is truncated"
                )
            segment = binary_bytes[offset : offset + size]
            offset += size
            outputs.append(
                decode_binary_tensor(
                    name=name,
                    datatype=datatype,
                    shape=shape,
                    segment=segment,
                )
            )
        else:
            if "data" not in raw_output:
                raise ProtocolError(
                    f"Binary inference output {index} requires data or binary_data_size"
                )
            if datatype == "FP16":
                raise ProtocolError(
                    f"Binary inference output {index} FP16 data must use binary_data_size"
                )
            try:
                outputs.append(
                    BinaryTensorPayload(
                        name=name,
                        datatype=datatype,
                        shape=shape,
                        data=raw_output["data"],
                    )
                )
            except ValidationError as exc:
                raise ProtocolError(
                    f"Binary inference output {index} JSON tensor is invalid"
                ) from exc

    if offset != len(binary_bytes):
        raise ProtocolError(
            "Binary inference response contains unclaimed trailing bytes"
        )
    names = tuple(item.name for item in outputs)
    if len(names) != len(set(names)):
        raise ProtocolError(
            "Binary inference response contains duplicate output tensor names"
        )
    return InferenceResponse(
        model_name=model_name,
        model_version=model_version,
        request_id=response_id,
        outputs=tuple(outputs),
        status_code=response.status_code,
        elapsed_seconds=response.elapsed_seconds,
    )


class KServeV2RestClient:
    """Read KServe V2 metadata and issue explicit, single-attempt inference calls."""

    def __init__(self, target: TargetConfig, transport: HttpTransport) -> None:
        self._target = target
        self._transport = transport

    def server_live(self) -> HealthProbe:
        return self._health_probe(
            "/v2/health/live",
            context="server liveness",
            json_fields=("live",),
        )

    def server_ready(self) -> HealthProbe:
        return self._health_probe(
            "/v2/health/ready",
            context="server readiness",
            json_fields=("ready", "live"),
        )

    def model_ready(self) -> HealthProbe:
        path = f"{self._model_path()}/ready"
        return self._health_probe(
            path,
            context="model readiness",
            json_fields=("ready",),
            expected_model_name=self._target.model_name,
        )

    def server_metadata(self) -> ServerMetadata:
        response = self._transport.get("/v2")
        self._require_success(response, "server metadata")
        value = _parse_json_object(response, "server metadata")
        name = _required_string(value.get("name"), "name", "server")
        version = _required_string(value.get("version"), "version", "server")
        extensions = _required_string_list(
            value.get("extensions"), "extensions", "server"
        )
        return ServerMetadata(
            name=name,
            version=version,
            extensions=extensions,
            status_code=response.status_code,
            elapsed_seconds=response.elapsed_seconds,
        )

    def model_metadata(self) -> ModelMetadata:
        response = self._transport.get(self._model_path())
        self._require_success(response, "model metadata")
        value = _parse_json_object(response, "model metadata")
        context = "model"
        name = _required_string(value.get("name"), "name", context)
        if name != self._target.model_name:
            raise ProtocolError(
                "Model metadata name does not match the configured target model"
            )
        platform = _required_string(value.get("platform"), "platform", context)
        raw_inputs = value.get("inputs")
        raw_outputs = value.get("outputs")
        if not isinstance(raw_inputs, list) or not raw_inputs:
            raise ProtocolError(
                "Model metadata field 'inputs' must be a non-empty array"
            )
        if not isinstance(raw_outputs, list) or not raw_outputs:
            raise ProtocolError(
                "Model metadata field 'outputs' must be a non-empty array"
            )
        inputs = tuple(self._tensor_metadata(item, "input") for item in raw_inputs)
        outputs = tuple(self._tensor_metadata(item, "output") for item in raw_outputs)
        raw_versions = value.get("versions")
        if "versions" in value and raw_versions is None:
            raise ProtocolError(
                "Model metadata field 'versions' must be omitted rather than null"
            )
        versions = (
            None
            if "versions" not in value
            else _required_string_list(raw_versions, "versions", context)
        )
        if self._target.model_version is not None and versions is not None:
            if self._target.model_version not in versions:
                raise ProtocolError(
                    "Configured model version is not listed in model metadata"
                )
        try:
            signature = ModelSignature(
                model_name=name,
                model_version=self._target.model_version,
                platform=platform,
                inputs=inputs,
                outputs=outputs,
            )
        except ValidationError as exc:
            raise ProtocolError(
                "Model metadata violates the InferSeal model signature contract"
            ) from exc
        return ModelMetadata(
            signature=signature,
            versions=versions,
            status_code=response.status_code,
            elapsed_seconds=response.elapsed_seconds,
        )

    def infer(
        self,
        inputs: tuple[TensorPayload, ...],
        *,
        request_id: str,
        requested_outputs: tuple[str, ...] | None = None,
    ) -> InferenceResponse:
        """Execute one V2 JSON inference request; this method never retries."""
        if not inputs:
            raise ValidationError("Inference requires at least one input tensor")
        if not request_id or request_id.strip() != request_id:
            raise ValidationError("Inference request_id must be non-empty and trimmed")
        if isinstance(self._target, BinaryTargetConfig):
            binary_inputs: list[dict[str, object]] = []
            segments: list[bytes] = []
            remaining = self._target.max_request_bytes
            for tensor in inputs:
                if tensor.datatype == "BF16":
                    raise ValidationError(
                        "KServe V2 REST binary transport does not support BF16; use the gRPC raw-content transport"
                    )
                segment = encode_binary_tensor(tensor, max_bytes=remaining)
                remaining -= len(segment)
                if remaining < 0:
                    raise ValidationError(
                        "Binary inference request exceeds target byte limit"
                    )
                binary_inputs.append(
                    {
                        "name": tensor.name,
                        "shape": list(tensor.shape),
                        "datatype": tensor.datatype,
                        "parameters": {"binary_data_size": len(segment)},
                    }
                )
                segments.append(segment)
            request: dict[str, object] = {
                "id": request_id,
                "inputs": binary_inputs,
                "parameters": {"binary_data_output": True},
            }
            if requested_outputs is not None:
                if not requested_outputs or len(requested_outputs) != len(
                    set(requested_outputs)
                ):
                    raise ValidationError(
                        "requested_outputs must be non-empty and unique"
                    )
                request["outputs"] = [{"name": name} for name in requested_outputs]
            header = json.dumps(
                request,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8", errors="strict")
            response = self._transport.post_binary(
                f"{self._model_path()}/infer", header, tuple(segments)
            )
            self._require_success(response, "model inference")
            return _parse_binary_response(
                response,
                expected_model_name=self._target.model_name,
                expected_model_version=self._target.model_version,
                expected_request_id=request_id,
            )

        if any(isinstance(item, BinaryTensorPayload) for item in inputs):
            raise ValidationError(
                "BinaryTensorPayload requires an explicit target.v2 binary transport; "
                "JSON target.v1 never falls back to base64 JSON"
            )
        json_request: dict[str, object] = {
            "id": request_id,
            "inputs": [item.to_dict() for item in inputs],
        }
        if requested_outputs is not None:
            if not requested_outputs or len(requested_outputs) != len(
                set(requested_outputs)
            ):
                raise ValidationError("requested_outputs must be non-empty and unique")
            json_request["outputs"] = [{"name": name} for name in requested_outputs]

        response = self._transport.post_json(
            f"{self._model_path()}/infer", json_request
        )
        self._require_success(response, "model inference")
        value = _parse_json_object(response, "model inference")
        allowed_response_fields = {
            "id",
            "model_name",
            "model_version",
            "parameters",
            "outputs",
        }
        unknown_response_fields = value.keys() - allowed_response_fields
        if unknown_response_fields:
            raise ProtocolError(
                "Inference response has unknown fields: "
                + ", ".join(sorted(unknown_response_fields))
            )
        if "parameters" in value and not isinstance(value["parameters"], dict):
            raise ProtocolError("Inference response parameters must be an object")
        model_name = _required_string(
            value.get("model_name"), "model_name", "inference"
        )
        if model_name != self._target.model_name:
            raise ProtocolError("Inference response model_name does not match target")
        model_version: str | None = None
        if "model_version" in value:
            model_version = _required_string(
                value["model_version"], "model_version", "inference"
            )
            if (
                self._target.model_version is not None
                and model_version != self._target.model_version
            ):
                raise ProtocolError(
                    "Inference response model_version does not match target"
                )
        response_id = _required_string(value.get("id"), "id", "inference")
        if response_id != request_id:
            raise ProtocolError("Inference response id does not match the request id")
        raw_outputs = value.get("outputs")
        if not isinstance(raw_outputs, list) or not raw_outputs:
            raise ProtocolError("Inference response outputs must be a non-empty array")
        outputs: list[TensorPayload] = []
        for index, raw_output in enumerate(raw_outputs):
            if not isinstance(raw_output, dict):
                raise ProtocolError(f"Inference output {index} must be a JSON object")
            allowed = {"name", "shape", "datatype", "data", "parameters"}
            unknown = raw_output.keys() - allowed
            if unknown:
                raise ProtocolError(
                    f"Inference output {index} has unknown fields: {', '.join(sorted(unknown))}"
                )
            if "parameters" in raw_output and not isinstance(
                raw_output["parameters"], dict
            ):
                raise ProtocolError(
                    f"Inference output {index} parameters must be an object"
                )
            name = _required_string(raw_output.get("name"), "name", "inference output")
            datatype = _required_string(
                raw_output.get("datatype"), "datatype", "inference output"
            )
            shape = raw_output.get("shape")
            if not isinstance(shape, list) or any(
                type(dim) is not int or dim < 0 for dim in shape
            ):
                raise ProtocolError(
                    f"Inference output {index} shape must be non-negative integers"
                )
            if "data" not in raw_output:
                raise ProtocolError(f"Inference output {index} is missing data")
            try:
                outputs.append(
                    TensorPayload(
                        name=name,
                        datatype=datatype,
                        shape=tuple(shape),
                        data=raw_output["data"],
                    )
                )
            except ValidationError as exc:
                raise ProtocolError(
                    f"Inference output {index} tensor is invalid"
                ) from exc
        names = tuple(item.name for item in outputs)
        if len(names) != len(set(names)):
            raise ProtocolError(
                "Inference response contains duplicate output tensor names"
            )
        return InferenceResponse(
            model_name=model_name,
            model_version=model_version,
            request_id=response_id,
            outputs=tuple(outputs),
            status_code=response.status_code,
            elapsed_seconds=response.elapsed_seconds,
        )

    def _model_path(self) -> str:
        model_name = quote(self._target.model_name, safe="")
        path = f"/v2/models/{model_name}"
        if self._target.model_version is not None:
            model_version = quote(self._target.model_version, safe="")
            path = f"{path}/versions/{model_version}"
        return path

    @staticmethod
    def _tensor_metadata(value: object, direction: str) -> TensorMetadata:
        if not isinstance(value, dict):
            raise ProtocolError(
                f"Model {direction} tensor metadata must be a JSON object"
            )
        name = _required_string(value.get("name"), "name", f"{direction} tensor")
        datatype = _required_string(
            value.get("datatype"), "datatype", f"{direction} tensor"
        )
        raw_shape = value.get("shape")
        if not isinstance(raw_shape, list) or len(raw_shape) > 64:
            raise ProtocolError(
                f"Model {direction} tensor shape must be an integer array of rank <= 64"
            )
        if any(type(dimension) is not int for dimension in raw_shape):
            raise ProtocolError(
                f"Model {direction} tensor shape dimensions must be integers"
            )
        if any(dimension < -1 for dimension in raw_shape):
            raise ProtocolError(
                f"Model {direction} tensor shape dimensions must be >= -1"
            )
        return TensorMetadata(name=name, datatype=datatype, shape=tuple(raw_shape))

    @staticmethod
    def _require_success(response: HttpResponse, context: str) -> None:
        if response.status_code != 200:
            raise HttpStatusError(response.status_code, f"KServe {context}")

    def _health_probe(
        self,
        path: str,
        *,
        context: str,
        json_fields: tuple[str, ...],
        expected_model_name: str | None = None,
    ) -> HealthProbe:
        response = self._transport.get(path)
        if response.status_code == 200:
            status_state = CheckState.PASS
        elif 400 <= response.status_code < 500:
            status_state = CheckState.FAIL
        elif 500 <= response.status_code < 600:
            return HealthProbe(
                state=CheckState.ERROR,
                status_code=response.status_code,
                elapsed_seconds=response.elapsed_seconds,
                source="http_status",
            )
        else:
            raise ProtocolError(
                f"KServe {context} endpoint returned unexpected HTTP status {response.status_code}"
            )

        if not response.body:
            return HealthProbe(
                state=status_state,
                status_code=response.status_code,
                elapsed_seconds=response.elapsed_seconds,
                source="http_status",
            )
        if status_state is CheckState.FAIL:
            return HealthProbe(
                state=CheckState.FAIL,
                status_code=response.status_code,
                elapsed_seconds=response.elapsed_seconds,
                source="http_status",
            )

        value = _parse_json_object(response, context)
        if expected_model_name is not None:
            response_name = _required_string(value.get("name"), "name", context)
            if response_name != expected_model_name:
                raise ProtocolError(
                    "Model readiness response name does not match the configured model"
                )

        present_fields = [field for field in json_fields if field in value]
        if not present_fields:
            fields = " or ".join(repr(field) for field in json_fields)
            raise ProtocolError(
                f"KServe {context} response is missing boolean field {fields}"
            )
        values: list[bool] = []
        for field in present_fields:
            field_value = value[field]
            if type(field_value) is not bool:
                raise ProtocolError(
                    f"KServe {context} response field {field!r} must be boolean"
                )
            values.append(field_value)
        if len(set(values)) > 1:
            raise ProtocolError(
                "KServe server readiness response has conflicting ready/live fields"
            )
        state = CheckState.PASS if values[0] else CheckState.FAIL
        return HealthProbe(
            state=state,
            status_code=response.status_code,
            elapsed_seconds=response.elapsed_seconds,
            source="json_body",
        )
