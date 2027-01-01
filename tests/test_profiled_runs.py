"""Profile-aware execution tests over deterministic local KServe fixtures."""

from __future__ import annotations

import json
import time
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from inferseal.application.gate import CHECK_GOLDEN_SUITE
from inferseal.application.profiled_runs import (
    compare_profiled_capsule_matrix,
    compare_profiled_suite,
    run_profiled_gate,
    run_profiled_golden_suite,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ConfigurationError, ValidationError
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as InferenceCase
from inferseal.domain.verification_profile import VerificationProfile
from inferseal.evidence.capsule import export_capsule, load_capsule
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.schema_assertions import assert_schema_valid
from tests.test_gate_receipt import routes_for_gate
from tests.test_kserve_v2_rest import routes_with_defaults
from tests.test_parity_matrix import parity_routes
from tests.test_parity_matrix import target as parity_target
from tests.test_replay import lock
from tests.test_replay import policy as capsule_policy
from tests.test_replay import suite as capsule_suite

MODEL_METADATA = {
    "name": "demo-model",
    "platform": "onnxruntime_onnx",
    "inputs": [{"name": "x", "datatype": "FP32", "shape": [1]}],
    "outputs": [{"name": "y", "datatype": "FP32", "shape": [1]}],
}


def _target(url: str) -> TargetConfig:
    return TargetConfig(base_url=url, model_name="demo-model")


def _case(case_id: str, *labels: str) -> InferenceCase:
    return InferenceCase(
        case_id=case_id,
        inputs=(TensorPayload("x", "FP32", (1,), [2.0]),),
        expected_outputs=(TensorPayload("y", "FP32", (1,), [3.0]),),
        labels=labels,
    )


def _routes() -> dict[tuple[str, str], FixtureResponse]:
    def response(request: RecordedRequest) -> dict[str, object]:
        request_doc = json.loads(request.body.decode("utf-8"))
        return {
            "id": request_doc["id"],
            "model_name": "demo-model",
            "outputs": [{"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}],
        }

    routes = routes_with_defaults()
    routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=MODEL_METADATA)
    routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(body=response)
    return routes


def _posts(server: LocalKServeFixture) -> tuple[RecordedRequest, ...]:
    return tuple(item for item in server.requests if item.method == "POST")


class ProfiledGoldenRunTests(unittest.TestCase):
    def test_profiled_test_runs_only_selected_cases_and_records_omissions(self) -> None:
        suite = (
            _case("smoke-1", "smoke"),
            _case("standard-1", "standard"),
            _case("unlabelled-1"),
        )
        profile = VerificationProfile("smoke-only", include_labels=("smoke",))
        with LocalKServeFixture(_routes()) as server:
            report = run_profiled_golden_suite(_target(server.base_url), suite, profile)
            post_ids = [
                json.loads(item.body.decode("utf-8"))["id"] for item in _posts(server)
            ]

        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.selection.selected_case_ids, ("smoke-1",))
        self.assertEqual(post_ids, ["smoke-1"])
        self.assertEqual(report.inference_requests_attempted, 1)
        self.assertEqual(report.not_run_case_ids, ())
        self.assertFalse(
            report.to_dict()["semantics"]["profiled_result_is_full_suite_coverage"]
        )
        assert_schema_valid(
            self, "profiled-execution-report.v1.schema.json", report.to_dict()
        )

    def test_time_budget_overrun_completes_active_case_and_marks_later_cases_not_run(
        self,
    ) -> None:
        suite = (_case("smoke-1", "smoke"), _case("smoke-2", "smoke"))
        # Leave enough time for model-metadata discovery on slower hosted runners,
        # then make the single active inference deterministically exceed the budget.
        profile = VerificationProfile(
            "short", include_labels=("smoke",), max_duration_seconds=2.0
        )
        routes = _routes()
        routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
            body=lambda request: {
                "id": json.loads(request.body.decode("utf-8"))["id"],
                "model_name": "demo-model",
                "outputs": [
                    {"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}
                ],
            },
            delay_seconds=2.1,
        )
        with LocalKServeFixture(routes) as server:
            report = run_profiled_golden_suite(_target(server.base_url), suite, profile)
            post_ids = [
                json.loads(item.body.decode("utf-8"))["id"] for item in _posts(server)
            ]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertTrue(report.duration_budget_exceeded)
        self.assertEqual(report.started_case_ids, ("smoke-1",))
        self.assertEqual(report.not_run_case_ids, ("smoke-2",))
        self.assertEqual(report.inference_requests_attempted, 1)
        self.assertEqual(post_ids, ["smoke-1"])

    def test_expired_time_budget_records_not_run_and_sends_no_post(self) -> None:
        suite = (_case("smoke-1", "smoke"), _case("smoke-2", "smoke"))
        profile = VerificationProfile(
            "deadline", include_labels=("smoke",), max_duration_seconds=10.0
        )
        with LocalKServeFixture(_routes()) as server:
            with patch(
                "inferseal.application.profiled_runs._deadline",
                return_value=time.monotonic() - 1,
            ):
                report = run_profiled_golden_suite(
                    _target(server.base_url), suite, profile
                )
            methods = [item.method for item in server.requests]

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.not_run_case_ids, ("smoke-1", "smoke-2"))
        self.assertEqual(report.inference_requests_attempted, 0)
        self.assertEqual(methods, ["GET"])
        self.assertEqual(
            report.to_dict()["execution"]["summary"]["not_run_case_count"], 2
        )


class ProfiledComparisonTests(unittest.TestCase):
    def test_profiled_comparison_accounts_for_two_posts_per_selected_case(self) -> None:
        suite = (
            _case("smoke-1", "smoke"),
            _case("smoke-2", "smoke"),
            _case("later", "standard"),
        )
        profile = VerificationProfile("two-requests", max_requests=2)
        with (
            LocalKServeFixture(_routes()) as baseline,
            LocalKServeFixture(_routes()) as candidate,
        ):
            report = compare_profiled_suite(
                _target(baseline.base_url), _target(candidate.base_url), suite, profile
            )
            baseline_posts = _posts(baseline)
            candidate_posts = _posts(candidate)

        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.selection.selected_case_ids, ("smoke-1",))
        self.assertEqual(len(baseline_posts), 1)
        self.assertEqual(len(candidate_posts), 1)
        self.assertEqual(report.inference_requests_attempted, 2)
        self.assertEqual(report.selection.omitted_cases[0].reason, "MAX_REQUESTS_LIMIT")
        assert_schema_valid(
            self, "profiled-execution-report.v1.schema.json", report.to_dict()
        )


class ProfiledParityTests(unittest.TestCase):
    def test_parity_deadline_finishes_started_case_and_marks_later_case_not_run(
        self,
    ) -> None:
        source_cases = capsule_suite() * 2
        original_suite = tuple(
            replace(
                case,
                case_id=f"deadline-case-{index}",
                labels=("smoke",) if index == 0 else ("standard",),
            )
            for index, case in enumerate(source_cases)
        )
        # Leave time for capsule verification and all-target discovery on hosted runners;
        # the two sequential active inference requests together exceed this budget.
        profile = VerificationProfile("parity-deadline", max_duration_seconds=2.0)
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "deadline.iscapsule"
            export_capsule(
                capsule_path,
                suite=original_suite,
                case_ids=tuple(case.case_id for case in original_suite),
                policy=capsule_policy(),
                contract_lock=lock(),
            )
            left_routes = parity_routes([2.5])
            right_routes = parity_routes([2.5])
            left_routes[("POST", "/v2/models/replay-model/infer")] = replace(
                left_routes[("POST", "/v2/models/replay-model/infer")],
                delay_seconds=1.1,
            )
            right_routes[("POST", "/v2/models/replay-model/infer")] = replace(
                right_routes[("POST", "/v2/models/replay-model/infer")],
                delay_seconds=1.1,
            )
            with (
                LocalKServeFixture(left_routes) as left,
                LocalKServeFixture(right_routes) as right,
            ):
                report = compare_profiled_capsule_matrix(
                    capsule_path,
                    {
                        "left": parity_target(left.base_url),
                        "right": parity_target(right.base_url),
                    },
                    profile,
                )
                post_counts = (len(_posts(left)), len(_posts(right)))

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertTrue(report.duration_budget_exceeded)
        self.assertEqual(report.started_case_ids, ("deadline-case-0",))
        self.assertEqual(report.not_run_case_ids, ("deadline-case-1",))
        self.assertEqual(post_counts, (1, 1))
        self.assertEqual(report.inference_requests_attempted, 2)
        self.assertEqual(
            report.execution_report["diagnostic_code"],
            "PARITY_DURATION_BUDGET_EXCEEDED",
        )
        self.assertEqual(
            report.execution_report["matrix"]["pairs"][0]["execution_status"],
            "NOT_RUN",
        )

    def test_profiled_parity_preserves_original_capsule_identity_and_multiplicity(
        self,
    ) -> None:
        original_suite = tuple(
            replace(
                case,
                case_id=f"profile-case-{index}",
                labels=("smoke",) if index == 0 else ("standard",),
            )
            for index, case in enumerate(capsule_suite() * 2)
        )
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "source.iscapsule"
            export_capsule(
                capsule_path,
                suite=original_suite,
                case_ids=tuple(case.case_id for case in original_suite),
                policy=capsule_policy(),
                contract_lock=lock(),
            )
            input_digest = load_capsule(capsule_path).capsule_sha256
            with (
                LocalKServeFixture(parity_routes([2.5])) as left,
                LocalKServeFixture(parity_routes([2.5])) as right,
            ):
                report = compare_profiled_capsule_matrix(
                    capsule_path,
                    {
                        "left": parity_target(left.base_url),
                        "right": parity_target(right.base_url),
                    },
                    VerificationProfile("smoke-capsule", include_labels=("smoke",)),
                )
                posts = (len(_posts(left)), len(_posts(right)))

        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.input_artifact_sha256, input_digest)
        self.assertEqual(
            report.selection.selected_case_ids, (original_suite[0].case_id,)
        )
        self.assertEqual(posts, (1, 1))
        self.assertEqual(report.inference_requests_attempted, 2)
        assert_schema_valid(
            self, "profiled-execution-report.v1.schema.json", report.to_dict()
        )


class ProfiledGateTests(unittest.TestCase):
    def test_profiled_gate_wraps_immutable_gate_receipt_and_reports_selection(
        self,
    ) -> None:
        suite = (_case("case-1", "smoke"), _case("case-2", "standard"))
        policy = Policy("profile-gate", (CHECK_GOLDEN_SUITE,))
        with LocalKServeFixture(routes_for_gate()) as server:
            report = run_profiled_gate(
                _target(server.base_url),
                policy,
                suite,
                VerificationProfile(
                    "smoke", include_labels=("smoke",), minimum_gate_coverage=0.5
                ),
            )
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.selection.selected_case_ids, ("case-1",))
        self.assertEqual(report.inference_requests_attempted, 1)
        self.assertEqual(
            report.execution_report["schema_version"], "inferseal.gate-receipt.v1"
        )
        assert_schema_valid(
            self, "profiled-execution-report.v1.schema.json", report.to_dict()
        )

    def test_profiled_gate_requires_explicit_floor_and_rejects_insufficient_coverage_before_network(
        self,
    ) -> None:
        suite = tuple(
            _case(f"case-{index}", "smoke" if index == 0 else "standard")
            for index in range(10)
        )
        policy = Policy("profile-gate", (CHECK_GOLDEN_SUITE,))
        with LocalKServeFixture(routes_for_gate()) as server:
            with self.assertRaisesRegex(ValidationError, "minimum_gate_coverage"):
                run_profiled_gate(
                    _target(server.base_url),
                    policy,
                    suite,
                    VerificationProfile("no-floor", include_labels=("smoke",)),
                )
            with self.assertRaisesRegex(
                ConfigurationError, "no inference requests were sent"
            ):
                run_profiled_gate(
                    _target(server.base_url),
                    policy,
                    suite,
                    VerificationProfile(
                        "below-floor",
                        include_labels=("smoke",),
                        minimum_gate_coverage=0.5,
                    ),
                )
            self.assertEqual(server.requests, ())

    def test_expired_gate_budget_blocks_required_checks_and_all_network_calls(
        self,
    ) -> None:
        suite = (_case("case-1", "smoke"),)
        policy = Policy("profile-gate", (CHECK_GOLDEN_SUITE,))
        with LocalKServeFixture(routes_for_gate()) as server:
            with patch(
                "inferseal.application.profiled_runs._deadline",
                return_value=time.monotonic() - 1,
            ):
                report = run_profiled_gate(
                    _target(server.base_url),
                    policy,
                    suite,
                    VerificationProfile(
                        "deadline", max_duration_seconds=10.0, minimum_gate_coverage=1.0
                    ),
                )
            requests = server.requests
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.not_run_case_ids, ("case-1",))
        self.assertEqual(requests, ())
        self.assertEqual(report.inference_requests_attempted, 0)


if __name__ == "__main__":
    unittest.main()
