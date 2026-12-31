"""Read-only discovery, report and contract-draft tests."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from inferseal.application.discovery import (
    build_contract_draft,
    discover_target,
    write_contract_draft,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ConfigurationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.tensors import TensorMetadata
from inferseal.evidence.canonical_json import CANONICALIZATION_ID, canonical_sha256
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture
from tests.test_kserve_v2_rest import (
    MODEL_METADATA,
    SERVER_METADATA,
    routes_with_defaults,
)


class PublicApiTests(unittest.TestCase):
    def test_discovery_use_cases_are_exported_from_public_api(self) -> None:
        import inferseal.application.discovery as discovery_module
        from inferseal.public_api import DiscoveryCheck as PublicDiscoveryCheck
        from inferseal.public_api import DiscoveryReport as PublicDiscoveryReport
        from inferseal.public_api import (
            build_contract_draft as public_build_contract_draft,
        )
        from inferseal.public_api import discover_target as public_discover_target
        from inferseal.public_api import (
            write_contract_draft as public_write_contract_draft,
        )

        self.assertIs(PublicDiscoveryCheck, discovery_module.DiscoveryCheck)
        self.assertIs(PublicDiscoveryReport, discovery_module.DiscoveryReport)
        self.assertTrue(callable(public_discover_target))
        self.assertTrue(callable(public_build_contract_draft))
        self.assertTrue(callable(public_write_contract_draft))


class DiscoveryTests(unittest.TestCase):
    @staticmethod
    def target(base_url: str, **kwargs: object) -> TargetConfig:
        return TargetConfig(base_url=base_url, model_name="demo-model", **kwargs)

    def test_discovery_report_matches_its_versioned_schema_contract(self) -> None:
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "inferseal"
            / "schemas"
            / "discovery.v1.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        with LocalKServeFixture(routes_with_defaults()) as server:
            report = discover_target(self.target(server.base_url)).to_dict()
        self.assertEqual(
            report["schema_version"], schema["properties"]["schema_version"]["const"]
        )
        self.assertEqual(
            set(report),
            set(schema["required"]) | {"server_metadata", "model_signature"},
        )
        self.assertEqual(
            set(report["target"]), set(schema["$defs"]["target"]["properties"])
        )
        self.assertEqual(
            set(report["coverage"]), set(schema["$defs"]["coverage"]["properties"])
        )
        self.assertEqual(
            set(report["checks"][0]),
            set(schema["$defs"]["check"]["required"])
            | {"http_status_code", "elapsed_seconds", "evidence_source"},
        )
        self.assertEqual(
            set(report["server_metadata"]),
            set(schema["$defs"]["server_metadata"]["properties"]),
        )
        self.assertEqual(
            set(report["model_signature"]),
            set(schema["$defs"]["model_signature"]["properties"]),
        )

    def test_complete_discovery_passes_and_issues_only_get_requests(self) -> None:
        with LocalKServeFixture(routes_with_defaults()) as server:
            report = discover_target(self.target(server.base_url))
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.coverage.required_total, 5)
        self.assertEqual(report.coverage.passed, 5)
        self.assertEqual(
            [item.result.check_id for item in report.checks],
            [
                "server.live",
                "server.ready",
                "server.metadata",
                "model.ready",
                "model.metadata",
            ],
        )
        self.assertEqual(report.server_metadata.name, SERVER_METADATA["name"])
        self.assertEqual(report.model_signature.model_name, "demo-model")
        self.assertTrue(all(item.method == "GET" for item in server.requests))
        self.assertTrue(all(item.body == b"" for item in server.requests))
        self.assertNotIn("expected_outputs", json.dumps(report.to_dict()))

    def test_health_failure_yields_fail_without_skipping_other_checks(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/health/ready")] = FixtureResponse(status=404)
        with LocalKServeFixture(routes) as server:
            report = discover_target(self.target(server.base_url))
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(len(report.checks), 5)
        readiness = next(
            item for item in report.checks if item.result.check_id == "server.ready"
        )
        self.assertEqual(readiness.result.state, CheckState.FAIL)
        self.assertEqual(readiness.http_status_code, 404)

    def test_server_error_yields_error_and_not_fail(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/health/live")] = FixtureResponse(status=503)
        with LocalKServeFixture(routes) as server:
            report = discover_target(self.target(server.base_url))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        check = report.checks[0]
        self.assertEqual(check.result.state, CheckState.ERROR)
        self.assertEqual(check.result.diagnostic_code, "HTTP_SERVER_ERROR")

    def test_missing_model_metadata_is_a_failed_check(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/models/demo-model")] = FixtureResponse(status=404)
        with LocalKServeFixture(routes) as server:
            report = discover_target(self.target(server.base_url))
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        check = report.checks[-1]
        self.assertEqual(check.result.state, CheckState.FAIL)
        self.assertEqual(check.http_status_code, 404)

    def test_malformed_model_metadata_is_an_error(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/models/demo-model")] = FixtureResponse(
            body={**MODEL_METADATA, "outputs": "not-an-array"}
        )
        with LocalKServeFixture(routes) as server:
            report = discover_target(self.target(server.base_url))
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.checks[-1].result.state, CheckState.ERROR)
        self.assertEqual(report.model_signature, None)

    def test_missing_auth_environment_variable_fails_closed_without_network(
        self,
    ) -> None:
        target = self.target(
            "https://discovery.invalid", auth_env="INFERSEAL_MISSING_TOKEN"
        )
        report = discover_target(target, environ={})
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertTrue(
            all(item.result.state is CheckState.ERROR for item in report.checks)
        )
        serialized = json.dumps(report.to_dict())
        self.assertNotIn("INFERSEAL_MISSING_TOKEN", serialized)


class ContractDraftTests(unittest.TestCase):
    @staticmethod
    def signature() -> ModelSignature:
        return ModelSignature(
            model_name="demo-model",
            platform="onnxruntime_onnx",
            inputs=(TensorMetadata("input-0", "FP32", (-1, 4)),),
            outputs=(TensorMetadata("output-0", "FP32", (-1, 2)),),
        )

    def test_contract_draft_is_deterministic_and_contains_no_expected_outputs(
        self,
    ) -> None:
        first = build_contract_draft(self.signature())
        second = build_contract_draft(self.signature())
        self.assertEqual(first, second)
        self.assertEqual(first["schema_version"], "inferseal.contract-draft.v1")
        self.assertEqual(first["status"], "DRAFT")
        self.assertEqual(first["fingerprint"]["algorithm"], "sha256")
        self.assertNotIn("expected_outputs", json.dumps(first))
        self.assertNotIn("golden", json.dumps(first).lower())
        fingerprint_input = {
            "schema_version": first["schema_version"],
            "status": first["status"],
            "model_signature": first["model_signature"],
        }
        expected_fingerprint = canonical_sha256(
            {"canonicalization": CANONICALIZATION_ID, "payload": fingerprint_input}
        )
        self.assertEqual(first["fingerprint"]["value"], expected_fingerprint)

    def test_contract_draft_matches_its_versioned_schema_shape(self) -> None:
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "inferseal"
            / "schemas"
            / "contract-draft.v1.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        draft = build_contract_draft(self.signature())
        self.assertEqual(schema["$id"], "urn:inferseal:schema:contract-draft:v1")
        self.assertEqual(set(draft), set(schema["properties"]))
        self.assertEqual(
            draft["schema_version"], schema["properties"]["schema_version"]["const"]
        )
        self.assertEqual(draft["status"], schema["properties"]["status"]["const"])
        self.assertEqual(
            set(draft["model_signature"]),
            set(schema["$defs"]["model_signature"]["properties"]),
        )
        self.assertEqual(
            set(draft["fingerprint"]),
            set(schema["properties"]["fingerprint"]["properties"]),
        )

    def test_contract_draft_write_is_exclusive_and_private(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contract-draft.json"
            self.assertEqual(write_contract_draft(path, self.signature()), path)
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["status"], "DRAFT")
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            original = path.read_bytes()
            with self.assertRaises(ConfigurationError):
                write_contract_draft(path, self.signature())
            self.assertEqual(path.read_bytes(), original)

    def test_contract_draft_requires_existing_parent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing" / "contract.json"
            with self.assertRaises(ConfigurationError):
                write_contract_draft(path, self.signature())


if __name__ == "__main__":
    unittest.main()
