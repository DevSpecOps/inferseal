"""Policy-driven gate, coverage ledger and offline receipt verification tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from inferseal.application.contract_lock import write_contract_lock
from inferseal.application.gate import (
    CHECK_CONTRACT_LOCK,
    CHECK_ENDPOINT_DISCOVERY,
    CHECK_GOLDEN_SUITE,
    CHECK_LATENCY_BENCHMARK,
    run_gate,
)
from inferseal.configuration.policy_loader import load_policy
from inferseal.configuration.suite_loader import load_test_suite
from inferseal.configuration.target import (
    BinaryTargetConfig,
    GrpcTargetConfig,
    TargetConfig,
    load_target_config,
)
from inferseal.domain.errors import ConfigurationError, IntegrityError
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.policy import Policy
from inferseal.evidence.receipt_verifier import verify_gate_receipt
from inferseal.evidence.report_writer import write_json_report
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture
from tests.schema_assertions import assert_schema_valid
from tests.test_benchmarking import benchmark_case, benchmark_routes
from tests.test_kserve_v2_rest import routes_with_defaults


def target(base_url: str, **kwargs: object) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="demo-model", **kwargs)


def write_target(path: Path, base_url: str, *, auth_env: str | None = None) -> None:
    document: dict[str, object] = {
        "schema_version": "inferseal.target.v1",
        "protocol": "kserve-v2-rest",
        "base_url": base_url,
        "model_name": "demo-model",
    }
    if auth_env is not None:
        document["auth_env"] = auth_env
    path.write_text(json.dumps(document), encoding="utf-8")


def write_policy(
    path: Path,
    required_checks: list[str],
    *,
    skipped: str = "ERROR",
    unsupported: str = "ERROR",
    minimum_samples: int = 30,
) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "inferseal.policy.v1",
                "policy_id": "receipt-test",
                "required_checks": required_checks,
                "atol": 0.0,
                "rtol": 0.0,
                "minimum_benchmark_samples": minimum_samples,
                "unsupported_check_behavior": unsupported,
                "skipped_check_behavior": skipped,
            }
        ),
        encoding="utf-8",
    )


def write_suite(path: Path, *, case_id: str = "case-1") -> None:
    header = {"schema_version": "inferseal.suite.v1"}
    case_document = {
        "case_id": case_id,
        "inputs": [{"name": "x", "datatype": "FP32", "shape": [1], "data": [2.0]}],
        "expected_outputs": [
            {"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}
        ],
    }
    path.write_text(
        json.dumps(header) + "\n" + json.dumps(case_document) + "\n",
        encoding="utf-8",
    )


def routes_for_gate() -> dict[tuple[str, str], FixtureResponse]:
    metadata = {
        "name": "demo-model",
        "platform": "onnxruntime_onnx",
        "inputs": [{"name": "x", "datatype": "FP32", "shape": [-1]}],
        "outputs": [{"name": "y", "datatype": "FP32", "shape": [-1]}],
    }
    routes = routes_with_defaults()
    routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=metadata)
    routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
        body={
            "id": "case-1",
            "model_name": "demo-model",
            "outputs": [{"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}],
        }
    )
    return routes


class GatePolicyTests(unittest.TestCase):
    def test_policy_default_behavior_is_fail_closed(self) -> None:
        policy = Policy(policy_id="secure", required_checks=(CHECK_ENDPOINT_DISCOVERY,))
        self.assertEqual(policy.skipped_check_behavior, "ERROR")
        self.assertEqual(policy.unsupported_check_behavior, "ERROR")

    def test_policy_rejects_unknown_behavior_values(self) -> None:
        for field in ("skipped_check_behavior", "unsupported_check_behavior"):
            with self.subTest(field=field):
                kwargs = {field: "IGNORE"}
                with self.assertRaisesRegex(Exception, "must be 'ERROR' or 'FAIL'"):
                    Policy(
                        policy_id="invalid-policy",
                        required_checks=(CHECK_ENDPOINT_DISCOVERY,),
                        **kwargs,
                    )

    def test_gate_requires_exact_coverage_for_pass(self) -> None:
        with LocalKServeFixture(routes_for_gate()) as server:
            report = run_gate(
                target(server.base_url),
                Policy(
                    policy_id="complete",
                    required_checks=(CHECK_ENDPOINT_DISCOVERY, CHECK_GOLDEN_SUITE),
                ),
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.coverage.required_total, 2)
        self.assertEqual(report.coverage.passed, 1)
        self.assertEqual(report.coverage.skipped, 1)
        receipt = report.to_receipt()
        states = [row["state"] for row in receipt["coverage"]["ledger"]]
        self.assertEqual(states, ["PASS", "SKIPPED"])
        self.assertTrue(receipt["coverage"]["ledger"][1]["reason"])

    def test_skip_behavior_can_be_policy_defined_as_fail(self) -> None:
        with LocalKServeFixture(routes_for_gate()) as server:
            report = run_gate(
                target(server.base_url),
                Policy(
                    policy_id="skip-fails",
                    required_checks=(CHECK_ENDPOINT_DISCOVERY, CHECK_GOLDEN_SUITE),
                    skipped_check_behavior="FAIL",
                ),
            )
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(report.coverage.skipped, 1)

    def test_unknown_required_check_uses_policy_unsupported_behavior(self) -> None:
        target_config = target("http://127.0.0.1:8000")
        for behavior, expected in (
            ("ERROR", GateOutcome.ERROR),
            ("FAIL", GateOutcome.FAIL),
        ):
            with self.subTest(behavior=behavior):
                report = run_gate(
                    target_config,
                    Policy(
                        policy_id=f"unsupported-{behavior.lower()}",
                        required_checks=("future.check.v9",),
                        unsupported_check_behavior=behavior,
                    ),
                )
                self.assertEqual(report.outcome, expected)
                self.assertEqual(report.results[0].diagnostic_code, "CHECK_UNSUPPORTED")

    def test_operator_skip_is_explicit_and_never_treated_as_pass(self) -> None:
        with LocalKServeFixture(routes_for_gate()) as server:
            report = run_gate(
                target(server.base_url),
                Policy(
                    policy_id="operator-skip",
                    required_checks=(CHECK_ENDPOINT_DISCOVERY,),
                ),
                skip_checks=(CHECK_ENDPOINT_DISCOVERY,),
            )
            self.assertEqual(server.requests, ())
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.coverage.skipped, 1)

    def test_unsupported_policy_behavior_is_validated_when_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / "policy.json"
            write_policy(policy_path, [CHECK_ENDPOINT_DISCOVERY], unsupported="SKIP")
            with self.assertRaises(ConfigurationError):
                load_policy(policy_path)

    def test_contract_lock_check_uses_live_signature_and_lock(self) -> None:
        from inferseal.domain.model_signature import ModelSignature
        from inferseal.domain.tensors import TensorMetadata

        signature = ModelSignature(
            model_name="demo-model",
            model_version=None,
            platform="onnxruntime_onnx",
            inputs=(TensorMetadata("x", "FP32", (-1,)),),
            outputs=(TensorMetadata("y", "FP32", (-1,)),),
        )
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "contract.lock.json"
            write_contract_lock(lock_path, signature)
            with LocalKServeFixture(routes_for_gate()) as server:
                report = run_gate(
                    target(server.base_url),
                    Policy(
                        policy_id="contract", required_checks=(CHECK_CONTRACT_LOCK,)
                    ),
                    contract_lock_path=lock_path,
                )
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.coverage.passed, 1)
        self.assertIsNotNone(report.fingerprints["contract_lock_sha256"])

    def test_benchmark_minimum_sample_threshold_is_fail_closed(self) -> None:
        with LocalKServeFixture(benchmark_routes()) as server:
            report = run_gate(
                target(server.base_url),
                Policy(
                    policy_id="minimum-samples",
                    required_checks=(CHECK_LATENCY_BENCHMARK,),
                    minimum_benchmark_samples=3,
                ),
                suite=(benchmark_case(),),
                benchmark_requests=2,
                benchmark_warmups=0,
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(
            report.results[0].diagnostic_code, "BENCHMARK_SAMPLE_MINIMUM_NOT_MET"
        )
        self.assertEqual(report.coverage.errored, 1)


class ReceiptTests(unittest.TestCase):
    def _create_receipt(
        self, root: Path
    ) -> tuple[Path, Path, Path, Path, dict[str, object]]:
        policy_path = root / "policy.json"
        target_path = root / "target.json"
        suite_path = root / "suite.jsonl"
        receipt_path = root / "gate-receipt.json"
        write_policy(
            policy_path,
            [CHECK_ENDPOINT_DISCOVERY, CHECK_GOLDEN_SUITE],
        )
        write_suite(suite_path)
        with LocalKServeFixture(routes_for_gate()) as server:
            write_target(target_path, server.base_url)
            policy = load_policy(policy_path)
            config = load_target_config(target_path)
            suite = load_test_suite(suite_path)
            report = run_gate(config, policy, suite=suite)
        receipt = report.to_receipt()
        write_json_report(receipt_path, receipt)
        return receipt_path, policy_path, target_path, suite_path, receipt

    def test_receipt_round_trip_and_offline_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path, policy_path, target_path, suite_path, receipt = (
                self._create_receipt(root)
            )
            with patch(
                "inferseal.transport.http_client.HttpTransport.get",
                side_effect=AssertionError("offline verifier attempted network I/O"),
            ):
                verification = verify_gate_receipt(
                    receipt_path,
                    policy_path=policy_path,
                    target_path=target_path,
                    suite_path=suite_path,
                )
        self.assertEqual(receipt["outcome"], "PASS")
        self.assertEqual(verification["outcome"], "PASS")
        self.assertFalse(verification["endpoint_contacted"])
        self.assertEqual(
            set(verification["verified_artifacts"]),
            {"policy_sha256", "target_config_sha256", "suite_sha256"},
        )
        assert_schema_valid(self, "gate-receipt.v1.schema.json", receipt)
        assert_schema_valid(self, "receipt-verification.v1.schema.json", verification)

    def test_receipt_has_required_coverage_and_no_secret_values(self) -> None:
        config = target(
            "https://inference.example.invalid",
            auth_env="INFERSEAL_SECRET_TOKEN",
            ca_bundle="/etc/secrets/ca.pem",
        )
        report = run_gate(
            config,
            Policy(policy_id="redaction", required_checks=("future.check",)),
        )
        receipt = report.to_receipt()
        serialized = json.dumps(receipt)
        self.assertEqual(receipt["coverage"]["required_total"], 1)
        self.assertEqual(len(receipt["coverage"]["ledger"]), 1)
        self.assertTrue(receipt["target"]["authentication_configured"])
        self.assertNotIn("INFERSEAL_SECRET_TOKEN", serialized)
        self.assertNotIn("do-not-store-this-secret", serialized)
        self.assertNotIn("/etc/secrets/ca.pem", serialized)

    def test_transport_targets_use_receipt_v2_and_verify_offline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy_path = root / "policy.json"
            write_policy(policy_path, [CHECK_ENDPOINT_DISCOVERY])
            target_documents = (
                (
                    BinaryTargetConfig(
                        base_url="http://127.0.0.1:1", model_name="demo-model"
                    ),
                    {
                        "schema_version": "inferseal.target.v2",
                        "protocol": "kserve-v2-rest",
                        "base_url": "http://127.0.0.1:1",
                        "model_name": "demo-model",
                        "tensor_data_format": "binary",
                    },
                    "inferseal.target-fingerprint.v2",
                ),
                (
                    GrpcTargetConfig(
                        base_url="http://127.0.0.1:1",
                        model_name="demo-model",
                        connect_timeout_seconds=0.1,
                        read_timeout_seconds=0.1,
                    ),
                    {
                        "schema_version": "inferseal.target.v3",
                        "protocol": "kserve-v2-grpc",
                        "base_url": "http://127.0.0.1:1",
                        "model_name": "demo-model",
                        "connect_timeout_seconds": 0.1,
                        "read_timeout_seconds": 0.1,
                    },
                    "inferseal.target-fingerprint.v3",
                ),
            )
            for index, (config, document, fingerprint_version) in enumerate(
                target_documents
            ):
                with self.subTest(protocol=config.protocol):
                    target_path = root / f"target-{index}.json"
                    receipt_path = root / f"receipt-{index}.json"
                    target_path.write_text(json.dumps(document), encoding="utf-8")
                    report = run_gate(
                        config,
                        Policy(
                            policy_id=f"transport-receipt-{index}",
                            required_checks=(CHECK_ENDPOINT_DISCOVERY,),
                        ),
                    )
                    receipt = report.to_receipt()
                    self.assertEqual(
                        receipt["schema_version"], "inferseal.gate-receipt.v2"
                    )
                    self.assertEqual(
                        receipt["target"]["schema_version"], fingerprint_version
                    )
                    assert_schema_valid(self, "gate-receipt.v2.schema.json", receipt)
                    write_json_report(receipt_path, receipt)
                    verified = verify_gate_receipt(
                        receipt_path,
                        target_path=target_path,
                    )
                    self.assertEqual(verified["outcome"], "PASS")
                    self.assertEqual(
                        set(verified["verified_artifacts"]), {"target_config_sha256"}
                    )

    def test_verifier_rejects_unknown_receipt_schema_major_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path, _, _, _, _ = self._create_receipt(root)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt["schema_version"] = "inferseal.gate-receipt.v3"
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            with self.assertRaisesRegex(
                IntegrityError, "schema_version is not supported"
            ):
                verify_gate_receipt(receipt_path)

    def test_receipt_self_hash_detects_any_content_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path, _, _, _, _ = self._create_receipt(root)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt["inferseal"]["version"] = "tampered-version"
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            with self.assertRaisesRegex(IntegrityError, "SHA-256"):
                verify_gate_receipt(receipt_path)

    def test_offline_verifier_detects_changed_original_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path, policy_path, target_path, suite_path, _ = (
                self._create_receipt(root)
            )
            write_suite(suite_path, case_id="changed-case")
            with self.assertRaisesRegex(
                IntegrityError, "does not match receipt fingerprint"
            ):
                verify_gate_receipt(
                    receipt_path,
                    policy_path=policy_path,
                    target_path=target_path,
                    suite_path=suite_path,
                )

    def test_receipt_integrity_verification_preserves_recorded_fail_outcome(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy_path = root / "policy.json"
            target_path = root / "target.json"
            receipt_path = root / "receipt.json"
            write_policy(
                policy_path,
                [CHECK_ENDPOINT_DISCOVERY, CHECK_GOLDEN_SUITE],
                skipped="FAIL",
            )
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                report = run_gate(
                    load_target_config(target_path),
                    load_policy(policy_path),
                )
            self.assertEqual(report.outcome, GateOutcome.FAIL)
            write_json_report(receipt_path, report.to_receipt())
            verification = verify_gate_receipt(receipt_path)
        self.assertEqual(verification["outcome"], "PASS")
        self.assertEqual(verification["receipt_outcome"], "FAIL")
        self.assertFalse(verification["model_correctness_or_accuracy_attested"])

    def test_verifier_rejects_non_finite_overflow_and_oversized_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt_path = root / "receipt.json"
            receipt_path.write_text('{"value":1e9999}', encoding="utf-8")
            with self.assertRaisesRegex(
                IntegrityError, "non-finite|fields are invalid"
            ):
                verify_gate_receipt(receipt_path)
            receipt_path.write_bytes(b" " * (33_554_433))
            with self.assertRaisesRegex(IntegrityError, "exceeds"):
                verify_gate_receipt(receipt_path)

    def test_verifier_rejects_duplicate_keys_and_invalid_schema(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            path.write_text(
                '{"schema_version":"x","schema_version":"y"}', encoding="utf-8"
            )
            with self.assertRaisesRegex(IntegrityError, "strict UTF-8 JSON"):
                verify_gate_receipt(path)
            path.write_text('{"schema_version":"wrong"}', encoding="utf-8")
            with self.assertRaisesRegex(IntegrityError, "fields are invalid"):
                verify_gate_receipt(path)

    def test_receipt_writer_refuses_overwrite_and_hashes_contract_lock_when_supplied(
        self,
    ) -> None:
        from inferseal.domain.model_signature import ModelSignature
        from inferseal.domain.tensors import TensorMetadata

        signature = ModelSignature(
            model_name="demo-model",
            model_version=None,
            platform="onnxruntime_onnx",
            inputs=(TensorMetadata("x", "FP32", (-1,)),),
            outputs=(TensorMetadata("y", "FP32", (-1,)),),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy_path = root / "policy.json"
            target_path = root / "target.json"
            lock_path = root / "contract.lock.json"
            receipt_path = root / "receipt.json"
            write_policy(policy_path, [CHECK_ENDPOINT_DISCOVERY, CHECK_CONTRACT_LOCK])
            write_contract_lock(lock_path, signature)
            with LocalKServeFixture(routes_for_gate()) as server:
                write_target(target_path, server.base_url)
                report = run_gate(
                    load_target_config(target_path),
                    load_policy(policy_path),
                    contract_lock_path=lock_path,
                )
            self.assertEqual(report.outcome, GateOutcome.PASS)
            self.assertIsNotNone(report.fingerprints["contract_lock_sha256"])
            write_json_report(receipt_path, report.to_receipt())
            self.assertEqual(
                verify_gate_receipt(
                    receipt_path,
                    policy_path=policy_path,
                    target_path=target_path,
                    contract_lock_path=lock_path,
                )["outcome"],
                "PASS",
            )
            with self.assertRaisesRegex(ConfigurationError, "refusing to overwrite"):
                write_json_report(receipt_path, report.to_receipt())


if __name__ == "__main__":
    unittest.main()
