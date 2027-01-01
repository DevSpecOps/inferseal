"""Deterministic contract lock serialization and semantic drift tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from inferseal.application.contract_lock import (
    ChangeClass,
    build_contract_lock,
    contract_fingerprint,
    diff_contract,
    load_contract_lock,
    write_contract_lock,
)
from inferseal.domain.errors import ConfigurationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.tensors import TensorMetadata


def signature(
    *,
    inputs: tuple[TensorMetadata, ...] | None = None,
    outputs: tuple[TensorMetadata, ...] | None = None,
    model_version: str | None = "1",
    platform: str | None = "onnxruntime_onnx",
) -> ModelSignature:
    return ModelSignature(
        model_name="demo-model",
        model_version=model_version,
        platform=platform,
        inputs=inputs or (TensorMetadata("x", "FP32", (-1, 4)),),
        outputs=outputs or (TensorMetadata("y", "FP32", (-1, 2)),),
    )


class ContractLockTests(unittest.TestCase):
    def test_fingerprint_is_independent_of_tensor_metadata_order(self) -> None:
        first = signature(
            inputs=(
                TensorMetadata("x2", "INT64", (1,)),
                TensorMetadata("x1", "FP32", (2,)),
            ),
            outputs=(
                TensorMetadata("y2", "FP32", (1,)),
                TensorMetadata("y1", "BOOL", (1,)),
            ),
        )
        second = signature(
            inputs=tuple(reversed(first.inputs)),
            outputs=tuple(reversed(first.outputs)),
        )
        self.assertEqual(contract_fingerprint(first), contract_fingerprint(second))

    def test_lock_round_trip_and_exclusive_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contract.lock.json"
            created = write_contract_lock(path, signature())
            lock = load_contract_lock(created)
            self.assertEqual(
                lock.fingerprint, build_contract_lock(signature()).fingerprint
            )
            self.assertEqual(lock.signature, signature())
            with self.assertRaisesRegex(ConfigurationError, "refusing to overwrite"):
                write_contract_lock(path, signature())

    def test_loader_rejects_duplicate_keys_unknown_fields_and_bad_hash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contract.lock.json"
            valid = build_contract_lock(signature()).to_dict()
            path.write_text(
                '{"schema_version":"inferseal.contract-lock.v1",'
                '"schema_version":"inferseal.contract-lock.v1"}',
                encoding="utf-8",
            )
            with self.assertRaises(ConfigurationError):
                load_contract_lock(path)
            path.write_text(json.dumps({**valid, "unexpected": True}), encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_contract_lock(path)
            damaged = json.loads(json.dumps(valid))
            damaged["fingerprint"]["value"] = "0" * 64
            path.write_text(json.dumps(damaged), encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "does not match"):
                load_contract_lock(path)

    def test_loader_rejects_unknown_schema_major_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contract.lock.json"
            document = build_contract_lock(signature()).to_dict()
            document["schema_version"] = "inferseal.contract-lock.v2"
            path.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaisesRegex(
                ConfigurationError, "schema_version/status is unsupported"
            ):
                load_contract_lock(path)

    def test_output_tensor_addition_is_additive(self) -> None:
        lock = build_contract_lock(signature())
        live = signature(
            outputs=(
                TensorMetadata("y", "FP32", (-1, 2)),
                TensorMetadata("probability", "FP32", (-1, 1)),
            )
        )
        report = diff_contract(lock, live)
        self.assertEqual(report.classification, ChangeClass.ADDITIVE)
        self.assertEqual(report.outcome, "PASS")
        self.assertEqual(report.differences[0].change, "tensor_added")

    def test_input_addition_and_output_removal_are_breaking(self) -> None:
        lock = build_contract_lock(signature())
        input_added = signature(
            inputs=(
                TensorMetadata("x", "FP32", (-1, 4)),
                TensorMetadata("bias", "FP32", (1,)),
            )
        )
        self.assertEqual(
            diff_contract(lock, input_added).classification, ChangeClass.BREAKING
        )
        output_removed = signature(outputs=(TensorMetadata("other", "FP32", (1,)),))
        self.assertEqual(
            diff_contract(lock, output_removed).classification, ChangeClass.BREAKING
        )

    def test_dynamic_dimension_widening_is_compatible_but_narrowing_breaks(
        self,
    ) -> None:
        baseline = signature(inputs=(TensorMetadata("x", "FP32", (4, 4)),))
        widened = signature(inputs=(TensorMetadata("x", "FP32", (-1, 4)),))
        narrowed = signature(inputs=(TensorMetadata("x", "FP32", (2, 4)),))
        self.assertEqual(
            diff_contract(build_contract_lock(baseline), widened).classification,
            ChangeClass.COMPATIBLE,
        )
        self.assertEqual(
            diff_contract(build_contract_lock(widened), narrowed).classification,
            ChangeClass.BREAKING,
        )

    def test_datatype_rank_and_fixed_dimension_changes_are_breaking(self) -> None:
        baseline = build_contract_lock(signature())
        variants = (
            signature(inputs=(TensorMetadata("x", "FP64", (-1, 4)),)),
            signature(inputs=(TensorMetadata("x", "FP32", (-1, 4, 2)),)),
            signature(inputs=(TensorMetadata("x", "FP32", (-1, 8)),)),
        )
        for candidate in variants:
            with self.subTest(candidate=candidate):
                self.assertEqual(
                    diff_contract(baseline, candidate).classification,
                    ChangeClass.BREAKING,
                )

    def test_model_version_change_is_unclassified(self) -> None:
        report = diff_contract(
            build_contract_lock(signature(model_version="1")),
            signature(model_version="2"),
        )
        self.assertEqual(report.classification, ChangeClass.UNCLASSIFIED)
        self.assertEqual(report.outcome, "ERROR")

    def test_unchanged_signature_has_no_differences(self) -> None:
        value = signature()
        report = diff_contract(build_contract_lock(value), value)
        self.assertEqual(report.classification, ChangeClass.COMPATIBLE)
        self.assertEqual(report.outcome, "PASS")
        self.assertEqual(report.differences, ())


if __name__ == "__main__":
    unittest.main()
