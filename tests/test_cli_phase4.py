"""CLI integration tests for Phase 4 benchmark and comparison commands."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.cli import main
from inferseal.configuration.suite_loader import SUITE_SCHEMA
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.schema_assertions import assert_schema_valid
from tests.test_kserve_v2_rest import MODEL_METADATA, routes_with_defaults


def write_target(path: Path, base_url: str) -> None:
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


def suite_file(path: Path) -> None:
    header = {"schema_version": SUITE_SCHEMA}
    case = {
        "case_id": "cli-phase4-case",
        "inputs": [
            {
                "name": "input-0",
                "datatype": "FP32",
                "shape": [1, 4],
                "data": [0.1, 0.2, 0.3, 0.4],
            }
        ],
        "expected_outputs": [
            {
                "name": "output-0",
                "datatype": "FP32",
                "shape": [1, 2],
                "data": [0.5, 1.0],
            }
        ],
    }
    path.write_text(
        json.dumps(header) + "\n" + json.dumps(case) + "\n", encoding="utf-8"
    )


def inference_response(
    request: RecordedRequest, values: list[float]
) -> dict[str, object]:
    request_document = json.loads(request.body.decode("utf-8"))
    return {
        "id": request_document["id"],
        "model_name": "demo-model",
        "outputs": [
            {
                "name": "output-0",
                "datatype": "FP32",
                "shape": [1, 2],
                "data": values,
            }
        ],
    }


def routes_with_inference(
    values: list[float],
) -> dict[tuple[str, str], FixtureResponse]:
    routes = routes_with_defaults()
    routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=MODEL_METADATA)
    routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
        body=lambda request: inference_response(request, values)
    )
    return routes


class Phase4CliTests(unittest.TestCase):
    def test_benchmark_command_emits_report_and_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as server:
                write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "benchmark",
                            "--target",
                            str(target_path),
                            "--suite",
                            str(golden_path),
                            "--requests",
                            "2",
                            "--warmup",
                            "1",
                            "--format",
                            "json",
                        ]
                    )
                report = json.loads(stdout.getvalue())
                post_count = sum(item.method == "POST" for item in server.requests)
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["outcome"], "PASS")
        self.assertEqual(report["requests"]["warmup_completed"], 1)
        self.assertEqual(report["requests"]["samples_completed"], 2)
        assert_schema_valid(self, "benchmark-report.v1.schema.json", report)
        self.assertEqual(post_count, 3)

    def test_benchmark_command_maps_invalid_budget_to_exit_code_two(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as server:
                write_target(target_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "benchmark",
                            "--target",
                            str(target_path),
                            "--suite",
                            str(golden_path),
                            "--requests",
                            "0",
                        ]
                    )
        self.assertEqual(exit_code, 2)
        self.assertIn("invalid input", stderr.getvalue())

    def test_benchmark_command_rejects_missing_case_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as server:
                write_target(target_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "benchmark",
                            "--target",
                            str(target_path),
                            "--suite",
                            str(golden_path),
                            "--case-id",
                            "does-not-exist",
                            "--format",
                            "json",
                        ]
                    )
        self.assertEqual(exit_code, 2)
        self.assertIn("was not found", stderr.getvalue())

    def test_compare_limits_terminal_details_but_preserves_full_json_report(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            golden_path = root / "suite.jsonl"
            report_path = root / "comparison-report.json"
            suite_file(golden_path)
            with (
                LocalKServeFixture(routes_with_inference([0.5, 1.0])) as baseline,
                LocalKServeFixture(routes_with_inference([0.6, 1.0])) as candidate,
            ):
                write_target(baseline_path, baseline.base_url)
                write_target(candidate_path, candidate.base_url)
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
                            str(golden_path),
                            "--report",
                            str(report_path),
                            "--max-mismatch-examples",
                            "0",
                        ]
                    )
            complete_report = json.loads(report_path.read_text(encoding="utf-8"))
            terminal_output = stdout.getvalue()
        self.assertEqual(exit_code, 1)
        self.assertIn("additional tensor detail(s)", terminal_output)
        self.assertEqual(complete_report["summary"]["failed"], 1)
        self.assertEqual(len(complete_report["cases"][0]["differences"]), 1)
        self.assertEqual(
            complete_report["cases"][0]["differences"][0]["mismatch_count"], 1
        )
        assert_schema_valid(self, "comparison-report.v1.schema.json", complete_report)

    def test_mismatch_limit_requires_full_report_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as baseline:
                write_target(baseline_path, baseline.base_url)
                write_target(candidate_path, baseline.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "compare",
                            "--baseline-target",
                            str(baseline_path),
                            "--candidate-target",
                            str(candidate_path),
                            "--suite",
                            str(golden_path),
                            "--max-mismatch-examples",
                            "1",
                            "--format",
                            "json",
                        ]
                    )
        self.assertEqual(exit_code, 2)
        self.assertIn("requires --report", stderr.getvalue())

    def test_compare_maps_non_finite_tolerance_to_invalid_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as server:
                write_target(baseline_path, server.base_url)
                write_target(candidate_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "compare",
                            "--baseline-target",
                            str(baseline_path),
                            "--candidate-target",
                            str(candidate_path),
                            "--suite",
                            str(golden_path),
                            "--atol",
                            "nan",
                            "--format",
                            "json",
                        ]
                    )
        self.assertEqual(exit_code, 2)
        self.assertIn("non-negative finite", stderr.getvalue())

    def test_compare_report_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            golden_path = root / "suite.jsonl"
            report_path = root / "comparison-report.json"
            report_path.write_text("keep", encoding="utf-8")
            suite_file(golden_path)
            with LocalKServeFixture(routes_with_inference([0.5, 1.0])) as server:
                write_target(baseline_path, server.base_url)
                write_target(candidate_path, server.base_url)
                stderr = io.StringIO()
                before_requests = len(server.requests)
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "compare",
                            "--baseline-target",
                            str(baseline_path),
                            "--candidate-target",
                            str(candidate_path),
                            "--suite",
                            str(golden_path),
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                preserved_content = report_path.read_text(encoding="utf-8")
                after_requests = len(server.requests)
        self.assertEqual(exit_code, 2)
        self.assertEqual(preserved_content, "keep")
        self.assertEqual(after_requests, before_requests)
        self.assertIn("refusing to overwrite", stderr.getvalue())

    def test_compare_command_emits_differential_failure_and_exit_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_path = root / "baseline.json"
            candidate_path = root / "candidate.json"
            golden_path = root / "suite.jsonl"
            suite_file(golden_path)
            with (
                LocalKServeFixture(routes_with_inference([0.5, 1.0])) as baseline,
                LocalKServeFixture(routes_with_inference([0.6, 1.0])) as candidate,
            ):
                write_target(baseline_path, baseline.base_url)
                write_target(candidate_path, candidate.base_url)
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
                            str(golden_path),
                            "--atol",
                            "0.001",
                            "--format",
                            "json",
                        ]
                    )
                report = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(report["outcome"], "FAIL")
        self.assertEqual(report["cases"][0]["classification"], "numeric-divergence")


if __name__ == "__main__":
    unittest.main()
