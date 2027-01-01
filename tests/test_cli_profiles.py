"""CLI integration tests for Phase 11 verification profiles."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.application.contract_lock import build_contract_lock
from inferseal.cli import main
from inferseal.configuration.suite_loader import SUITE_SCHEMA
from inferseal.domain.model_signature import ModelSignature, TensorMetadata
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as InferenceCase
from inferseal.evidence.capsule import export_capsule
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.schema_assertions import assert_schema_valid
from tests.test_kserve_v2_rest import routes_with_defaults


def _write_target(path: Path, base_url: str) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "inferseal.target.v1",
                "protocol": "kserve-v2-rest",
                "base_url": base_url,
                "model_name": "demo-model",
            }
        ),
        encoding="utf-8",
    )


def _write_suite(path: Path) -> None:
    header = {"schema_version": SUITE_SCHEMA}
    common_input = {
        "name": "input-0",
        "datatype": "FP32",
        "shape": [1, 4],
        "data": [1.0, 2.0, 3.0, 4.0],
    }
    common_output = {
        "name": "output-0",
        "datatype": "FP32",
        "shape": [1, 2],
        "data": [0.5, 1.0],
    }
    cases = (
        {
            "case_id": "case-smoke",
            "inputs": [common_input],
            "expected_outputs": [common_output],
            "labels": ["smoke"],
        },
        {
            "case_id": "case-standard",
            "inputs": [common_input],
            "expected_outputs": [common_output],
            "labels": ["standard"],
        },
    )
    path.write_text(
        "\n".join(json.dumps(item) for item in (header, *cases)) + "\n",
        encoding="utf-8",
    )


def _inference_response(request: RecordedRequest) -> dict[str, object]:
    body = json.loads(request.body.decode("utf-8"))
    return {
        "id": body["id"],
        "model_name": "demo-model",
        "outputs": [
            {
                "name": "output-0",
                "datatype": "FP32",
                "shape": [1, 2],
                "data": [0.5, 1.0],
            }
        ],
    }


def _routes() -> dict[tuple[str, str], FixtureResponse]:
    routes = routes_with_defaults()
    routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
        body=_inference_response
    )
    return routes


class VerificationProfileCliTests(unittest.TestCase):
    def test_test_command_profile_persists_versioned_report_and_only_posts_selected_case(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path, suite_path, report_path = (
                root / "target.json",
                root / "suite.jsonl",
                root / "profiled.json",
            )
            _write_suite(suite_path)
            with LocalKServeFixture(_routes()) as server:
                _write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "test",
                            "--target",
                            str(target_path),
                            "--suite",
                            str(suite_path),
                            "--profile",
                            "smoke",
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                requests = [item for item in server.requests if item.method == "POST"]
            document = json.loads(stdout.getvalue())
            persisted = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(document, persisted)
        self.assertEqual(
            document["schema_version"], "inferseal.profiled-execution-report.v1"
        )
        self.assertEqual(document["selection"]["selected_case_ids"], ["case-smoke"])
        self.assertEqual(
            document["selection"]["omitted_cases"][0]["case_id"], "case-standard"
        )
        self.assertEqual(len(requests), 1)
        assert_schema_valid(self, "profiled-execution-report.v1.schema.json", document)

    def test_compare_command_profile_counts_both_endpoint_requests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path, candidate_path = (
                root / "baseline.json",
                root / "candidate.json",
            )
            suite_path, report_path = root / "suite.jsonl", root / "comparison.json"
            _write_suite(suite_path)
            with (
                LocalKServeFixture(_routes()) as baseline,
                LocalKServeFixture(_routes()) as candidate,
            ):
                _write_target(baseline_path, baseline.base_url)
                _write_target(candidate_path, candidate.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "compare",
                            "--baseline-target",
                            str(baseline_path),
                            "--candidate-target",
                            str(candidate_path),
                            "--suite",
                            str(suite_path),
                            "--profile",
                            "smoke",
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                request_counts = (
                    sum(item.method == "POST" for item in baseline.requests),
                    sum(item.method == "POST" for item in candidate.requests),
                )
            document = json.loads(stdout.getvalue())

        self.assertEqual(exit_code, 0)
        self.assertEqual(request_counts, (1, 1))
        self.assertEqual(document["operation"], "compare")
        self.assertEqual(
            document["execution"]["summary"]["inference_requests_attempted"], 2
        )
        assert_schema_valid(self, "profiled-execution-report.v1.schema.json", document)

    def test_parity_command_profile_preserves_capsule_digest_and_scales_request_budget(
        self,
    ) -> None:
        signature = ModelSignature(
            model_name="demo-model",
            platform="onnxruntime_onnx",
            inputs=(TensorMetadata("input-0", "FP32", (-1, 4)),),
            outputs=(TensorMetadata("output-0", "FP32", (-1, 2)),),
        )
        suite = (
            InferenceCase(
                "capsule-smoke",
                (TensorPayload("input-0", "FP32", (1, 4), [1.0, 2.0, 3.0, 4.0]),),
                (TensorPayload("output-0", "FP32", (1, 2), [0.5, 1.0]),),
                labels=("smoke",),
            ),
            InferenceCase(
                "capsule-standard",
                (TensorPayload("input-0", "FP32", (1, 4), [1.0, 2.0, 3.0, 4.0]),),
                (TensorPayload("output-0", "FP32", (1, 2), [0.5, 1.0]),),
                labels=("standard",),
            ),
        )
        policy = Policy("profile-cli", ("golden.suite",))
        contract_lock = build_contract_lock(signature)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capsule_path = root / "fixture.iscapsule"
            report_path = root / "parity.json"
            export_capsule(
                capsule_path,
                suite=suite,
                case_ids=("capsule-smoke", "capsule-standard"),
                policy=policy,
                contract_lock=contract_lock,
            )
            target_paths = (root / "a.json", root / "b.json")
            with (
                LocalKServeFixture(_routes()) as left,
                LocalKServeFixture(_routes()) as right,
            ):
                _write_target(target_paths[0], left.base_url)
                _write_target(target_paths[1], right.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "parity",
                            "--capsule",
                            str(capsule_path),
                            "--target",
                            f"left={target_paths[0]}",
                            "--target",
                            f"right={target_paths[1]}",
                            "--profile",
                            "smoke",
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                request_counts = (
                    sum(item.method == "POST" for item in left.requests),
                    sum(item.method == "POST" for item in right.requests),
                )
            document = json.loads(stdout.getvalue())

        self.assertEqual(exit_code, 0)
        self.assertEqual(request_counts, (1, 1))
        self.assertEqual(document["selection"]["selected_case_ids"], ["capsule-smoke"])
        self.assertEqual(document["selection"]["summary"]["request_multiplier"], 2)
        self.assertTrue(document["input_artifact"]["sha256"])
        assert_schema_valid(self, "profiled-execution-report.v1.schema.json", document)

    def test_gate_command_profile_persists_envelope_not_a_mutated_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path, suite_path, policy_path, report_path = (
                root / "target.json",
                root / "suite.jsonl",
                root / "policy.json",
                root / "gate.json",
            )
            _write_suite(suite_path)
            policy_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.policy.v1",
                        "policy_id": "profile-cli",
                        "required_checks": ["golden.suite"],
                    }
                ),
                encoding="utf-8",
            )
            with LocalKServeFixture(_routes()) as server:
                _write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--suite",
                            str(suite_path),
                            "--profile",
                            "smoke",
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                post_count = sum(item.method == "POST" for item in server.requests)
            document = json.loads(stdout.getvalue())
            persisted = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(post_count, 1)
        self.assertEqual(document, persisted)
        self.assertEqual(
            document["schema_version"], "inferseal.profiled-execution-report.v1"
        )
        self.assertEqual(
            document["execution"]["report"]["schema_version"],
            "inferseal.gate-receipt.v1",
        )
        assert_schema_valid(self, "profiled-execution-report.v1.schema.json", document)


if __name__ == "__main__":
    unittest.main()
