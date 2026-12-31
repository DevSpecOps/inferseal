"""End-to-end golden execution tests against a local KServe V2 fixture."""

from __future__ import annotations

import json
import unittest

from inferseal.application.golden_testing import run_golden_suite
from inferseal.configuration.target import TargetConfig
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as GoldenTestCase
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture

MODEL_METADATA = {
    "name": "demo-model",
    "platform": "onnxruntime_onnx",
    "inputs": [{"name": "x", "datatype": "FP32", "shape": [2]}],
    "outputs": [{"name": "y", "datatype": "FP32", "shape": [1]}],
}


def target(base_url: str) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="demo-model")


def case(
    case_id: str = "case-1", *, expected: float | None = 3.0, atol: float | None = None
) -> GoldenTestCase:
    outputs = (
        None if expected is None else (TensorPayload("y", "FP32", (1,), [expected]),)
    )
    return GoldenTestCase(
        case_id=case_id,
        inputs=(TensorPayload("x", "FP32", (2,), [1.0, 2.0]),),
        expected_outputs=outputs,
        atol=atol,
    )


def routes(
    inference_response: FixtureResponse,
) -> dict[tuple[str, str], FixtureResponse]:
    return {
        ("GET", "/v2/models/demo-model"): FixtureResponse(body=MODEL_METADATA),
        ("POST", "/v2/models/demo-model/infer"): inference_response,
    }


def response(value: float = 3.0, *, request_id: str = "case-1") -> FixtureResponse:
    return FixtureResponse(
        body={
            "id": request_id,
            "model_name": "demo-model",
            "outputs": [
                {"name": "y", "datatype": "FP32", "shape": [1], "data": [value]}
            ],
        }
    )


class GoldenExecutionTests(unittest.TestCase):
    def test_golden_case_passes_and_uses_one_post(self) -> None:
        with LocalKServeFixture(routes(response())) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.cases[0].state, CheckState.PASS)
        self.assertTrue(report.cases[0].comparison_performed)
        self.assertEqual([item.method for item in server.requests], ["GET", "POST"])

    def test_numeric_tolerance_is_applied_by_documented_formula(self) -> None:
        with LocalKServeFixture(routes(response(3.05))) as server:
            passed = run_golden_suite(target(server.base_url), (case(atol=0.1),))
        self.assertEqual(passed.outcome, GateOutcome.PASS)
        with LocalKServeFixture(routes(response(3.05))) as server:
            failed = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(failed.outcome, GateOutcome.FAIL)
        self.assertEqual(failed.cases[0].mismatch_count, 1)

    def test_missing_expected_outputs_is_explicitly_protocol_only(self) -> None:
        with LocalKServeFixture(routes(response())) as server:
            report = run_golden_suite(target(server.base_url), (case(expected=None),))
            post_body = server.requests[-1].body.decode("utf-8")
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertFalse(report.cases[0].comparison_performed)
        self.assertNotIn('"outputs"', post_body)
        self.assertIn("no expected outputs were supplied", report.cases[0].summary)

    def test_bad_input_fails_closed_before_any_post(self) -> None:
        invalid = GoldenTestCase(
            case_id="bad-input",
            inputs=(TensorPayload("wrong-name", "FP32", (2,), [1.0, 2.0]),),
            expected_outputs=(TensorPayload("y", "FP32", (1,), [3.0]),),
        )
        with LocalKServeFixture(routes(response(request_id="bad-input"))) as server:
            report = run_golden_suite(target(server.base_url), (invalid,))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].state, CheckState.ERROR)
        self.assertEqual([item.method for item in server.requests], ["GET"])

    def test_http_failure_is_error_and_does_not_retry(self) -> None:
        with LocalKServeFixture(routes(FixtureResponse(status=503))) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].state, CheckState.ERROR)
        self.assertEqual([item.method for item in server.requests].count("POST"), 1)

    def test_post_redirect_is_not_followed_or_replayed(self) -> None:
        redirect = FixtureResponse(status=307, headers={"Location": "/retry"})
        with LocalKServeFixture(routes(redirect)) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual([item.method for item in server.requests], ["GET", "POST"])

    def test_response_requires_model_identity_and_request_id(self) -> None:
        missing_name = FixtureResponse(
            body={
                "id": "case-1",
                "outputs": [
                    {"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}
                ],
            }
        )
        with LocalKServeFixture(routes(missing_name)) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertIn("model_name", report.cases[0].summary)

        missing_id = FixtureResponse(
            body={
                "model_name": "demo-model",
                "outputs": [
                    {"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}
                ],
            }
        )
        with LocalKServeFixture(routes(missing_id)) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertIn("id", report.cases[0].summary)

    def test_response_id_mismatch_is_error(self) -> None:
        with LocalKServeFixture(routes(response(request_id="another-case"))) as server:
            report = run_golden_suite(target(server.base_url), (case(),))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertIn("request id", report.cases[0].summary)

    def test_suite_runs_sequentially_in_declared_order(self) -> None:
        suite = (case("first"), case("second"))
        with LocalKServeFixture(routes(response(request_id="first"))) as server:
            report = run_golden_suite(target(server.base_url), suite)
            post_requests = [item for item in server.requests if item.method == "POST"]
        self.assertEqual([item.case_id for item in report.cases], ["first", "second"])
        self.assertEqual(
            [json.loads(item.body.decode("utf-8"))["id"] for item in post_requests],
            ["first", "second"],
        )
        self.assertEqual(len(post_requests), 2)


if __name__ == "__main__":
    unittest.main()
