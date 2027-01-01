"""CLI integration tests for deterministic capsule export, offline verify and replay."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from inferseal.application.contract_lock import write_contract_lock
from inferseal.cli import main
from inferseal.configuration.suite_loader import SUITE_SCHEMA
from inferseal.evidence.input_fingerprints import policy_document
from tests.helpers.kserve_server import LocalKServeFixture
from tests.schema_assertions import assert_schema_valid
from tests.test_capsules import sample_policy
from tests.test_replay import lock as replay_contract_lock
from tests.test_replay import routes
from tests.test_replay import suite as replay_suite


def write_suite(path: Path) -> None:
    header = {"schema_version": SUITE_SCHEMA}
    lines = [json.dumps(header, separators=(",", ":"))]
    for case in replay_suite():
        item: dict[str, object] = {
            "case_id": case.case_id,
            "inputs": [tensor.to_dict() for tensor in case.inputs],
            "labels": list(case.labels),
        }
        if case.expected_outputs is not None:
            item["expected_outputs"] = [
                tensor.to_dict() for tensor in case.expected_outputs
            ]
        if case.atol is not None:
            item["atol"] = case.atol
        if case.rtol is not None:
            item["rtol"] = case.rtol
        lines.append(json.dumps(item, separators=(",", ":")))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_policy(path: Path) -> None:
    path.write_text(json.dumps(policy_document(sample_policy())), encoding="utf-8")


def write_contract_lock_file(path: Path) -> None:
    write_contract_lock(path, replay_contract_lock().signature)


def write_target(path: Path, base_url: str) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "inferseal.target.v1",
                "protocol": "kserve-v2-rest",
                "base_url": base_url,
                "model_name": "replay-model",
            }
        ),
        encoding="utf-8",
    )


class Phase6CliTests(unittest.TestCase):
    def _create_export_inputs(self, root: Path) -> tuple[Path, Path, Path]:
        suite_path = root / "suite.jsonl"
        policy_path = root / "policy.json"
        lock_path = root / "contract.lock.json"
        write_suite(suite_path)
        write_policy(policy_path)
        write_contract_lock_file(lock_path)
        return suite_path, policy_path, lock_path

    def test_capsule_export_and_verify_cli(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suite_path, policy_path, lock_path = self._create_export_inputs(root)
            capsule_path = root / "case.iscapsule"
            export_stdout = io.StringIO()
            with contextlib.redirect_stdout(export_stdout):
                export_code = main(
                    [
                        "capsule",
                        "export",
                        "--suite",
                        str(suite_path),
                        "--case-id",
                        "replay-case-1",
                        "--policy",
                        str(policy_path),
                        "--contract-lock",
                        str(lock_path),
                        "--out",
                        str(capsule_path),
                        "--format",
                        "json",
                    ]
                )
            verify_stdout = io.StringIO()
            with (
                patch(
                    "inferseal.transport.http_client.HttpTransport.get",
                    side_effect=AssertionError("capsule verify must be offline"),
                ),
                contextlib.redirect_stdout(verify_stdout),
            ):
                verify_code = main(
                    ["capsule", "verify", str(capsule_path), "--format", "json"]
                )
            export_result = json.loads(export_stdout.getvalue())
            verify_result = json.loads(verify_stdout.getvalue())
            with zipfile.ZipFile(capsule_path, "r") as archive:
                manifest = json.loads(archive.read("manifest.json"))
        self.assertEqual(export_code, 0)
        self.assertEqual(verify_code, 0)
        self.assertEqual(export_result["outcome"], "PASS")
        assert_schema_valid(self, "capsule-export-result.v1.schema.json", export_result)
        assert_schema_valid(self, "capsule-manifest.v1.schema.json", manifest)
        self.assertEqual(verify_result["outcome"], "PASS")
        self.assertFalse(verify_result["endpoint_contacted"])
        assert_schema_valid(self, "capsule-verification.v1.schema.json", verify_result)

    def test_replay_cli_uses_explicit_target_and_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suite_path, policy_path, lock_path = self._create_export_inputs(root)
            capsule_path = root / "replay.iscapsule"
            target_path = root / "target.json"
            report_path = root / "replay.json"
            export_code = main(
                [
                    "capsule",
                    "export",
                    "--suite",
                    str(suite_path),
                    "--case-id",
                    "replay-case-1",
                    "--policy",
                    str(policy_path),
                    "--contract-lock",
                    str(lock_path),
                    "--out",
                    str(capsule_path),
                    "--format",
                    "json",
                ]
            )
            with LocalKServeFixture(routes()) as server:
                write_target(target_path, server.base_url)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    replay_code = main(
                        [
                            "replay",
                            "--capsule",
                            str(capsule_path),
                            "--target",
                            str(target_path),
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                request_methods = [item.method for item in server.requests]
                result = json.loads(stdout.getvalue())
            report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(export_code, 0)
        self.assertEqual(replay_code, 0)
        self.assertEqual(result["outcome"], "PASS")
        self.assertEqual(report["outcome"], "PASS")
        assert_schema_valid(self, "capsule-replay-report.v1.schema.json", report)
        self.assertEqual(request_methods.count("POST"), 1)

    def test_capsule_verify_maps_tampering_to_integrity_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suite_path, policy_path, lock_path = self._create_export_inputs(root)
            capsule_path = root / "tamper.iscapsule"
            export_code = main(
                [
                    "capsule",
                    "export",
                    "--suite",
                    str(suite_path),
                    "--case-id",
                    "replay-case-1",
                    "--policy",
                    str(policy_path),
                    "--contract-lock",
                    str(lock_path),
                    "--out",
                    str(capsule_path),
                    "--format",
                    "json",
                ]
            )
            raw = bytearray(capsule_path.read_bytes())
            raw[-10] ^= 0x01
            capsule_path.write_bytes(raw)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                verify_code = main(
                    ["capsule", "verify", str(capsule_path), "--format", "json"]
                )
        self.assertEqual(export_code, 0)
        self.assertEqual(verify_code, 4)
        self.assertIn("integrity verification failed", stderr.getvalue())

    def test_replay_refuses_existing_report_before_network(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suite_path, policy_path, lock_path = self._create_export_inputs(root)
            capsule_path = root / "replay.iscapsule"
            target_path = root / "target.json"
            report_path = root / "replay.json"
            report_path.write_text("preserve", encoding="utf-8")
            self.assertEqual(
                main(
                    [
                        "capsule",
                        "export",
                        "--suite",
                        str(suite_path),
                        "--case-id",
                        "replay-case-1",
                        "--policy",
                        str(policy_path),
                        "--contract-lock",
                        str(lock_path),
                        "--out",
                        str(capsule_path),
                        "--format",
                        "json",
                    ]
                ),
                0,
            )
            with LocalKServeFixture(routes()) as server:
                write_target(target_path, server.base_url)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = main(
                        [
                            "replay",
                            "--capsule",
                            str(capsule_path),
                            "--target",
                            str(target_path),
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
                request_count = len(server.requests)
                preserved = report_path.read_text(encoding="utf-8")
        self.assertEqual(code, 2)
        self.assertEqual(request_count, 0)
        self.assertEqual(preserved, "preserve")
        self.assertIn("refusing to overwrite", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
