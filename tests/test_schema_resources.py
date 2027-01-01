"""Tests that published JSON Schema resources are valid JSON and versioned."""

from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError  # type: ignore[import-untyped]

PACKAGE_SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "inferseal" / "schemas"
EXPECTED_SCHEMA_VERSIONS = {
    "target.v1.schema.json": "inferseal.target.v1",
    "target.v2.schema.json": "inferseal.target.v2",
    "target.v3.schema.json": "inferseal.target.v3",
    "signature-trust.v1.schema.json": "inferseal.signature-trust.v1",
    "dsse-envelope.v1.schema.json": "inferseal.dsse-envelope.v1",
    "in-toto-statement.v1.schema.json": "inferseal.in-toto-statement.v1",
    "signature-operation-report.v1.schema.json": "inferseal.signature-operation-report.v1",
    "contract-draft.v1.schema.json": "inferseal.contract-draft.v1",
    "contract-lock.v1.schema.json": "inferseal.contract-lock.v1",
    "benchmark-report.v1.schema.json": "inferseal.benchmark-report.v1",
    "benchmark-report.v2.schema.json": "inferseal.benchmark-report.v2",
    "comparison-report.v2.schema.json": "inferseal.comparison-report.v2",
    "discovery.v2.schema.json": "inferseal.discovery.v2",
    "capsule-replay-report.v2.schema.json": "inferseal.capsule-replay-report.v2",
    "golden-test-report.v2.schema.json": "inferseal.golden-test-report.v2",
    "parity-matrix-report.v2.schema.json": "inferseal.parity-matrix-report.v2",
    "comparison-report.v1.schema.json": "inferseal.comparison-report.v1",
    "gate-receipt.v1.schema.json": "inferseal.gate-receipt.v1",
    "gate-receipt.v2.schema.json": "inferseal.gate-receipt.v2",
    "discovery.v1.schema.json": "inferseal.discovery.v1",
    "policy.v1.schema.json": "inferseal.policy.v1",
    "suite.v1.schema.json": "inferseal.suite.v1",
    "suite.v2.schema.json": "inferseal.suite.v2",
    "capsule-manifest.v1.schema.json": "inferseal.capsule.v1",
    "capsule-verification.v1.schema.json": "inferseal.capsule-verification.v1",
    "capsule-replay-report.v1.schema.json": "inferseal.capsule-replay-report.v1",
    "cli-error.v1.schema.json": "inferseal.cli-error.v1",
    "contract-diff.v1.schema.json": "inferseal.contract-diff.v1",
    "golden-test-report.v1.schema.json": "inferseal.golden-test-report.v1",
    "contract-freeze-result.v1.schema.json": "inferseal.contract-freeze-result.v1",
    "gate-command-result.v1.schema.json": "inferseal.gate-command-result.v1",
    "receipt-verification.v1.schema.json": "inferseal.receipt-verification.v1",
    "capsule-export-result.v1.schema.json": "inferseal.capsule-export-result.v1",
    "parity-matrix-report.v1.schema.json": "inferseal.parity-matrix-report.v1",
    "verification-profile.v1.schema.json": "inferseal.verification-profile.v1",
    "profiled-execution-report.v1.schema.json": "inferseal.profiled-execution-report.v1",
    "capsule-manifest.v2.schema.json": "inferseal.capsule.v2",
}
NON_DOCUMENT_SCHEMA_VERSION_IDS = {
    "inferseal.canonical-json.v1",
    "inferseal.target-fingerprint.v1",
    "inferseal.target-fingerprint.v2",
    "inferseal.target-fingerprint.v3",
    # Standard DSSE envelopes and in-toto Statements use their own version fields.
    "inferseal.dsse-envelope.v1",
    "inferseal.in-toto-statement.v1",
}

EXPECTED_SCHEMAS = {
    "target.v1.schema.json": "urn:inferseal:schema:target:v1",
    "target.v2.schema.json": "urn:inferseal:schema:target:v2",
    "target.v3.schema.json": "urn:inferseal:schema:target:v3",
    "signature-trust.v1.schema.json": "urn:inferseal:schema:signature-trust:v1",
    "dsse-envelope.v1.schema.json": "urn:inferseal:schema:dsse-envelope:v1",
    "in-toto-statement.v1.schema.json": "urn:inferseal:schema:in-toto-statement:v1",
    "signature-operation-report.v1.schema.json": "urn:inferseal:schema:signature-operation-report:v1",
    "contract-draft.v1.schema.json": "urn:inferseal:schema:contract-draft:v1",
    "contract-lock.v1.schema.json": "urn:inferseal:schema:contract-lock:v1",
    "benchmark-report.v1.schema.json": "urn:inferseal:schema:benchmark-report:v1",
    "benchmark-report.v2.schema.json": "urn:inferseal:schema:benchmark-report:v2",
    "comparison-report.v2.schema.json": "urn:inferseal:schema:comparison-report:v2",
    "discovery.v2.schema.json": "urn:inferseal:schema:discovery:v2",
    "capsule-replay-report.v2.schema.json": "urn:inferseal:schema:capsule-replay-report:v2",
    "golden-test-report.v2.schema.json": "urn:inferseal:schema:golden-test-report:v2",
    "parity-matrix-report.v2.schema.json": "urn:inferseal:schema:parity-matrix-report:v2",
    "comparison-report.v1.schema.json": "urn:inferseal:schema:comparison-report:v1",
    "gate-receipt.v1.schema.json": "urn:inferseal:schema:gate-receipt:v1",
    "gate-receipt.v2.schema.json": "urn:inferseal:schema:gate-receipt:v2",
    "discovery.v1.schema.json": "urn:inferseal:schema:discovery:v1",
    "policy.v1.schema.json": "urn:inferseal:schema:policy:v1",
    "suite.v1.schema.json": "urn:inferseal:schema:suite:v1",
    "suite.v2.schema.json": "urn:inferseal:schema:suite:v2",
    "capsule-manifest.v1.schema.json": "urn:inferseal:schema:capsule-manifest:v1",
    "capsule-manifest.v2.schema.json": "urn:inferseal:schema:capsule-manifest:v2",
    "capsule-verification.v1.schema.json": "urn:inferseal:schema:capsule-verification:v1",
    "capsule-replay-report.v1.schema.json": "urn:inferseal:schema:capsule-replay-report:v1",
    "cli-error.v1.schema.json": "urn:inferseal:schema:cli-error:v1",
    "contract-diff.v1.schema.json": "urn:inferseal:schema:contract-diff:v1",
    "golden-test-report.v1.schema.json": "urn:inferseal:schema:golden-test-report:v1",
    "contract-freeze-result.v1.schema.json": "urn:inferseal:schema:contract-freeze-result:v1",
    "gate-command-result.v1.schema.json": "urn:inferseal:schema:gate-command-result:v1",
    "receipt-verification.v1.schema.json": "urn:inferseal:schema:receipt-verification:v1",
    "capsule-export-result.v1.schema.json": "urn:inferseal:schema:capsule-export-result:v1",
    "parity-matrix-report.v1.schema.json": "urn:inferseal:schema:parity-matrix-report:v1",
    "verification-profile.v1.schema.json": "urn:inferseal:schema:verification-profile:v1",
    "profiled-execution-report.v1.schema.json": "urn:inferseal:schema:profiled-execution-report:v1",
}


class SchemaResourceTests(unittest.TestCase):
    def test_all_schema_resources_are_valid_and_namespaced(self) -> None:
        self.assertEqual(
            {path.name for path in PACKAGE_SCHEMAS.glob("*.json")},
            set(EXPECTED_SCHEMAS),
        )
        for name, expected_id in EXPECTED_SCHEMAS.items():
            with self.subTest(schema=name):
                document = json.loads(
                    (PACKAGE_SCHEMAS / name).read_text(encoding="utf-8")
                )
                self.assertEqual(
                    document["$schema"], "https://json-schema.org/draft/2020-12/schema"
                )
                self.assertEqual(document["$id"], expected_id)
                self.assertIn("title", document)

    def test_original_thirteen_v1_schemas_are_identical_to_the_published_0_5_0_wheel(
        self,
    ) -> None:
        baseline_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "schema_baselines"
            / "inferseal-0.5.0-schemas.json"
        )
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        expected = baseline["schemas_sha256"]
        self.assertEqual(len(expected), 13)
        for filename, expected_digest in expected.items():
            with self.subTest(schema=filename):
                schema_bytes = (PACKAGE_SCHEMAS / filename).read_bytes()
                canonical_bytes = schema_bytes.replace(b"\r\n", b"\n")
                actual = hashlib.sha256(canonical_bytes).hexdigest()
                self.assertEqual(actual, expected_digest)

    def test_published_schema_baseline_hash_is_stable_across_checkout_line_endings(
        self,
    ) -> None:
        baseline_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "schema_baselines"
            / "inferseal-0.5.0-schemas.json"
        )
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        for filename, expected_digest in baseline["schemas_sha256"].items():
            with self.subTest(schema=filename):
                lf_bytes = (
                    (PACKAGE_SCHEMAS / filename).read_bytes().replace(b"\r\n", b"\n")
                )
                crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
                self.assertEqual(hashlib.sha256(lf_bytes).hexdigest(), expected_digest)
                self.assertEqual(
                    hashlib.sha256(crlf_bytes.replace(b"\r\n", b"\n")).hexdigest(),
                    expected_digest,
                )

    def test_every_schema_resource_declares_its_expected_versioned_document_id(
        self,
    ) -> None:
        self.assertEqual(set(EXPECTED_SCHEMA_VERSIONS), set(EXPECTED_SCHEMAS))
        for filename, expected_version in EXPECTED_SCHEMA_VERSIONS.items():
            with self.subTest(schema=filename):
                schema = json.loads(
                    (PACKAGE_SCHEMAS / filename).read_text(encoding="utf-8")
                )
                if filename in {"suite.v1.schema.json", "suite.v2.schema.json"}:
                    actual = schema["$defs"]["header"]["properties"]["schema_version"][
                        "const"
                    ]
                    self.assertEqual(actual, expected_version)
                elif filename == "dsse-envelope.v1.schema.json":
                    self.assertEqual(
                        schema["properties"]["payloadType"]["const"],
                        "application/vnd.in-toto+json",
                    )
                    self.assertEqual(schema["$id"], EXPECTED_SCHEMAS[filename])
                elif filename == "in-toto-statement.v1.schema.json":
                    self.assertEqual(
                        schema["properties"]["_type"]["const"],
                        "https://in-toto.io/Statement/v1",
                    )
                    self.assertEqual(schema["$id"], EXPECTED_SCHEMAS[filename])
                else:
                    actual = schema["properties"]["schema_version"]["const"]
                    self.assertEqual(actual, expected_version)

    def test_every_source_schema_version_constant_has_a_resource_or_explicit_non_document_role(
        self,
    ) -> None:
        source_root = PACKAGE_SCHEMAS.parent
        source_ids: set[str] = set()
        pattern = re.compile(r"[\"\'](inferseal\.[a-z0-9.-]+\.v[0-9]+)[\"\']")
        for source_path in source_root.rglob("*.py"):
            source = source_path.read_text(encoding="utf-8")
            source_ids.update(pattern.findall(source))
        registered = set(EXPECTED_SCHEMA_VERSIONS.values())
        self.assertEqual(
            source_ids,
            registered | NON_DOCUMENT_SCHEMA_VERSION_IDS,
            {
                "unregistered": sorted(
                    source_ids - registered - NON_DOCUMENT_SCHEMA_VERSION_IDS
                ),
                "unused_registry_ids": sorted(registered - source_ids),
            },
        )

    def test_cli_error_envelope_matches_its_versioned_schema(self) -> None:
        document = json.loads(
            (PACKAGE_SCHEMAS / "cli-error.v1.schema.json").read_text(encoding="utf-8")
        )
        example = {
            "schema_version": "inferseal.cli-error.v1",
            "outcome": "ERROR",
            "category": "invalid_input",
            "message": "inferseal: invalid input: malformed target",
            "exit_code": 2,
        }
        self.assertEqual(
            document["properties"]["schema_version"]["const"], example["schema_version"]
        )
        self.assertEqual(set(example), set(document["required"]))

    def test_versioned_json_output_examples_match_schema_root_contracts(self) -> None:
        examples = Path(__file__).resolve().parent / "fixtures" / "schema_outputs"
        for example_path in sorted(examples.glob("*.json")):
            with self.subTest(example=example_path.name):
                example = json.loads(example_path.read_text(encoding="utf-8"))
                schema_path = PACKAGE_SCHEMAS / example_path.name.replace(
                    ".json", ".v1.schema.json"
                )
                schema = json.loads(schema_path.read_text(encoding="utf-8"))
                self.assertEqual(
                    example["schema_version"],
                    schema["properties"]["schema_version"]["const"],
                )
                self.assertEqual(set(example), set(schema["required"]))
                self.assertFalse(schema["additionalProperties"])

    def test_every_packaged_schema_passes_draft_2020_12_meta_validation(self) -> None:
        for path in sorted(PACKAGE_SCHEMAS.glob("*.json")):
            with self.subTest(schema=path.name):
                document = json.loads(path.read_text(encoding="utf-8"))
                Draft202012Validator.check_schema(document)

    def test_output_fixtures_validate_against_complete_schemas(self) -> None:
        fixture_dir = Path(__file__).resolve().parent / "fixtures" / "schema_outputs"
        for example_path in sorted(fixture_dir.glob("*.json")):
            schema_path = PACKAGE_SCHEMAS / f"{example_path.stem}.v1.schema.json"
            with self.subTest(fixture=example_path.name):
                example = json.loads(example_path.read_text(encoding="utf-8"))
                schema = json.loads(schema_path.read_text(encoding="utf-8"))
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                    example
                )

    def test_documented_verification_profile_example_validates(self) -> None:
        example = json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "docs"
                / "examples"
                / "profile-smoke.json"
            ).read_text(encoding="utf-8")
        )
        schema = json.loads(
            (PACKAGE_SCHEMAS / "verification-profile.v1.schema.json").read_text(
                encoding="utf-8"
            )
        )
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)

    def test_builtin_verification_profile_examples_validate_against_profile_schema(
        self,
    ) -> None:
        schema = json.loads(
            (PACKAGE_SCHEMAS / "verification-profile.v1.schema.json").read_text(
                encoding="utf-8"
            )
        )
        examples = (
            {
                "schema_version": "inferseal.verification-profile.v1",
                "profile_id": "smoke",
                "include_labels": ["smoke"],
            },
            {
                "schema_version": "inferseal.verification-profile.v1",
                "profile_id": "standard",
                "include_labels": ["smoke", "standard"],
                "max_requests": 200,
                "minimum_coverage": 0.1,
            },
            {
                "schema_version": "inferseal.verification-profile.v1",
                "profile_id": "deep",
                "max_duration_seconds": 300,
                "minimum_coverage": 1.0,
            },
        )
        for profile in examples:
            with self.subTest(profile=profile["profile_id"]):
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                    profile
                )

    def test_target_and_policy_examples_validate_against_input_schemas(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "docs" / "examples"
        for filename, schema_name in (
            ("target.json", "target.v1.schema.json"),
            ("policy.json", "policy.v1.schema.json"),
        ):
            with self.subTest(example=filename):
                example = json.loads((examples / filename).read_text(encoding="utf-8"))
                schema = json.loads(
                    (PACKAGE_SCHEMAS / schema_name).read_text(encoding="utf-8")
                )
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                    example
                )

    def test_every_jsonl_example_line_matches_header_or_case_schema(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "docs" / "examples"
        suite_schema = json.loads(
            (PACKAGE_SCHEMAS / "suite.v1.schema.json").read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(suite_schema)
        lines = (examples / "golden.jsonl").read_text(encoding="utf-8").splitlines()
        non_empty = [line for line in lines if line]
        self.assertGreaterEqual(len(non_empty), 2)
        for index, line in enumerate(non_empty):
            with self.subTest(line=index + 1):
                document = json.loads(line)
                validator.validate(document)
                is_header = document.get("schema_version") == "inferseal.suite.v1"
                self.assertEqual(is_header, index == 0)

    def test_v1_examples_reject_future_schema_versions_and_unknown_root_fields(
        self,
    ) -> None:
        examples: list[tuple[str, dict[str, object], dict[str, object]]] = []
        schema_examples = (
            Path(__file__).resolve().parent / "fixtures" / "schema_outputs"
        )
        for example_path in sorted(schema_examples.glob("*.json")):
            document = json.loads(example_path.read_text(encoding="utf-8"))
            schema_path = PACKAGE_SCHEMAS / f"{example_path.stem}.v1.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            examples.append((example_path.name, document, schema))
        input_dir = Path(__file__).resolve().parents[1] / "docs" / "examples"
        for file_name, schema_name in (
            ("target.json", "target.v1.schema.json"),
            ("policy.json", "policy.v1.schema.json"),
        ):
            document = json.loads((input_dir / file_name).read_text(encoding="utf-8"))
            schema = json.loads(
                (PACKAGE_SCHEMAS / schema_name).read_text(encoding="utf-8")
            )
            examples.append((file_name, document, schema))
        for name, document, schema in examples:
            with self.subTest(example=name, mutation="future-version"):
                future = dict(document)
                future["schema_version"] = (
                    str(future["schema_version"]).rsplit(".v", 1)[0] + ".v2"
                )
                with self.assertRaises(ValidationError):
                    Draft202012Validator(
                        schema, format_checker=FormatChecker()
                    ).validate(future)
            with self.subTest(example=name, mutation="unknown-field"):
                extended = dict(document)
                extended["unexpected_v1_extension"] = True
                with self.assertRaises(ValidationError):
                    Draft202012Validator(
                        schema, format_checker=FormatChecker()
                    ).validate(extended)

    def test_jsonl_header_schema_v2_is_rejected_without_fallback(self) -> None:
        suite_schema = json.loads(
            (PACKAGE_SCHEMAS / "suite.v1.schema.json").read_text(encoding="utf-8")
        )
        with self.assertRaises(ValidationError):
            Draft202012Validator(suite_schema).validate(
                {"schema_version": "inferseal.suite.v2"}
            )

    def test_package_declares_pep561_type_information(self) -> None:
        self.assertTrue((PACKAGE_SCHEMAS.parent / "py.typed").is_file())


if __name__ == "__main__":
    unittest.main()
