"""CLI integration tests for detached DSSE/in-toto signatures."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pytest

pytest.importorskip("cryptography")

from inferseal.cli import main
from tests.schema_assertions import assert_schema_valid
from tests.test_signatures import SignatureFixture, _gate_receipt


class TestDetachedSignatureCli(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="inferseal-cli-sign-")
        self.root = Path(self.temporary.name)
        self.fixture = SignatureFixture(self.root, count=2)
        self.artifact = self.root / "receipt.json"
        _gate_receipt(self.artifact)
        self.trust = self.fixture.write_trust(self.root / "trust.json", threshold=2)
        self.sidecar = self.root / "receipt.dsse.json"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_sign_and_verify_json_cli(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            sign_code = main(
                [
                    "sign",
                    "--artifact",
                    str(self.artifact),
                    "--artifact-kind",
                    "gate-receipt",
                    "--private-key",
                    str(self.fixture.private_paths[0]),
                    "--private-key",
                    str(self.fixture.private_paths[1]),
                    "--out",
                    str(self.sidecar),
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(sign_code, 0)
        sign_report = json.loads(stdout.getvalue())
        self.assertEqual(sign_report["operation"], "sign")
        self.assertEqual(sign_report["signature_count"], 2)
        assert_schema_valid(
            self, "signature-operation-report.v1.schema.json", sign_report
        )
        self.assertTrue(self.sidecar.is_file())

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            verify_code = main(
                [
                    "verify-signature",
                    "--artifact",
                    str(self.artifact),
                    "--artifact-kind",
                    "gate-receipt",
                    "--signature",
                    str(self.sidecar),
                    "--trust-policy",
                    str(self.trust),
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(verify_code, 0)
        verify_report = json.loads(stdout.getvalue())
        self.assertEqual(verify_report["operation"], "verify")
        self.assertEqual(verify_report["threshold"], 2)
        self.assertEqual(verify_report["distinct_trusted_key_count"], 2)
        assert_schema_valid(
            self, "signature-operation-report.v1.schema.json", verify_report
        )

    def test_cli_never_overwrites_existing_sidecar(self) -> None:
        self.sidecar.write_text("existing operator content", encoding="utf-8")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = main(
                [
                    "sign",
                    "--artifact",
                    str(self.artifact),
                    "--artifact-kind",
                    "gate-receipt",
                    "--private-key",
                    str(self.fixture.private_paths[0]),
                    "--out",
                    str(self.sidecar),
                ]
            )
        self.assertEqual(result, 2)
        self.assertIn("already exists", stderr.getvalue())
        self.assertEqual(
            self.sidecar.read_text(encoding="utf-8"), "existing operator content"
        )

    def test_verify_cli_reports_tampering_as_integrity_error(self) -> None:
        sidecar = self.root / "valid.dsse.json"
        from inferseal.evidence.signatures import sign_evidence_artifact

        sign_evidence_artifact(
            self.artifact,
            artifact_kind="gate-receipt",
            private_key_paths=(
                self.fixture.private_paths[0],
                self.fixture.private_paths[1],
            ),
            output_path=sidecar,
        )
        raw = self.artifact.read_bytes()
        self.artifact.write_bytes(raw[:-1] + bytes((raw[-1] ^ 1,)))
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = main(
                [
                    "verify-signature",
                    "--artifact",
                    str(self.artifact),
                    "--artifact-kind",
                    "gate-receipt",
                    "--signature",
                    str(sidecar),
                    "--trust-policy",
                    str(self.trust),
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(result, 4)
        diagnostic = json.loads(stderr.getvalue())
        self.assertEqual(diagnostic["category"], "integrity_error")
        self.assertNotIn("private", json.dumps(diagnostic).lower())

    def test_encrypted_key_passphrase_is_environment_only(self) -> None:
        from cryptography.hazmat.primitives import serialization

        encrypted = self.root / "encrypted.pem"
        encrypted.write_bytes(
            self.fixture.private_keys[0].private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.BestAvailableEncryption(b"temporary-cli-secret"),
            )
        )
        if encrypted.stat().st_mode & 0o777 != 0o600 and __import__("os").name != "nt":
            encrypted.chmod(0o600)
        stdout = io.StringIO()
        with (
            contextlib.redirect_stdout(stdout),
            pytest.MonkeyPatch.context() as monkeypatch,
        ):
            monkeypatch.setenv("INFERSEAL_CLI_TEST_PASSWORD", "temporary-cli-secret")
            result = main(
                [
                    "sign",
                    "--artifact",
                    str(self.artifact),
                    "--artifact-kind",
                    "gate-receipt",
                    "--private-key",
                    str(encrypted),
                    "--password-env",
                    "INFERSEAL_CLI_TEST_PASSWORD",
                    "--out",
                    str(self.sidecar),
                    "--format",
                    "json",
                ]
            )
        self.assertEqual(result, 0)
        self.assertNotIn("temporary-cli-secret", stdout.getvalue())
        self.assertNotIn(str(encrypted), stdout.getvalue())


def _main() -> None:
    raise SystemExit(pytest.main([__file__]))


if __name__ == "__main__":
    _main()
