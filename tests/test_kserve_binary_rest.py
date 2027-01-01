"""HTTP-level KServe REST binary framing and response validation tests."""

from __future__ import annotations

import json
import struct
import unittest
from typing import Any

from inferseal.configuration.target import BinaryTargetConfig
from inferseal.domain.errors import ConfigurationError, ProtocolError, ValidationError
from inferseal.domain.tensors import BinaryTensorPayload
from inferseal.protocols.kserve_v2_rest import (
    KServeV2RestClient,
    _parse_binary_response,
)
from inferseal.transport.http_client import HttpResponse, HttpTransport
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)


def _target(url: str, *, max_request_bytes: int = 1024 * 1024) -> BinaryTargetConfig:
    return BinaryTargetConfig(
        base_url=url,
        model_name="demo-model",
        max_request_bytes=max_request_bytes,
    )


def _header(doc: dict[str, Any]) -> tuple[bytes, dict[str, object]]:
    value = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return value, {"Inference-Header-Content-Length": str(len(value))}


def _response(doc: dict[str, Any], segments: tuple[bytes, ...] = ()) -> FixtureResponse:
    header, headers = _header(doc)
    return FixtureResponse(
        body=header + b"".join(segments),
        headers={**headers, "Content-Type": "application/octet-stream"},
    )


def _read_request(request: RecordedRequest) -> tuple[dict[str, Any], bytes]:
    raw_length = request.headers.get(
        "Inference-Header-Content-Length"
    ) or request.headers.get("inference-header-content-length")
    if raw_length is None:
        raise AssertionError("binary request framing header was not sent")
    header_length = int(raw_length)
    header = json.loads(request.body[:header_length].decode("utf-8"))
    return header, request.body[header_length:]


class BinaryRestRequestTests(unittest.TestCase):
    def test_request_sends_exact_json_prefix_and_binary_segments(self) -> None:
        captured: list[RecordedRequest] = []

        def reply(request: RecordedRequest) -> FixtureResponse:
            captured.append(request)
            document, binary = _read_request(request)
            self.assertEqual(document["parameters"]["binary_data_output"], True)
            self.assertEqual(document["inputs"][0]["parameters"]["binary_data_size"], 4)
            self.assertNotIn("data", document["inputs"][0])
            self.assertEqual(binary, struct.pack("<ee", 1.5, -2.0))
            return expected_response.body

        expected_response = _response(
            {
                "id": "request-1",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "out",
                        "datatype": "FP16",
                        "shape": [2],
                        "parameters": {"binary_data_size": 4},
                    }
                ],
            },
            (struct.pack("<ee", 1.5, -2.0),),
        )
        routes = {
            ("POST", "/v2/models/demo-model/infer"): FixtureResponse(
                body=reply, headers=expected_response.headers
            )
        }
        with LocalKServeFixture(routes) as server:
            client = KServeV2RestClient(
                _target(server.base_url), HttpTransport(_target(server.base_url))
            )
            result = client.infer(
                (BinaryTensorPayload("input", "FP16", (2,), [1.5, -2.0]),),
                request_id="request-1",
            )
            request = captured[0]

        self.assertEqual(result.request_id, "request-1")
        self.assertEqual(result.outputs[0].datatype, "FP16")
        self.assertEqual(result.outputs[0].data, (1.5, -2.0))
        content_type = request.headers.get("Content-Type") or request.headers.get(
            "content-type"
        )
        accept = request.headers.get("Accept") or request.headers.get("accept")
        self.assertEqual(content_type, "application/octet-stream")
        self.assertIn("application/octet-stream", accept or "")
        self.assertEqual(
            request.headers.get("Content-Length")
            or request.headers.get("content-length"),
            str(len(request.body)),
        )

    def test_rest_binary_rejects_bf16_input_before_network_request(self) -> None:
        captured: list[RecordedRequest] = []

        def reply(request: RecordedRequest) -> FixtureResponse:
            captured.append(request)
            return FixtureResponse(body=b"should not be called")

        routes = {("POST", "/v2/models/demo-model/infer"): FixtureResponse(body=reply)}
        with LocalKServeFixture(routes) as server:
            target = _target(server.base_url)
            client = KServeV2RestClient(target, HttpTransport(target))
            with self.assertRaisesRegex(ValidationError, "does not support BF16"):
                client.infer(
                    (BinaryTensorPayload("bf", "BF16", (1,), (1.0,)),),
                    request_id="rest-bf16-input",
                )
        self.assertEqual(captured, [])

    def test_rest_binary_rejects_bf16_output(self) -> None:
        segment = bytes.fromhex("803f")
        response = _response(
            {
                "id": "rest-bf16-output",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "bf",
                        "datatype": "BF16",
                        "shape": [1],
                        "parameters": {"binary_data_size": len(segment)},
                    }
                ],
            },
            (segment,),
        )
        from inferseal.transport.http_client import HttpResponse

        http_response = HttpResponse(
            status_code=200,
            url_path="/v2/models/demo-model/infer",
            headers={
                **response.headers,
                "content-type": "application/octet-stream",
                "content-length": str(len(response.body)),
                "inference-header-content-length": response.headers[
                    "Inference-Header-Content-Length"
                ],
            },
            body=response.body,
            elapsed_seconds=0.001,
        )
        from inferseal.protocols.kserve_v2_rest import _parse_binary_response

        with self.assertRaisesRegex(ProtocolError, "does not support BF16"):
            _parse_binary_response(
                http_response,
                expected_model_name="demo-model",
                expected_model_version=None,
                expected_request_id="rest-bf16-output",
            )

    def test_parser_accepts_mixed_binary_and_json_outputs(self) -> None:
        header, _ = _header(
            {
                "id": "mix",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "binary-out",
                        "datatype": "FP32",
                        "shape": [2],
                        "parameters": {"binary_data_size": 8},
                    },
                    {
                        "name": "json-out",
                        "datatype": "INT32",
                        "shape": [2],
                        "data": [4, 5],
                    },
                ],
            }
        )
        binary = struct.pack("<ff", 0.5, 1.25)
        body = header + binary
        response = HttpResponse(
            status_code=200,
            headers={
                "content-type": "application/octet-stream",
                "content-length": str(len(body)),
                "inference-header-content-length": str(len(header)),
            },
            body=body,
            elapsed_seconds=0.01,
            url_path="/v2/models/demo-model/infer",
        )
        result = _parse_binary_response(
            response,
            expected_model_name="demo-model",
            expected_model_version=None,
            expected_request_id="mix",
        )
        self.assertEqual(result.outputs[0].data, (0.5, 1.25))
        self.assertEqual(result.outputs[1].data, (4, 5))

    def test_parser_rejects_missing_binary_http_headers(self) -> None:
        header, _ = _header(
            {
                "id": "missing-http-header",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "out",
                        "datatype": "FP32",
                        "shape": [1],
                        "parameters": {"binary_data_size": 4},
                    }
                ],
            }
        )
        body = header + struct.pack("<f", 1.0)
        for headers in (
            {
                "content-length": str(len(body)),
                "inference-header-content-length": str(len(header)),
            },
            {
                "content-type": "application/octet-stream",
                "inference-header-content-length": str(len(header)),
            },
        ):
            with self.subTest(headers=tuple(sorted(headers))):
                response = HttpResponse(
                    status_code=200,
                    headers=headers,
                    body=body,
                    elapsed_seconds=0.01,
                    url_path="/v2/models/demo-model/infer",
                )
                with self.assertRaises(ProtocolError):
                    _parse_binary_response(
                        response,
                        expected_model_name="demo-model",
                        expected_model_version=None,
                        expected_request_id="missing-http-header",
                    )

    def test_binary_bytes_output_decodes_length_prefixed_values(self) -> None:
        segment = b"\x02\x00\x00\x00\xff\x00\x00\x00\x00\x00"

        def reply(request: RecordedRequest) -> FixtureResponse:
            document, _ = _read_request(request)
            return expected_response.body

        expected_response = _response(
            {
                "id": "bytes",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "raw",
                        "datatype": "BYTES",
                        "shape": [2],
                        "parameters": {"binary_data_size": len(segment)},
                    }
                ],
            },
            (segment,),
        )
        routes = {
            ("POST", "/v2/models/demo-model/infer"): FixtureResponse(
                body=reply, headers=expected_response.headers
            )
        }
        with LocalKServeFixture(routes) as server:
            result = KServeV2RestClient(
                _target(server.base_url), HttpTransport(_target(server.base_url))
            ).infer(
                (BinaryTensorPayload("input", "BYTES", (1,), [b"in"]),),
                request_id="bytes",
            )
        self.assertEqual(result.outputs[0].data, (b"\xff\x00", b""))

    def test_rejects_missing_header_length_and_truncated_or_extra_segments(
        self,
    ) -> None:
        for response, description in (
            (
                FixtureResponse(
                    body=json.dumps(
                        {"id": "bad", "model_name": "demo-model", "outputs": []}
                    ).encode()
                ),
                "missing header length",
            ),
            (
                _response(
                    {
                        "id": "bad",
                        "model_name": "demo-model",
                        "outputs": [
                            {
                                "name": "out",
                                "datatype": "FP32",
                                "shape": [1],
                                "parameters": {"binary_data_size": 4},
                            }
                        ],
                    },
                    (b"\x00\x00",),
                ),
                "truncated segment",
            ),
            (
                _response(
                    {
                        "id": "bad",
                        "model_name": "demo-model",
                        "outputs": [
                            {
                                "name": "out",
                                "datatype": "FP32",
                                "shape": [1],
                                "parameters": {"binary_data_size": 4},
                            }
                        ],
                    },
                    (b"\x00\x00\x00\x00extra",),
                ),
                "trailing bytes",
            ),
        ):
            with self.subTest(description=description):
                routes = {("POST", "/v2/models/demo-model/infer"): response}
                with LocalKServeFixture(routes) as server:
                    client = KServeV2RestClient(
                        _target(server.base_url),
                        HttpTransport(_target(server.base_url)),
                    )
                    with self.assertRaises(ProtocolError):
                        client.infer(
                            (BinaryTensorPayload("input", "FP32", (1,), [1.0]),),
                            request_id="bad",
                        )

    def test_rejects_fp16_output_encoded_as_json(self) -> None:
        response = _response(
            {
                "id": "fp16-json",
                "model_name": "demo-model",
                "outputs": [
                    {
                        "name": "out",
                        "datatype": "FP16",
                        "shape": [1],
                        "data": [1.5],
                    }
                ],
            }
        )
        routes = {("POST", "/v2/models/demo-model/infer"): response}
        with LocalKServeFixture(routes) as server:
            client = KServeV2RestClient(
                _target(server.base_url), HttpTransport(_target(server.base_url))
            )
            with self.assertRaisesRegex(
                ProtocolError, "FP16 data must use binary_data_size"
            ):
                client.infer(
                    (BinaryTensorPayload("input", "FP32", (1,), [1.0]),),
                    request_id="fp16-json",
                )

    def test_request_byte_limit_counts_header_and_all_segments(self) -> None:
        captured: list[RecordedRequest] = []

        def reply(request: RecordedRequest) -> FixtureResponse:
            captured.append(request)
            document, _ = _read_request(request)
            return _response(
                {
                    "id": document["id"],
                    "model_name": "demo-model",
                    "outputs": [
                        {
                            "name": "out",
                            "datatype": "FP32",
                            "shape": [1],
                            "parameters": {"binary_data_size": 4},
                        }
                    ],
                },
                (struct.pack("<f", 1.0),),
            )

        routes = {("POST", "/v2/models/demo-model/infer"): FixtureResponse(body=reply)}
        with LocalKServeFixture(routes) as server:
            client = KServeV2RestClient(
                _target(server.base_url, max_request_bytes=16),
                HttpTransport(_target(server.base_url, max_request_bytes=16)),
            )
            with self.assertRaises(ConfigurationError):
                client.infer(
                    (BinaryTensorPayload("input", "FP32", (2,), [1.0, 2.0]),),
                    request_id="too-large",
                )
        self.assertEqual(captured, [])

    def test_json_target_never_silently_switches_to_binary_content_type(self) -> None:
        captured: list[RecordedRequest] = []

        def reply(request: RecordedRequest) -> FixtureResponse:
            captured.append(request)
            return FixtureResponse(body=b"{}")

        routes = {("POST", "/v2/models/demo-model/infer"): FixtureResponse(body=reply)}
        from inferseal.configuration.target import TargetConfig

        with LocalKServeFixture(routes) as server:
            # The JSON client does not accept a BinaryTensorPayload as a v1 value;
            # its original request format remains application/json.
            target = TargetConfig(base_url=server.base_url, model_name="demo-model")
            client = KServeV2RestClient(target, HttpTransport(target))
            with self.assertRaises(ValidationError):
                client.infer(
                    (BinaryTensorPayload("input", "FP32", (1,), [1.0]),),
                    request_id="json",
                )
        self.assertEqual(captured, [])


if __name__ == "__main__":
    unittest.main()
