"""Unit tests for InferSeal's typed domain foundation."""

from __future__ import annotations

import math
import unittest

from inferseal.domain import (
    CheckResult,
    CheckState,
    GateOutcome,
    ModelSignature,
    Policy,
    TensorMetadata,
    TensorPayload,
    UnsupportedCapabilityError,
    ValidationError,
    calculate_coverage,
)
from inferseal.domain import TestCase as InferenceCase


class OutcomeTests(unittest.TestCase):
    def test_complete_all_pass_coverage_passes(self) -> None:
        coverage = calculate_coverage(
            ["server.ready", "model.ready"],
            [
                CheckResult("server.ready", "health", CheckState.PASS, True, "Ready"),
                CheckResult("model.ready", "health", CheckState.PASS, True, "Ready"),
            ],
        )
        self.assertEqual(coverage.outcome, GateOutcome.PASS)
        self.assertEqual(coverage.required_total, 2)

    def test_completed_failure_is_fail(self) -> None:
        coverage = calculate_coverage(
            ["model.ready"],
            [CheckResult("model.ready", "health", CheckState.FAIL, True, "Not ready")],
        )
        self.assertEqual(coverage.outcome, GateOutcome.FAIL)

    def test_missing_required_check_is_error(self) -> None:
        coverage = calculate_coverage(
            ["server.ready", "model.ready"],
            [CheckResult("server.ready", "health", CheckState.PASS, True, "Ready")],
        )
        self.assertEqual(coverage.not_run, 1)
        self.assertEqual(coverage.outcome, GateOutcome.ERROR)

    def test_skipped_or_errored_required_check_is_error(self) -> None:
        for state in (CheckState.SKIPPED, CheckState.ERROR):
            with self.subTest(state=state):
                coverage = calculate_coverage(
                    ["model.ready"],
                    [CheckResult("model.ready", "health", state, True, "Incomplete")],
                )
                self.assertEqual(coverage.outcome, GateOutcome.ERROR)

    def test_duplicate_and_optional_expected_check_are_rejected(self) -> None:
        result = CheckResult("model.ready", "health", CheckState.PASS, True, "Ready")
        with self.assertRaises(ValidationError):
            calculate_coverage(["model.ready", "model.ready"], [result])
        optional = CheckResult("model.ready", "health", CheckState.PASS, False, "Ready")
        with self.assertRaises(ValidationError):
            calculate_coverage(["model.ready"], [optional])

    def test_empty_coverage_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            calculate_coverage([], [])

    def test_duplicate_result_is_rejected(self) -> None:
        result = CheckResult("model.ready", "health", CheckState.PASS, True, "Ready")
        with self.assertRaises(ValidationError):
            calculate_coverage(["model.ready"], [result, result])


class PolicyTests(unittest.TestCase):
    def test_policy_rejects_unrepresentably_large_tolerances(self) -> None:
        with self.assertRaises(ValidationError):
            Policy("release", ("model.ready",), atol=10**10000)

    def test_policy_requires_non_empty_unique_check_ids(self) -> None:
        with self.assertRaises(ValidationError):
            Policy("release", ())
        with self.assertRaises(ValidationError):
            Policy("release", ("model.ready", "model.ready"))


class TensorTests(unittest.TestCase):
    def test_metadata_accepts_dynamic_dimensions(self) -> None:
        tensor = TensorMetadata("features", "FP32", (-1, 4))
        self.assertEqual(tensor.shape, (-1, 4))

    def test_nested_and_flat_tensor_data_are_accepted(self) -> None:
        nested = TensorPayload("x", "FP32", (2, 2), [[1.0, 2.0], [3.0, 4.0]])
        flat = TensorPayload("x", "FP32", (2, 2), [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(nested.to_dict()["data"], [[1.0, 2.0], [3.0, 4.0]])
        self.assertEqual(flat.to_dict()["data"], [1.0, 2.0, 3.0, 4.0])

    def test_tensor_data_is_copied(self) -> None:
        original = [[1, 2], [3, 4]]
        tensor = TensorPayload("x", "INT64", (2, 2), original)
        original[0][0] = 999
        self.assertEqual(tensor.to_dict()["data"], [[1, 2], [3, 4]])

    def test_rejects_mismatched_and_ragged_tensor_data(self) -> None:
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (2, 2), [1.0, 2.0, 3.0])
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (2, 2), [[1.0], [2.0, 3.0]])

    def test_scalar_tensor_requires_scalar_data(self) -> None:
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (), [1.0])

    def test_rejects_dynamic_dimensions_in_request_payloads(self) -> None:
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (-1, 2), [1.0, 2.0])

    def test_test_case_rejects_unrepresentably_large_tolerance(self) -> None:
        tensor = TensorPayload("x", "FP32", (1,), [1.0])
        with self.assertRaises(ValidationError):
            InferenceCase("case", (tensor,), atol=10**10000)

    def test_rejects_non_finite_and_non_json_tensor_values(self) -> None:
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (1,), [math.nan])
        with self.assertRaises(ValidationError):
            TensorPayload("x", "FP32", (1,), [{"bad": "object"}])

    def test_supported_json_datatypes_enforce_exact_value_kinds_and_ranges(
        self,
    ) -> None:
        self.assertEqual(
            TensorPayload("flag", "BOOL", (2,), [True, False]).data, (True, False)
        )
        self.assertEqual(
            TensorPayload("text", "BYTES", (1,), ["hello"]).data, ("hello",)
        )
        self.assertEqual(
            TensorPayload("u64", "UINT64", (1,), [2**64 - 1]).data, (2**64 - 1,)
        )
        for datatype, values in (
            ("BOOL", [1]),
            ("FP32", [True]),
            ("INT8", [128]),
            ("UINT8", [-1]),
            ("BYTES", [b"not-json-text"]),
        ):
            with self.subTest(datatype=datatype, values=values):
                with self.assertRaises(ValidationError):
                    TensorPayload("x", datatype, (1,), values)

    def test_fp16_and_unknown_tensor_types_fail_as_unsupported(self) -> None:
        for datatype in ("FP16", "BF16", "CUSTOM_TYPE"):
            with self.subTest(datatype=datatype):
                with self.assertRaises(UnsupportedCapabilityError):
                    TensorPayload("x", datatype, (1,), [1.0])

    def test_signature_requires_unique_named_inputs_and_outputs(self) -> None:
        metadata = TensorMetadata("x", "FP32", (1,))
        with self.assertRaises(ValidationError):
            ModelSignature("model", (metadata, metadata), (metadata,))

    def test_test_case_requires_inputs_and_unique_labels(self) -> None:
        tensor = TensorPayload("x", "FP32", (1,), [1.0])
        with self.assertRaises(ValidationError):
            InferenceCase("case", (), None)
        with self.assertRaises(ValidationError):
            InferenceCase("case", (tensor,), labels=("smoke", "smoke"))


if __name__ == "__main__":
    unittest.main()
