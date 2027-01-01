"""CLI integration tests for Phase 3 contract and golden-test commands."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.application.contract_lock import load_contract_lock
from inferseal.cli import main
from inferseal.configuration.suite_loader import SUITE_SCHEMA
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture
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


class Phase3CliTests(unittest.TestCase):
    def test_contract_freeze_and_diff_commands(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock_path = root / "contract.lock.json"
            with LocalKServeFixture(routes_with_defaults()) as server:
                target_path = root / "target.json"
                write_target(target_path, server.base_url)
                freeze_stdout = io.StringIO()
                with contextlib.redirect_stdout(freeze_stdout):
                    freeze_code = main(
                        [
                            "contract",
                            "freeze",
                            "--target",
                            str(target_path),
                            "--out",
                            str(lock_path),
                            "--format",
                            "json",
                        ]
                    )
                diff_stdout = io.StringIO()
                with contextlib.redirect_stdout(diff_stdout):
                    diff_code = main(
                        [
                            "contract",
                            "diff",
                            "--target",
                            str(target_path),
                            "--lock",
                            str(lock_path),
                            "--format",
                            "json",
                        ]
                    )
            self.assertEqual(freeze_code, 0)
            self.assertEqual(diff_code, 0)
            freeze_result = json.loads(freeze_stdout.getvalue())
            diff_result = json.loads(diff_stdout.getvalue())
            lock_document = json.loads(lock_path.read_text(encoding="utf-8"))
            self.assertEqual(freeze_result["status"], "LOCKED")
            self.assertEqual(diff_result["classification"], "compatible")
            assert_schema_valid(
                self, "contract-freeze-result.v1.schema.json", freeze_result
            )
            assert_schema_valid(self, "contract-lock.v1.schema.json", lock_document)
            assert_schema_valid(self, "contract-diff.v1.schema.json", diff_result)
            self.assertEqual(
                load_contract_lock(lock_path).signature.model_name, "demo-model"
            )

    def test_contract_diff_returns_failure_for_breaking_input_change(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock_path = root / "contract.lock.json"
            target_path = root / "target.json"
            with LocalKServeFixture(routes_with_defaults()) as server:
                write_target(target_path, server.base_url)
                freeze_stdout = io.StringIO()
                with contextlib.redirect_stdout(freeze_stdout):
                    freeze_code = main(
                        [
                            "contract",
                            "freeze",
                            "--target",
                            str(target_path),
                            "--out",
                            str(lock_path),
                            "--format",
                            "json",
                        ]
                    )
            changed = dict(MODEL_METADATA)
            changed["inputs"] = [
                {"name": "input-0", "datatype": "FP64", "shape": [-1, 4]}
            ]
            changed_routes = routes_with_defaults()
            changed_routes[("GET", "/v2/models/demo-model")] = FixtureResponse(
                body=changed
            )
            with LocalKServeFixture(changed_routes) as server:
                write_target(target_path, server.base_url)
                diff_stdout = io.StringIO()
                with contextlib.redirect_stdout(diff_stdout):
                    diff_code = main(
                        [
                            "contract",
                            "diff",
                            "--target",
                            str(target_path),
                            "--lock",
                            str(lock_path),
                            "--format",
                            "json",
                        ]
                    )
            diff_report = json.loads(diff_stdout.getvalue())
        self.assertEqual(freeze_code, 0)
        self.assertEqual(diff_code, 1)
        self.assertEqual(diff_report["classification"], "breaking")
        self.assertEqual(diff_report["outcome"], "FAIL")
        assert_schema_valid(self, "contract-diff.v1.schema.json", diff_report)

    def test_contract_freeze_refuses_to_replace_existing_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock_path = root / "lock.json"
            lock_path.write_text("preserve", encoding="utf-8")
            with LocalKServeFixture(routes_with_defaults()) as server:
                target_path = root / "target.json"
                write_target(target_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = main(
                        [
                            "contract",
                            "freeze",
                            "--target",
                            str(target_path),
                            "--out",
                            str(lock_path),
                            "--format",
                            "json",
                        ]
                    )
            self.assertEqual(code, 2)
            self.assertEqual(lock_path.read_text(encoding="utf-8"), "preserve")
            self.assertIn("refusing to overwrite", stderr.getvalue())

    def test_test_command_executes_one_golden_case(self) -> None:
        model = {
            "name": "demo-model",
            "platform": "onnxruntime_onnx",
            "inputs": [{"name": "input-0", "datatype": "FP32", "shape": [-1, 4]}],
            "outputs": [{"name": "output-0", "datatype": "FP32", "shape": [-1, 2]}],
        }
        routes = routes_with_defaults()
        routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=model)
        routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
            body={
                "id": "case-cli",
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
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            suite_path = root / "golden.jsonl"
            with LocalKServeFixture(routes) as server:
                write_target(target_path, server.base_url)
                suite = {
                    "schema_version": SUITE_SCHEMA,
                }
                case = {
                    "case_id": "case-cli",
                    "inputs": [
                        {
                            "name": "input-0",
                            "datatype": "FP32",
                            "shape": [1, 4],
                            "data": [1.0, 2.0, 3.0, 4.0],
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
                suite_path.write_text(
                    json.dumps(suite) + "\n" + json.dumps(case) + "\n",
                    encoding="utf-8",
                )
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = main(
                        [
                            "test",
                            "--target",
                            str(target_path),
                            "--suite",
                            str(suite_path),
                            "--format",
                            "json",
                        ]
                    )
            report = json.loads(stdout.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(report["outcome"], "PASS")
        self.assertEqual(report["summary"]["passed"], 1)
        self.assertEqual(report["summary"]["comparison_performed"], 1)
        assert_schema_valid(self, "golden-test-report.v1.schema.json", report)


if __name__ == "__main__":
    unittest.main()
