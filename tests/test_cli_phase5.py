"""CLI integration tests for policy gates and offline receipt verification."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.cli import main
from tests.helpers.kserve_server import LocalKServeFixture
from tests.schema_assertions import assert_schema_valid
from tests.test_gate_receipt import (
    routes_for_gate,
    write_policy,
    write_suite,
    write_target,
)


class Phase5CliTests(unittest.TestCase):
    def test_gate_creates_receipt_and_verify_checks_it_offline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            policy_path = root / "policy.json"
            suite_path = root / "suite.jsonl"
            receipt_path = root / "receipt.json"
            write_policy(policy_path, ["endpoint.discovery", "golden.suite"])
            write_suite(suite_path)
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                gate_stdout = io.StringIO()
                with contextlib.redirect_stdout(gate_stdout):
                    gate_code = main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--suite",
                            str(suite_path),
                            "--report",
                            str(receipt_path),
                            "--format",
                            "json",
                        ]
                    )
                gate_result = json.loads(gate_stdout.getvalue())
                requests_before_verify = len(server.requests)
                verify_stdout = io.StringIO()
                with contextlib.redirect_stdout(verify_stdout):
                    verify_code = main(
                        [
                            "verify",
                            "--receipt",
                            str(receipt_path),
                            "--policy",
                            str(policy_path),
                            "--target",
                            str(target_path),
                            "--suite",
                            str(suite_path),
                            "--format",
                            "json",
                        ]
                    )
                verify_result = json.loads(verify_stdout.getvalue())
                request_count_after_verify = len(server.requests)
            self.assertEqual(gate_code, 0)
            self.assertEqual(gate_result["outcome"], "PASS")
            receipt_document = json.loads(receipt_path.read_text(encoding="utf-8"))
            assert_schema_valid(self, "gate-receipt.v1.schema.json", receipt_document)
            assert_schema_valid(self, "gate-command-result.v1.schema.json", gate_result)
            self.assertEqual(verify_code, 0)
            self.assertEqual(verify_result["outcome"], "PASS")
            assert_schema_valid(
                self, "receipt-verification.v1.schema.json", verify_result
            )
            self.assertFalse(verify_result["endpoint_contacted"])
            # Offline verification must not add another request to the server.
            self.assertEqual(request_count_after_verify, requests_before_verify)

    def test_gate_human_output_lists_each_required_check_and_skip_reason(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            policy_path = root / "policy.json"
            receipt_path = root / "receipt.json"
            write_policy(policy_path, ["endpoint.discovery", "golden.suite"])
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--report",
                            str(receipt_path),
                        ]
                    )
        output = stdout.getvalue()
        self.assertEqual(exit_code, 3)
        self.assertIn("Gate: ERROR", output)
        self.assertIn("[PASS] endpoint.discovery", output)
        self.assertIn("[SKIPPED] golden.suite", output)
        self.assertIn("No golden suite was supplied", output)
        self.assertIn("skipped=1", output)
        self.assertFalse(output.lstrip().startswith("{"))

    def test_gate_writes_fail_receipt_before_returning_fail_exit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            policy_path = root / "policy.json"
            receipt_path = root / "receipt.json"
            write_policy(policy_path, ["endpoint.discovery", "golden.suite"])
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--report",
                            str(receipt_path),
                            "--format",
                            "json",
                        ]
                    )
            result = json.loads(stdout.getvalue())
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt_was_written = receipt_path.exists()
        self.assertEqual(
            exit_code, 3
        )  # missing required golden suite -> SKIPPED -> ERROR
        self.assertEqual(result["outcome"], "ERROR")
        self.assertTrue(receipt_was_written)
        self.assertEqual(receipt["outcome"], "ERROR")

    def test_verify_tampered_receipt_returns_integrity_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            policy_path = root / "policy.json"
            suite_path = root / "suite.jsonl"
            receipt_path = root / "receipt.json"
            write_policy(policy_path, ["endpoint.discovery", "golden.suite"])
            write_suite(suite_path)
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                gate_stdout = io.StringIO()
                with contextlib.redirect_stdout(gate_stdout):
                    main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--suite",
                            str(suite_path),
                            "--report",
                            str(receipt_path),
                            "--format",
                            "json",
                        ]
                    )
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt["policy"]["policy_id"] = "tampered"
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main(
                    ["verify", "--receipt", str(receipt_path), "--format", "json"]
                )
        self.assertEqual(exit_code, 4)
        self.assertIn("SHA-256", stderr.getvalue())
        error = json.loads(stderr.getvalue())
        assert_schema_valid(self, "cli-error.v1.schema.json", error)

    def test_gate_refuses_to_overwrite_an_existing_receipt_before_network(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_path = root / "target.json"
            policy_path = root / "policy.json"
            receipt_path = root / "receipt.json"
            receipt_path.write_text("keep", encoding="utf-8")
            write_policy(policy_path, ["endpoint.discovery"])
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    exit_code = main(
                        [
                            "gate",
                            "--target",
                            str(target_path),
                            "--policy",
                            str(policy_path),
                            "--report",
                            str(receipt_path),
                            "--format",
                            "json",
                        ]
                    )
                request_count = len(server.requests)
            self.assertEqual(receipt_path.read_text(encoding="utf-8"), "keep")
        self.assertEqual(exit_code, 2)
        self.assertEqual(request_count, 0)
        self.assertIn("refusing to overwrite", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
