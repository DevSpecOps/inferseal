"""Tests for the public CLI and read-only discovery command."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from inferseal import __version__
from inferseal.cli import main
from inferseal.domain.errors import TransportError
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture
from tests.schema_assertions import assert_schema_valid
from tests.test_kserve_v2_rest import (
    routes_with_defaults,
)


class CliFoundationTests(unittest.TestCase):
    def test_no_arguments_print_help_and_succeed(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main([])
        self.assertEqual(result, 0)
        self.assertIn("usage: inferseal", output.getvalue())
        self.assertIn("discover", output.getvalue())

    def test_version_option_prints_current_version(self) -> None:
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as raised,
        ):
            main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn(__version__, output.getvalue())

    def test_unknown_option_is_an_argument_error(self) -> None:
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as raised,
        ):
            main(["--not-a-command"])
        self.assertEqual(raised.exception.code, 2)

    def test_invalid_configuration_can_emit_machine_readable_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing_target = Path(directory) / "missing-target.json"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main(
                    ["discover", "--target", str(missing_target), "--format", "json"]
                )
        self.assertEqual(exit_code, 2)
        error = json.loads(stderr.getvalue())
        self.assertEqual(error["schema_version"], "inferseal.cli-error.v1")
        self.assertEqual(error["category"], "invalid_input")
        self.assertEqual(error["exit_code"], 2)
        assert_schema_valid(self, "cli-error.v1.schema.json", error)

    def test_invalid_cli_arguments_emit_machine_readable_error_when_requested(
        self,
    ) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = main(
                [
                    "discover",
                    "--target",
                    "dummy.json",
                    "--format",
                    "json",
                    "--unknown-option",
                ]
            )
        self.assertEqual(exit_code, 2)
        error = json.loads(stderr.getvalue())
        self.assertEqual(error["category"], "invalid_input")
        self.assertIn("unrecognized arguments", error["message"])
        assert_schema_valid(self, "cli-error.v1.schema.json", error)

    def test_expected_operation_errors_emit_stable_execution_error_envelope(
        self,
    ) -> None:
        stderr = io.StringIO()
        with (
            patch(
                "inferseal.cli._run_discover",
                side_effect=TransportError("fixture transport failure"),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = main(
                ["discover", "--target", "target.json", "--format", "json"]
            )
        self.assertEqual(exit_code, 3)
        error = json.loads(stderr.getvalue())
        self.assertEqual(error["category"], "execution_error")
        self.assertEqual(error["exit_code"], 3)
        assert_schema_valid(self, "cli-error.v1.schema.json", error)

    def test_unexpected_internal_errors_emit_redacted_envelope_and_exit_five(
        self,
    ) -> None:
        stderr = io.StringIO()
        with (
            patch(
                "inferseal.cli._run_discover",
                side_effect=RuntimeError("sensitive internal implementation detail"),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = main(
                ["discover", "--target", "target.json", "--format", "json"]
            )
        self.assertEqual(exit_code, 5)
        error = json.loads(stderr.getvalue())
        self.assertEqual(error["category"], "internal_error")
        self.assertEqual(error["exit_code"], 5)
        self.assertNotIn("sensitive internal implementation detail", error["message"])
        assert_schema_valid(self, "cli-error.v1.schema.json", error)

    def test_discover_subcommand_emits_json_and_succeeds(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes_with_defaults()) as server,
        ):
            target_path = Path(directory) / "target.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main(
                    ["discover", "--target", str(target_path), "--format", "json"]
                )
        self.assertEqual(exit_code, 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["outcome"], "PASS")
        self.assertEqual(report["coverage"]["passed"], 5)
        assert_schema_valid(self, "discovery.v1.schema.json", report)

    def test_inspect_alias_uses_human_output_by_default(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes_with_defaults()) as server,
        ):
            target_path = Path(directory) / "target.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main(["inspect", "--target", str(target_path)])
        output = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertTrue(output.startswith("Discovery: PASS"))
        self.assertIn("[PASS] server.live", output)
        self.assertIn("Coverage: 5/5 passed", output)
        self.assertFalse(output.lstrip().startswith("{"))

    def test_discover_machine_output_is_opt_in(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes_with_defaults()) as server,
        ):
            target_path = Path(directory) / "target.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main(
                    ["discover", "--target", str(target_path), "--format", "json"]
                )
        self.assertEqual(exit_code, 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["outcome"], "PASS")
        self.assertEqual(report["coverage"]["passed"], 5)

    def test_discover_can_write_explicit_new_contract_draft(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes_with_defaults()) as server,
        ):
            target_path = Path(directory) / "target.json"
            output_path = Path(directory) / "contract-draft.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main(
                    [
                        "discover",
                        "--target",
                        str(target_path),
                        "--contract-out",
                        str(output_path),
                        "--format",
                        "json",
                    ]
                )
            report = json.loads(stdout.getvalue())
            contract = json.loads(output_path.read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["contract_draft"]["status"], "DRAFT")
        self.assertEqual(contract["status"], "DRAFT")
        self.assertNotIn("expected_outputs", json.dumps(contract))
        assert_schema_valid(self, "contract-draft.v1.schema.json", contract)

    def test_discover_returns_verification_failure_for_unready_target(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/models/demo-model/ready")] = FixtureResponse(status=404)
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes) as server,
        ):
            target_path = Path(directory) / "target.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main(
                    ["discover", "--target", str(target_path), "--format", "json"]
                )
        self.assertEqual(exit_code, 1)
        self.assertEqual(json.loads(stdout.getvalue())["outcome"], "FAIL")

    def test_discover_does_not_create_contract_when_metadata_is_missing(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/models/demo-model")] = FixtureResponse(status=404)
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes) as server,
        ):
            target_path = Path(directory) / "target.json"
            output_path = Path(directory) / "contract-draft.json"
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = main(
                    [
                        "discover",
                        "--target",
                        str(target_path),
                        "--contract-out",
                        str(output_path),
                        "--format",
                        "json",
                    ]
                )
        self.assertEqual(exit_code, 3)
        self.assertFalse(output_path.exists())
        self.assertIn("model metadata was not validated", stderr.getvalue())
        self.assertEqual(json.loads(stdout.getvalue())["outcome"], "FAIL")

    def test_discover_refuses_to_overwrite_an_existing_contract(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            LocalKServeFixture(routes_with_defaults()) as server,
        ):
            target_path = Path(directory) / "target.json"
            output_path = Path(directory) / "contract-draft.json"
            output_path.write_text("user data", encoding="utf-8")
            target_path.write_text(
                json.dumps(
                    {
                        "schema_version": "inferseal.target.v1",
                        "protocol": "kserve-v2-rest",
                        "base_url": server.base_url,
                        "model_name": "demo-model",
                    }
                ),
                encoding="utf-8",
            )
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main(
                    [
                        "discover",
                        "--target",
                        str(target_path),
                        "--contract-out",
                        str(output_path),
                        "--format",
                        "json",
                    ]
                )
            preserved_content = output_path.read_text(encoding="utf-8")
        self.assertEqual(exit_code, 2)
        self.assertEqual(preserved_content, "user data")
        self.assertIn("refusing to overwrite", stderr.getvalue())

    def test_missing_target_argument_is_an_argument_error(self) -> None:
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as raised,
        ):
            main(["discover"])
        self.assertEqual(raised.exception.code, 2)

    def test_invalid_target_file_returns_invalid_input_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target_path = Path(directory) / "bad.json"
            target_path.write_text("[]", encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main(
                    ["discover", "--target", str(target_path), "--format", "json"]
                )
        self.assertEqual(exit_code, 2)
        self.assertIn("invalid input", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
