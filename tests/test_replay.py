"""End-to-end replay tests against an explicitly selected local KServe target."""

from __future__ import annotations

import json
import unittest
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory

from inferseal.application.contract_lock import ContractLock, build_contract_lock
from inferseal.application.replay import replay_capsule
from inferseal.configuration.target import TargetConfig
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorMetadata, TensorPayload
from inferseal.domain.test_cases import TestCase as GoldenTestCase
from inferseal.evidence.capsule import export_capsule, load_capsule
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.schema_assertions import assert_schema_valid

SERVER_METADATA: dict[str, object] = {
    "name": "fixture-inference-server",
    "version": "1.2.3",
    "extensions": ["model_repository", "classification"],
}

MODEL_METADATA: dict[str, object] = {
    "name": "replay-model",
    "version": "v1",
    "platform": "onnxruntime_onnx",
    "inputs": [{"name": "x", "datatype": "FP32", "shape": [-1]}],
    "outputs": [{"name": "y", "datatype": "FP32", "shape": [-1]}],
}


def suite() -> tuple[GoldenTestCase, ...]:
    return (
        GoldenTestCase(
            case_id="replay-case-1",
            inputs=(TensorPayload("x", "FP32", (1,), (1.25,)),),
            expected_outputs=(TensorPayload("y", "FP32", (1,), (2.5,)),),
            labels=("regression",),
        ),
    )


def policy() -> Policy:
    return Policy(
        policy_id="replay-policy",
        required_checks=("endpoint.discovery", "golden.suite"),
        atol=0.0,
        rtol=0.0,
    )


def lock(*, datatype: str = "FP32", model_version: str | None = None) -> ContractLock:
    signature = ModelSignature(
        model_name="replay-model",
        model_version=model_version,
        platform="onnxruntime_onnx",
        inputs=(TensorMetadata("x", datatype, (-1,)),),
        outputs=(TensorMetadata("y", "FP32", (-1,)),),
    )
    return build_contract_lock(signature)


def inference_response_body(
    request: RecordedRequest, *, status: int = 200
) -> dict[str, object]:
    if status != 200:
        return {"error": "fixture failure"}
    request_document = json.loads(request.body.decode("utf-8"))
    return {
        "id": request_document["id"],
        "model_name": "replay-model",
        "model_version": "v1",
        "outputs": [{"name": "y", "datatype": "FP32", "shape": [1], "data": [2.5]}],
    }


def routes(
    *,
    metadata: Mapping[str, object] | None = None,
    inference_status: int = 200,
) -> dict[tuple[str, str], FixtureResponse]:
    result: dict[tuple[str, str], FixtureResponse] = {
        ("GET", "/v2/health/live"): FixtureResponse(),
        ("GET", "/v2/health/ready"): FixtureResponse(body={"ready": True}),
        ("GET", "/v2"): FixtureResponse(body=SERVER_METADATA),
    }
    model = MODEL_METADATA if metadata is None else dict(metadata)
    result[("GET", "/v2/models/replay-model")] = FixtureResponse(body=model)
    result[("GET", "/v2/models/replay-model/ready")] = FixtureResponse(
        body={"name": "replay-model", "ready": True}
    )
    result[("POST", "/v2/models/replay-model/infer")] = FixtureResponse(
        body=lambda request: inference_response_body(request, status=inference_status),
        status=inference_status,
    )
    return result


def make_capsule(path: Path, *, contract: ContractLock | None = None) -> None:
    export_capsule(
        path,
        suite=suite(),
        case_ids=("replay-case-1",),
        policy=policy(),
        contract_lock=lock() if contract is None else contract,
    )


def target(base_url: str) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="replay-model")


class ReplayTests(unittest.TestCase):
    def test_replay_passes_after_discovery_and_contract_match(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "replay.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            with LocalKServeFixture(routes()) as server:
                report = replay_capsule(capsule, target(server.base_url))
                requests = tuple(server.requests)
        self.assertEqual(report.outcome, GateOutcome.PASS)
        assert_schema_valid(
            self, "capsule-replay-report.v1.schema.json", report.to_dict()
        )
        self.assertEqual(
            report.golden_report.passed if report.golden_report is not None else -1,
            1,
        )
        self.assertEqual([item.method for item in requests].count("POST"), 1)
        self.assertEqual([item.method for item in requests][-1], "POST")
        self.assertEqual(
            requests[-1].body,
            b'{"id":"replay-case-1","inputs":[{"name":"x","datatype":"FP32","shape":[1],"data":[1.25]}],"outputs":[{"name":"y"}]}',
        )

    def test_breaking_contract_stops_before_inference_post(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "breaking.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            changed = dict(MODEL_METADATA)
            changed["inputs"] = [{"name": "x", "datatype": "FP64", "shape": [-1]}]
            with LocalKServeFixture(routes(metadata=changed)) as server:
                report = replay_capsule(capsule, target(server.base_url))
                methods = [item.method for item in server.requests]
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(report.diagnostic_code, "REPLAY_CONTRACT_BREAKING")
        self.assertNotIn("POST", methods)

    def test_unclassified_model_platform_change_stops_before_post(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "identity.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            changed = dict(MODEL_METADATA)
            changed["platform"] = "pytorch_libtorch"
            with LocalKServeFixture(routes(metadata=changed)) as server:
                report = replay_capsule(capsule, target(server.base_url))
                methods = [item.method for item in server.requests]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.diagnostic_code, "REPLAY_CONTRACT_UNCLASSIFIED")
        self.assertNotIn("POST", methods)

    def test_metadata_change_between_preflight_and_post_stops_replay(self) -> None:
        metadata_reads = 0
        changed_metadata = dict(MODEL_METADATA)
        changed_metadata["platform"] = "pytorch_libtorch"

        def alternating_metadata(_request: RecordedRequest) -> dict[str, object]:
            nonlocal metadata_reads
            metadata_reads += 1
            return MODEL_METADATA if metadata_reads == 1 else changed_metadata

        alternate_routes = routes()
        alternate_routes[("GET", "/v2/models/replay-model")] = FixtureResponse(
            body=alternating_metadata
        )
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "metadata-race.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            with LocalKServeFixture(alternate_routes) as server:
                report = replay_capsule(capsule, target(server.base_url))
                methods = [item.method for item in server.requests]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.diagnostic_code, "PROTOCOL_RESPONSE_INVALID")
        self.assertNotIn("POST", methods)

    def test_http_failure_is_error_and_post_is_not_retried(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "failure.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            with LocalKServeFixture(routes(inference_status=503)) as server:
                report = replay_capsule(capsule, target(server.base_url))
                post_count = sum(item.method == "POST" for item in server.requests)
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(post_count, 1)

    def test_report_contains_no_tensor_payload_values(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "safe-report.iscapsule"
            make_capsule(capsule_path)
            capsule = load_capsule(capsule_path)
            with LocalKServeFixture(routes()) as server:
                report = replay_capsule(capsule, target(server.base_url))
        replay_document = report.to_dict()
        policy_application = replay_document["policy_application"]
        if isinstance(policy_application, dict):
            self.assertEqual(
                policy_application.get("scope"),
                "golden-suite-numeric-tolerances-only",
            )
            self.assertFalse(policy_application.get("full_policy_gate_reexecuted"))
        else:
            self.fail("Replay report policy_application must be a JSON object")

        def assert_payload_fields_absent(value: object) -> None:
            if isinstance(value, dict):
                self.assertNotIn("data", value)
                self.assertNotIn("expected_outputs", value)
                for child in value.values():
                    assert_payload_fields_absent(child)
            elif isinstance(value, list):
                for child in value:
                    assert_payload_fields_absent(child)

        assert_payload_fields_absent(replay_document)
        semantics = report.to_dict()["semantics"]
        if isinstance(semantics, dict):
            self.assertFalse(semantics.get("model_correctness_or_accuracy_claimed"))
        else:
            self.fail("Replay report semantics must be a JSON object")


if __name__ == "__main__":
    unittest.main()
