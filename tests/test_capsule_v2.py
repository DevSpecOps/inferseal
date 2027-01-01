"""Versioned binary-tensor replay capsule round-trip and v1 immutability tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from jsonschema import Draft202012Validator

from inferseal.application.contract_lock import build_contract_lock
from inferseal.domain.model_signature import ModelSignature, TensorMetadata
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import BinaryTensorPayload, TensorPayload
from inferseal.domain.test_cases import TestCase as DomainTestCase
from inferseal.evidence.capsule import export_capsule, load_capsule
from inferseal.evidence.input_fingerprints import suite_document


def _policy() -> Policy:
    return Policy("binary-capsule-test", ("golden.suite",))


def _lock():
    signature = ModelSignature(
        model_name="capsule-model",
        platform="onnxruntime_onnx",
        inputs=(TensorMetadata("input", "FP32", (-1,)),),
        outputs=(TensorMetadata("output", "FP32", (-1,)),),
    )
    return build_contract_lock(signature)


def _legacy_suite() -> tuple[DomainTestCase, ...]:
    return (
        DomainTestCase(
            "legacy-case",
            (TensorPayload("input", "FP32", (1,), [1.0]),),
        ),
    )


class BinaryCapsuleV2Tests(unittest.TestCase):
    def test_binary_values_select_suite_v2_and_capsule_v2(self) -> None:
        suite = (
            DomainTestCase(
                case_id="binary-case",
                inputs=(
                    BinaryTensorPayload("half", "FP16", (2,), [1.5, -2.0]),
                    BinaryTensorPayload("bfloat", "BF16", (2,), [1.0, -2.0]),
                    BinaryTensorPayload("raw", "BYTES", (2,), [b"\xff\x00", "utf8"]),
                ),
            ),
        )
        self.assertEqual(suite_document(suite)["schema_version"], "inferseal.suite.v2")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binary.iscapsule"
            result = export_capsule(
                path,
                suite=suite,
                case_ids=("binary-case",),
                policy=_policy(),
                contract_lock=_lock(),
            )
            with zipfile.ZipFile(path, "r") as archive:
                manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
                suite_line = archive.read("suite.jsonl").splitlines()[0]
            manifest_schema = json.loads(
                (
                    Path(__file__).resolve().parents[1]
                    / "src/inferseal/schemas/capsule-manifest.v2.schema.json"
                ).read_text(encoding="utf-8")
            )
            Draft202012Validator.check_schema(manifest_schema)
            Draft202012Validator(manifest_schema).validate(manifest)
            loaded = load_capsule(path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()

        self.assertEqual(manifest["schema_version"], "inferseal.capsule.v2")
        self.assertEqual(manifest["format_version"], 2)
        self.assertIn(b"inferseal.suite.v2", suite_line)
        self.assertEqual(loaded.capsule_sha256, digest)
        self.assertEqual(result["capsule_sha256"], digest)
        self.assertEqual(loaded.suite[0].inputs[0].datatype, "FP16")
        self.assertEqual(loaded.suite[0].inputs[0].data, (1.5, -2.0))
        self.assertEqual(loaded.suite[0].inputs[1].datatype, "BF16")
        self.assertEqual(loaded.suite[0].inputs[1].data, (1.0, -2.0))
        self.assertEqual(loaded.suite[0].inputs[2].data, (b"\xff\x00", b"utf8"))

    def test_raw_bytes_without_fp16_select_suite_v2(self) -> None:
        suite = (
            DomainTestCase(
                case_id="bytes-only",
                inputs=(
                    BinaryTensorPayload("text", "BYTES", (2,), [b"alpha", b"bravo"]),
                ),
            ),
        )
        self.assertEqual(suite_document(suite)["schema_version"], "inferseal.suite.v2")

    def test_json_only_suite_keeps_legacy_capsule_v1(self) -> None:
        suite = _legacy_suite()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.iscapsule"
            result = export_capsule(
                path,
                suite=suite,
                case_ids=tuple(case.case_id for case in suite),
                policy=_policy(),
                contract_lock=_lock(),
            )
            with zipfile.ZipFile(path, "r") as archive:
                manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            loaded = load_capsule(path)
        self.assertEqual(manifest["schema_version"], "inferseal.capsule.v1")
        self.assertEqual(loaded.suite, suite)
        self.assertEqual(result["capsule_sha256"], loaded.capsule_sha256)


if __name__ == "__main__":
    unittest.main()
