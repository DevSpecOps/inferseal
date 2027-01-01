"""Local OIP gRPC wire tests using an independently implemented test server."""

# ruff: noqa: E402

from __future__ import annotations

import concurrent.futures
import json
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import pytest

grpc = pytest.importorskip("grpc")

from inferseal.application.benchmarking import run_benchmark
from inferseal.application.comparison import compare_suite
from inferseal.application.contract_lock import build_contract_lock
from inferseal.application.discovery import GrpcDiscoveryCheck, discover_target
from inferseal.application.golden_testing import run_golden_suite
from inferseal.application.parity import compare_capsule_matrix
from inferseal.application.replay import replay_capsule
from inferseal.configuration.target import GrpcTargetConfig
from inferseal.domain.errors import GrpcStatusError, ProtocolError, ValidationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import BinaryTensorPayload, TensorMetadata, TensorPayload
from inferseal.domain.test_cases import TestCase as InferenceTestCase
from inferseal.evidence.capsule import export_capsule, load_capsule
from inferseal.protocols._generated import open_inference_grpc_pb2 as pb2
from inferseal.protocols._generated import open_inference_grpc_pb2_grpc as pb2_grpc
from inferseal.protocols.kserve_v2_grpc import KServeV2GrpcClient
from tests.schema_assertions import assert_schema_valid


class OIPTestServicer(pb2_grpc.GRPCInferenceServiceServicer):
    """Independent unary service implementation backed only by protobuf types."""

    def __init__(self) -> None:
        self.calls = 0
        self.errors: dict[str, object] = {}
        self.delay_seconds = 0.0
        self.raw_requests: list[tuple[bytes, ...]] = []
        self.typed_request_count = 0
        self.mix_output_contents = False
        self.authorization_values: list[str] = []
        self.response_padding_bytes = 0

    def _record_authorization(self, context: object) -> None:
        for item in context.invocation_metadata():
            if item.key.lower() == "authorization":
                self.authorization_values.append(item.value)

    def _abort(self, method: str, context: object) -> None:
        self._record_authorization(context)
        code = self.errors.get(method)
        if code is not None:
            context.abort(code, "fixture detail must never escape")

    def ServerLive(self, request: object, context: object) -> pb2.ServerLiveResponse:
        self._abort("ServerLive", context)
        return pb2.ServerLiveResponse(live=True)

    def ServerReady(self, request: object, context: object) -> pb2.ServerReadyResponse:
        self._abort("ServerReady", context)
        return pb2.ServerReadyResponse(ready=True)

    def ModelReady(
        self, request: pb2.ModelReadyRequest, context: object
    ) -> pb2.ModelReadyResponse:
        self._abort("ModelReady", context)
        return pb2.ModelReadyResponse(ready=request.name == "demo-model")

    def ServerMetadata(
        self, request: object, context: object
    ) -> pb2.ServerMetadataResponse:
        self._abort("ServerMetadata", context)
        return pb2.ServerMetadataResponse(
            name="independent-oip-fixture",
            version="1.0",
            extensions=["parameters", "binary_tensor_data"],
        )

    def ModelMetadata(
        self, request: pb2.ModelMetadataRequest, context: object
    ) -> pb2.ModelMetadataResponse:
        self._abort("ModelMetadata", context)
        response = pb2.ModelMetadataResponse(
            name="demo-model",
            versions=["7"],
            platform="test_python",
        )
        for name, datatype, shape in (
            ("x", "FP32", (2,)),
            ("half", "FP16", (1,)),
            ("bf", "BF16", (1,)),
            ("text", "BYTES", (1,)),
        ):
            response.inputs.add(name=name, datatype=datatype, shape=shape)
            response.outputs.add(name=name, datatype=datatype, shape=shape)
        return response

    def ModelInfer(
        self, request: pb2.ModelInferRequest, context: object
    ) -> pb2.ModelInferResponse:
        self.calls += 1
        self._abort("ModelInfer", context)
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        raw = tuple(bytes(item) for item in request.raw_input_contents)
        if raw:
            self.raw_requests.append(raw)
        else:
            self.typed_request_count += 1
        response = pb2.ModelInferResponse(
            model_name=request.model_name,
            model_version=request.model_version,
            id=request.id,
        )
        for tensor in request.inputs:
            response.outputs.add(
                name=tensor.name,
                datatype=tensor.datatype,
                shape=tensor.shape,
            )
            if not raw:
                response.outputs[-1].contents.CopyFrom(tensor.contents)
            elif self.mix_output_contents:
                response.outputs[-1].contents.fp32_contents.append(123.0)
        if raw:
            response.raw_output_contents.extend(raw)
        return response


class LocalGrpcOIPServer:
    def __init__(self) -> None:
        self.servicer = OIPTestServicer()
        self.server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=4))
        pb2_grpc.add_GRPCInferenceServiceServicer_to_server(self.servicer, self.server)
        self.port = self.server.add_insecure_port("127.0.0.1:0")
        if not self.port:
            raise RuntimeError("could not bind local gRPC fixture")
        self.target = GrpcTargetConfig(
            base_url=f"http://127.0.0.1:{self.port}",
            model_name="demo-model",
            model_version="7",
            connect_timeout_seconds=2.0,
            read_timeout_seconds=1.0,
        )

    def __enter__(self) -> LocalGrpcOIPServer:
        self.server.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self.server.stop(0).wait(timeout=2)


def _generate_mtls_certificates(directory: Path) -> dict[str, Path]:
    """Generate short-lived disposable CA/server/client PEM files for a local test."""
    openssl = shutil.which("openssl")
    if openssl is None:
        raise unittest.SkipTest(
            "OpenSSL CLI is unavailable; local mTLS test is skipped"
        )

    def run(*arguments: str) -> None:
        subprocess.run(
            [openssl, *arguments],
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        )

    paths = {
        name: directory / filename
        for name, filename in (
            ("ca", "ca.crt"),
            ("ca_key", "ca.key"),
            ("server", "server.crt"),
            ("server_key", "server.key"),
            ("client", "client.crt"),
            ("client_key", "client.key"),
            ("server_csr", "server.csr"),
            ("client_csr", "client.csr"),
            ("server_ext", "server.ext"),
            ("client_ext", "client.ext"),
        )
    }
    paths["server_ext"].write_text(
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        "subjectAltName=DNS:localhost\n",
        encoding="ascii",
    )
    paths["client_ext"].write_text(
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=clientAuth\n",
        encoding="ascii",
    )
    run(
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(paths["ca_key"]),
        "-out",
        str(paths["ca"]),
        "-days",
        "2",
        "-sha256",
        "-subj",
        "/CN=InferSeal disposable test CA",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign,cRLSign",
    )
    run(
        "req",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(paths["server_key"]),
        "-out",
        str(paths["server_csr"]),
        "-subj",
        "/CN=localhost",
    )
    run(
        "x509",
        "-req",
        "-in",
        str(paths["server_csr"]),
        "-CA",
        str(paths["ca"]),
        "-CAkey",
        str(paths["ca_key"]),
        "-CAcreateserial",
        "-out",
        str(paths["server"]),
        "-days",
        "2",
        "-sha256",
        "-extfile",
        str(paths["server_ext"]),
    )
    run(
        "req",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(paths["client_key"]),
        "-out",
        str(paths["client_csr"]),
        "-subj",
        "/CN=inferseal-disposable-client",
    )
    run(
        "x509",
        "-req",
        "-in",
        str(paths["client_csr"]),
        "-CA",
        str(paths["ca"]),
        "-CAkey",
        str(paths["ca_key"]),
        "-CAserial",
        str(directory / "ca.srl"),
        "-out",
        str(paths["client"]),
        "-days",
        "2",
        "-sha256",
        "-extfile",
        str(paths["client_ext"]),
    )
    return paths


class LocalGrpcMTLSServer:
    """Loopback OIP server requiring a CA-signed client certificate."""

    def __init__(self, certificates: dict[str, Path]) -> None:
        self.servicer = OIPTestServicer()
        self.server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=4))
        pb2_grpc.add_GRPCInferenceServiceServicer_to_server(self.servicer, self.server)
        ca = certificates["ca"].read_bytes()
        server_key_pair = (
            certificates["server_key"].read_bytes(),
            certificates["server"].read_bytes(),
        )
        credentials = grpc.ssl_server_credentials(
            (server_key_pair,),
            root_certificates=ca,
            require_client_auth=True,
        )
        self.port = self.server.add_secure_port("127.0.0.1:0", credentials)
        if not self.port:
            raise RuntimeError("could not bind local TLS gRPC fixture")
        self.target = GrpcTargetConfig(
            base_url=f"https://localhost:{self.port}",
            model_name="demo-model",
            model_version="7",
            auth_env="INFERSEAL_AUTH",
            ca_bundle=str(certificates["ca"]),
            client_certificate=str(certificates["client"]),
            client_key=str(certificates["client_key"]),
            connect_timeout_seconds=3.0,
            read_timeout_seconds=2.0,
        )

    def __enter__(self) -> LocalGrpcMTLSServer:
        self.server.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self.server.stop(0).wait(timeout=2)


def _grpc_case() -> InferenceTestCase:
    values = (
        TensorPayload("x", "FP32", (2,), (1.0, 2.0)),
        BinaryTensorPayload("half", "FP16", (1,), (1.5,)),
        BinaryTensorPayload("bf", "BF16", (1,), (2.0,)),
        BinaryTensorPayload("text", "BYTES", (1,), (b"payload",)),
    )
    return InferenceTestCase(
        case_id="grpc-capsule-case",
        inputs=values,
        expected_outputs=values,
    )


def _export_grpc_capsule(path: Path) -> None:
    tensors = (
        TensorMetadata("x", "FP32", (2,)),
        TensorMetadata("half", "FP16", (1,)),
        TensorMetadata("bf", "BF16", (1,)),
        TensorMetadata("text", "BYTES", (1,)),
    )
    signature = ModelSignature(
        model_name="demo-model",
        model_version="7",
        platform="test_python",
        inputs=tensors,
        outputs=tensors,
    )
    case = _grpc_case()
    export_capsule(
        path,
        suite=(case,),
        case_ids=(case.case_id,),
        policy=Policy(
            policy_id="grpc-transport-policy",
            required_checks=("endpoint.discovery", "golden.suite"),
        ),
        contract_lock=build_contract_lock(signature),
    )


class KServeV2GrpcClientTests(unittest.TestCase):
    def test_six_rpc_discovery_uses_official_service_and_statusless_results(
        self,
    ) -> None:
        with LocalGrpcOIPServer() as server:
            report = discover_target(server.target)
        self.assertEqual(report.outcome, GateOutcome.PASS)
        discovery_document = report.to_dict()
        self.assertEqual(discovery_document["schema_version"], "inferseal.discovery.v2")
        assert_schema_valid(self, "discovery.v2.schema.json", discovery_document)
        self.assertEqual(
            [item.result.check_id for item in report.checks],
            [
                "server.live",
                "server.ready",
                "server.metadata",
                "model.ready",
                "model.metadata",
            ],
        )
        self.assertEqual(report.server_metadata.name, "independent-oip-fixture")
        self.assertEqual(report.model_signature.model_version, "7")
        self.assertIsNone(report.checks[0].http_status_code)

    def test_golden_suite_application_path_reuses_the_grpc_transport(self) -> None:
        with LocalGrpcOIPServer() as server:
            report = run_golden_suite(
                server.target,
                (
                    InferenceTestCase(
                        case_id="golden-grpc-case",
                        inputs=(
                            TensorPayload("x", "FP32", (2,), (1.0, 2.0)),
                            BinaryTensorPayload("half", "FP16", (1,), (1.5,)),
                            BinaryTensorPayload("bf", "BF16", (1,), (2.0,)),
                            BinaryTensorPayload("text", "BYTES", (1,), (b"payload",)),
                        ),
                        expected_outputs=(
                            TensorPayload("x", "FP32", (2,), (1.0, 2.0)),
                            BinaryTensorPayload("half", "FP16", (1,), (1.5,)),
                            BinaryTensorPayload("bf", "BF16", (1,), (2.0,)),
                            BinaryTensorPayload("text", "BYTES", (1,), (b"payload",)),
                        ),
                    ),
                ),
            )
            self.assertEqual(server.servicer.calls, 1)
        self.assertEqual(report.outcome.value, "PASS")
        self.assertEqual(report.passed, 1)
        document = report.to_dict()
        self.assertEqual(document["schema_version"], "inferseal.golden-test-report.v2")
        assert_schema_valid(self, "golden-test-report.v2.schema.json", document)

    def test_benchmark_and_comparison_emit_transport_aware_report_v2(self) -> None:
        inputs = (
            TensorPayload("x", "FP32", (2,), (1.0, 2.0)),
            BinaryTensorPayload("half", "FP16", (1,), (1.5,)),
            BinaryTensorPayload("bf", "BF16", (1,), (2.0,)),
            BinaryTensorPayload("text", "BYTES", (1,), (b"payload",)),
        )
        case = InferenceTestCase(
            case_id="transport-report-case",
            inputs=inputs,
            expected_outputs=inputs,
        )
        with LocalGrpcOIPServer() as baseline, LocalGrpcOIPServer() as candidate:
            benchmark = run_benchmark(
                baseline.target,
                case,
                request_count=1,
                warmup_count=0,
                max_duration_seconds=5.0,
            )
            comparison = compare_suite(
                baseline.target,
                candidate.target,
                (case,),
            )
        benchmark_document = benchmark.to_dict()
        comparison_document = comparison.to_dict()
        self.assertEqual(benchmark.outcome.value, "PASS")
        self.assertEqual(
            benchmark_document["schema_version"], "inferseal.benchmark-report.v2"
        )
        assert_schema_valid(self, "benchmark-report.v2.schema.json", benchmark_document)
        self.assertEqual(comparison.outcome.value, "PASS")
        self.assertEqual(
            comparison_document["schema_version"], "inferseal.comparison-report.v2"
        )
        assert_schema_valid(
            self, "comparison-report.v2.schema.json", comparison_document
        )

    def test_capsule_replay_emits_transport_aware_v2_report(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-grpc-capsule-") as temporary:
            capsule_path = Path(temporary) / "grpc.iscapsule"
            _export_grpc_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            with LocalGrpcOIPServer() as server:
                report = replay_capsule(capsule, server.target)
        self.assertEqual(report.outcome, GateOutcome.PASS)
        document = report.to_dict()
        self.assertEqual(
            document["schema_version"], "inferseal.capsule-replay-report.v2"
        )
        assert_schema_valid(self, "capsule-replay-report.v2.schema.json", document)

    def test_parity_matrix_emits_transport_aware_v2_report(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-grpc-capsule-") as temporary:
            capsule_path = Path(temporary) / "grpc-parity.iscapsule"
            _export_grpc_capsule(capsule_path)
            with LocalGrpcOIPServer() as left, LocalGrpcOIPServer() as right:
                report = compare_capsule_matrix(
                    capsule_path,
                    {"left": left.target, "right": right.target},
                )
        self.assertEqual(report.outcome, GateOutcome.PASS)
        document = report.to_dict()
        self.assertEqual(
            document["schema_version"], "inferseal.parity-matrix-report.v2"
        )
        assert_schema_valid(self, "parity-matrix-report.v2.schema.json", document)

    def test_typed_protobuf_contents_support_fp32_and_bytes(self) -> None:
        with LocalGrpcOIPServer() as server:
            with KServeV2GrpcClient(server.target) as client:
                result = client.infer(
                    (TensorPayload("x", "FP32", (2,), (1.25, 2.5)),),
                    request_id="typed-case",
                )
                bytes_result = client.infer(
                    (BinaryTensorPayload("text", "BYTES", (1,), (b"payload",)),),
                    request_id="bytes-case",
                )
        self.assertEqual(result.outputs[0].data, (1.25, 2.5))
        self.assertEqual(bytes_result.outputs[0].data, (b"payload",))

    def test_fp16_bf16_and_other_tensors_use_message_wide_raw_contents(self) -> None:
        with LocalGrpcOIPServer() as server:
            with KServeV2GrpcClient(server.target) as client:
                result = client.infer(
                    (
                        BinaryTensorPayload("half", "FP16", (1,), (1.5,)),
                        BinaryTensorPayload("bf", "BF16", (1,), (2.0,)),
                        BinaryTensorPayload("float", "FP32", (1,), (3.0,)),
                        BinaryTensorPayload("text", "BYTES", (1,), (b"raw-bytes",)),
                    ),
                    request_id="raw-case",
                )
            self.assertEqual(len(server.servicer.raw_requests), 1)
            raw = server.servicer.raw_requests[0]
            self.assertEqual(raw[0], struct.pack("<e", 1.5))
            self.assertEqual(raw[1], bytes.fromhex("0040"))
            self.assertEqual(raw[2], struct.pack("<f", 3.0))
            self.assertEqual(raw[3], struct.pack("<I", 9) + b"raw-bytes")
        self.assertEqual(
            [item.name for item in result.outputs], ["half", "bf", "float", "text"]
        )
        self.assertAlmostEqual(float(result.outputs[0].data[0]), 1.5)
        self.assertAlmostEqual(float(result.outputs[1].data[0]), 2.0)
        self.assertEqual(result.outputs[3].data, (b"raw-bytes",))

    def test_server_false_health_is_fail_and_rpc_status_maps_without_http_codes(
        self,
    ) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.errors["ModelReady"] = grpc.StatusCode.NOT_FOUND
            report = discover_target(server.target)
        check = next(
            item for item in report.checks if item.result.check_id == "model.ready"
        )
        self.assertEqual(check.result.state, CheckState.FAIL)
        self.assertIsNone(check.http_status_code)
        self.assertIsInstance(check, GrpcDiscoveryCheck)
        self.assertEqual(check.source, "grpc")
        self.assertEqual(check.grpc_status, "NOT_FOUND")
        self.assertIn("gRPC status NOT_FOUND", check.result.summary)

    def test_mixed_raw_and_typed_output_contents_are_rejected(self) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.mix_output_contents = True
            with KServeV2GrpcClient(server.target) as client:
                with self.assertRaisesRegex(
                    ProtocolError, "cannot mix raw_output_contents"
                ):
                    client.infer(
                        (BinaryTensorPayload("half", "FP16", (1,), (1.5,)),),
                        request_id="mixed-raw-typed",
                    )

    def test_inference_invalid_argument_is_fail_and_never_retried(self) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.errors["ModelInfer"] = grpc.StatusCode.INVALID_ARGUMENT
            with KServeV2GrpcClient(server.target) as client:
                with self.assertRaises(GrpcStatusError) as raised:
                    client.infer(
                        (TensorPayload("x", "FP32", (2,), (1.0, 2.0)),),
                        request_id="bad",
                    )
            self.assertEqual(server.servicer.calls, 1)
        self.assertEqual(raised.exception.grpc_status, "INVALID_ARGUMENT")
        self.assertEqual(raised.exception.check_state, "FAIL")

    def test_deadline_exceeded_is_error(self) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.delay_seconds = 0.2
            target = GrpcTargetConfig(
                base_url=server.target.base_url,
                model_name="demo-model",
                model_version="7",
                connect_timeout_seconds=2.0,
                read_timeout_seconds=0.03,
            )
            with KServeV2GrpcClient(target) as client:
                with self.assertRaises(GrpcStatusError) as raised:
                    client.infer(
                        (TensorPayload("x", "FP32", (2,), (1.0, 2.0)),),
                        request_id="slow",
                    )
        self.assertEqual(raised.exception.grpc_status, "DEADLINE_EXCEEDED")
        self.assertEqual(raised.exception.check_state, "ERROR")

    def test_receive_message_limit_rejects_oversized_server_metadata(self) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.response_padding_bytes = 1024
            target = GrpcTargetConfig(
                base_url=server.target.base_url,
                model_name="demo-model",
                max_response_bytes=128,
                connect_timeout_seconds=2.0,
                read_timeout_seconds=1.0,
            )
            with KServeV2GrpcClient(target) as client:
                with self.assertRaises(GrpcStatusError) as raised:
                    client.model_metadata()
        self.assertEqual(raised.exception.grpc_status, "RESOURCE_EXHAUSTED")
        self.assertEqual(raised.exception.check_state, "ERROR")
        self.assertNotIn("bounded-test-padding", str(raised.exception))

    def test_message_size_limit_is_checked_before_network_request(self) -> None:
        with LocalGrpcOIPServer() as server:
            target = GrpcTargetConfig(
                base_url=server.target.base_url,
                model_name="demo-model",
                max_request_bytes=32,
            )
            with KServeV2GrpcClient(target) as client:
                with self.assertRaises(ValidationError):
                    client.infer(
                        (TensorPayload("x", "FP32", (2,), (1.0, 2.0)),),
                        request_id="too-large",
                    )
            self.assertEqual(server.servicer.calls, 0)

    def test_authentication_and_unimplemented_statuses_are_operational_errors(
        self,
    ) -> None:
        for status in (
            grpc.StatusCode.UNAUTHENTICATED,
            grpc.StatusCode.PERMISSION_DENIED,
            grpc.StatusCode.UNIMPLEMENTED,
        ):
            with self.subTest(status=status), LocalGrpcOIPServer() as server:
                server.servicer.errors["ServerMetadata"] = status
                report = discover_target(server.target)
            item = next(
                check
                for check in report.checks
                if check.result.check_id == "server.metadata"
            )
            self.assertEqual(item.result.state, CheckState.ERROR)

    def test_model_infer_status_detail_is_not_exposed(self) -> None:
        with LocalGrpcOIPServer() as server:
            server.servicer.errors["ModelInfer"] = grpc.StatusCode.UNAVAILABLE
            with KServeV2GrpcClient(server.target) as client:
                with self.assertRaises(GrpcStatusError) as raised:
                    client.infer(
                        (TensorPayload("x", "FP32", (2,), (1.0, 2.0)),),
                        request_id="offline",
                    )
        self.assertNotIn("fixture detail", str(raised.exception))
        self.assertEqual(raised.exception.check_state, "ERROR")

    def test_tls_custom_ca_mtls_and_authorization_metadata(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-grpc-mtls-") as temporary:
            certificates = _generate_mtls_certificates(Path(temporary))
            with LocalGrpcMTLSServer(certificates) as server:
                secret = "Bearer disposable-test-token"
                report = discover_target(
                    server.target,
                    environ={"INFERSEAL_AUTH": secret},
                )
                self.assertEqual(report.outcome, GateOutcome.PASS, report.to_dict())
                self.assertEqual(len(server.servicer.authorization_values), 5)
                self.assertEqual(server.servicer.authorization_values, [secret] * 5)
                report_text = json.dumps(report.to_dict(), sort_keys=True)
                self.assertNotIn(secret, report_text)
                self.assertNotIn(server.target.client_key or "", report_text)

    def test_tls_without_trusted_ca_fails_closed_in_discovery(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-grpc-mtls-") as temporary:
            certificates = _generate_mtls_certificates(Path(temporary))
            with LocalGrpcMTLSServer(certificates) as server:
                untrusted_target = GrpcTargetConfig(
                    base_url=server.target.base_url,
                    model_name="demo-model",
                    model_version="7",
                    client_certificate=server.target.client_certificate,
                    client_key=server.target.client_key,
                    connect_timeout_seconds=0.25,
                    read_timeout_seconds=0.25,
                )
                report = discover_target(untrusted_target)
                self.assertEqual(report.outcome, GateOutcome.ERROR)
                self.assertEqual(report.coverage.errored, 5)
                self.assertTrue(
                    all(item.result.state is CheckState.ERROR for item in report.checks)
                )
                self.assertEqual(server.servicer.authorization_values, [])

    def test_no_grpc_codepath_for_rest_target(self) -> None:
        from inferseal.configuration.target import TargetConfig
        from inferseal.protocols.client import create_inference_client

        target = TargetConfig(base_url="http://127.0.0.1:9000", model_name="demo-model")
        client = create_inference_client(target)
        self.assertEqual(type(client).__name__, "KServeV2RestClient")


if __name__ == "__main__":
    unittest.main()
