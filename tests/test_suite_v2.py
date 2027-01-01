"""Versioned suite v2 parsing for FP16/BF16 and arbitrary binary BYTES tensors."""

from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.configuration.suite_loader import load_test_suite
from inferseal.domain.errors import ConfigurationError
from inferseal.domain.tensors import BinaryTensorPayload


class BinarySuiteV2Tests(unittest.TestCase):
    def _write(self, path: Path, version: str, tensor: dict[str, object]) -> None:
        header = {"schema_version": version}
        case = {
            "case_id": "case-1",
            "inputs": [tensor],
        }
        path.write_text(
            json.dumps(header) + "\n" + json.dumps(case) + "\n", encoding="utf-8"
        )

    def test_v2_loads_fp16_and_canonical_base64_bytes(self) -> None:
        raw = b"\x00\xff\x10"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "suite.jsonl"
            self._write(
                path,
                "inferseal.suite.v2",
                {
                    "name": "x",
                    "datatype": "BYTES",
                    "shape": [2],
                    "data": [
                        {"base64": base64.b64encode(raw).decode()},
                        {"base64": ""},
                    ],
                },
            )
            suite = load_test_suite(path)
            self.assertIsInstance(suite[0].inputs[0], BinaryTensorPayload)
            self.assertEqual(suite[0].inputs[0].data, (raw, b""))
            self.assertEqual(
                suite[0].inputs[0].to_dict()["data"],
                [
                    {"base64": base64.b64encode(raw).decode()},
                    {"base64": ""},
                ],
            )
            self._write(
                path,
                "inferseal.suite.v2",
                {"name": "half", "datatype": "FP16", "shape": [2], "data": [1.5, -2.0]},
            )
            suite = load_test_suite(path)
            self.assertEqual(suite[0].inputs[0].datatype, "FP16")
            self.assertEqual(suite[0].inputs[0].data, (1.5, -2.0))
            self._write(
                path,
                "inferseal.suite.v2",
                {
                    "name": "bfloat",
                    "datatype": "BF16",
                    "shape": [2],
                    "data": [1.0, -2.0],
                },
            )
            suite = load_test_suite(path)
            self.assertEqual(suite[0].inputs[0].datatype, "BF16")
            self.assertEqual(suite[0].inputs[0].data, (1.0, -2.0))

    def test_v1_keeps_original_schema_and_rejects_fp16_and_raw_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "suite.jsonl"
            for datatype, data in (("FP16", [1.5]), ("BYTES", [{"base64": "/w=="}])):
                self._write(
                    path,
                    "inferseal.suite.v1",
                    {"name": "x", "datatype": datatype, "shape": [1], "data": data},
                )
                with (
                    self.subTest(datatype=datatype),
                    self.assertRaises(ConfigurationError),
                ):
                    load_test_suite(path)

    def test_v2_rejects_noncanonical_base64_and_arbitrary_objects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "suite.jsonl"
            for value in (
                {"base64": "Zh=="},
                {"base64": "!"},
                {"hex": "ff"},
                {"base64": "AA==", "extra": 1},
            ):
                self._write(
                    path,
                    "inferseal.suite.v2",
                    {"name": "x", "datatype": "BYTES", "shape": [1], "data": [value]},
                )
                with self.subTest(value=value), self.assertRaises(ConfigurationError):
                    load_test_suite(path)

    def test_suite_v2_schema_header_is_distinct(self) -> None:
        schema = json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "src/inferseal/schemas/suite.v2.schema.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(
            schema["$defs"]["header"]["properties"]["schema_version"]["const"],
            "inferseal.suite.v2",
        )
        datatype_enum = schema["$defs"]["tensor"]["properties"]["datatype"]["enum"]
        self.assertIn("FP16", datatype_enum)
        self.assertIn("BF16", datatype_enum)


if __name__ == "__main__":
    unittest.main()
