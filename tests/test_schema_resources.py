"""Tests that published JSON Schema resources are valid JSON and versioned."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

PACKAGE_SCHEMAS = Path(__file__).resolve().parents[1] / "src" / "inferseal" / "schemas"
EXPECTED_SCHEMAS = {
    "target.v1.schema.json": "urn:inferseal:schema:target:v1",
    "contract-draft.v1.schema.json": "urn:inferseal:schema:contract-draft:v1",
    "contract-lock.v1.schema.json": "urn:inferseal:schema:contract-lock:v1",
    "benchmark-report.v1.schema.json": "urn:inferseal:schema:benchmark-report:v1",
    "comparison-report.v1.schema.json": "urn:inferseal:schema:comparison-report:v1",
    "gate-receipt.v1.schema.json": "urn:inferseal:schema:gate-receipt:v1",
    "discovery.v1.schema.json": "urn:inferseal:schema:discovery:v1",
    "policy.v1.schema.json": "urn:inferseal:schema:policy:v1",
    "suite.v1.schema.json": "urn:inferseal:schema:suite:v1",
    "capsule-manifest.v1.schema.json": "urn:inferseal:schema:capsule-manifest:v1",
    "capsule-verification.v1.schema.json": "urn:inferseal:schema:capsule-verification:v1",
    "capsule-replay-report.v1.schema.json": "urn:inferseal:schema:capsule-replay-report:v1",
}


class SchemaResourceTests(unittest.TestCase):
    def test_all_v1_schema_resources_are_valid_and_namespaced(self) -> None:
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

    def test_package_declares_pep561_type_information(self) -> None:
        self.assertTrue((PACKAGE_SCHEMAS.parent / "py.typed").is_file())


if __name__ == "__main__":
    unittest.main()
