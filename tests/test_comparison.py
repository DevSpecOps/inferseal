"""End-to-end Differential Failure Atlas tests across local V2 endpoints."""

from __future__ import annotations

import json
import unittest

from inferseal.application.comparison import (
    DifferenceClass,
    _tensor_difference,
    compare_suite,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ValidationError
from inferseal.domain.outcomes import CheckState, GateOutcome
from inferseal.domain.tensors import BinaryTensorPayload, TensorPayload
from inferseal.domain.test_cases import TestCase as GoldenTestCase
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.test_kserve_v2_rest import MODEL_METADATA, routes_with_defaults


def target(base_url: str) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="demo-model")


def comparison_case() -> GoldenTestCase:
    return GoldenTestCase(
        case_id="atlas-case-001",
        inputs=(TensorPayload("input-0", "FP32", (1, 4), [0.1, 0.2, 0.3, 0.4]),),
        expected_outputs=(TensorPayload("output-0", "FP32", (1, 2), [0.5, 1.0]),),
    )


def echo_inference(
    values: list[float],
    *,
    tensor_name: str = "output-0",
    datatype: str = "FP32",
    shape: list[int] | None = None,
    model_version: str | None = None,
):
    def response(request: RecordedRequest) -> dict[str, object]:
        request_document = json.loads(request.body.decode("utf-8"))
        result: dict[str, object] = {
            "id": request_document["id"],
            "model_name": "demo-model",
            "outputs": [
                {
                    "name": tensor_name,
                    "datatype": datatype,
                    "shape": [1, len(values)] if shape is None else shape,
                    "data": values,
                }
            ],
        }
        if model_version is not None:
            result["model_version"] = model_version
        return result

    return response


def routes(
    values: list[float],
    *,
    status: int = 200,
    tensor_name: str = "output-0",
    datatype: str = "FP32",
    shape: list[int] | None = None,
    model_metadata: dict[str, object] | None = None,
) -> dict[tuple[str, str], FixtureResponse]:
    result = routes_with_defaults()
    result[("GET", "/v2/models/demo-model")] = FixtureResponse(
        body=MODEL_METADATA if model_metadata is None else model_metadata
    )
    result[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
        status=status,
        body=echo_inference(
            values, tensor_name=tensor_name, datatype=datatype, shape=shape
        )
        if status == 200
        else {"error": "fixture inference failure"},
    )
    return result


class DifferentialAtlasTests(unittest.TestCase):
    def test_duplicate_case_ids_are_rejected_before_network(self) -> None:
        duplicate_suite = (comparison_case(), comparison_case())
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(routes([0.5, 1.0])) as candidate,
        ):
            with self.assertRaisesRegex(ValidationError, "must be unique"):
                compare_suite(
                    target(baseline.base_url),
                    target(candidate.base_url),
                    duplicate_suite,
                )
            self.assertEqual(baseline.requests, ())
            self.assertEqual(candidate.requests, ())

    def test_same_serialized_inputs_and_request_order_are_used_for_both_targets(
        self,
    ) -> None:
        suite = (comparison_case(), comparison_case())
        suite = (
            suite[0],
            GoldenTestCase(
                case_id="atlas-case-002",
                inputs=suite[1].inputs,
                expected_outputs=suite[1].expected_outputs,
            ),
        )
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(routes([0.5, 1.0])) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url), target(candidate.base_url), suite
            )
            baseline_posts = [
                item for item in baseline.requests if item.method == "POST"
            ]
            candidate_posts = [
                item for item in candidate.requests if item.method == "POST"
            ]
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(len(baseline_posts), 2)
        self.assertEqual(len(candidate_posts), 2)
        self.assertEqual(
            [item.body for item in baseline_posts],
            [item.body for item in candidate_posts],
        )
        self.assertEqual(
            [json.loads(item.body)["id"] for item in baseline_posts],
            ["atlas-case-001", "atlas-case-002"],
        )

    def test_numeric_change_within_tolerance_is_reported_not_hidden(self) -> None:
        with (
            LocalKServeFixture(routes([0.5005, 1.0005])) as baseline,
            LocalKServeFixture(routes([0.5010, 1.0005])) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
                atol=0.001,
                rtol=0.0,
            )
        self.assertEqual(report.outcome, GateOutcome.PASS)
        case = report.cases[0]
        self.assertEqual(case.classification, DifferenceClass.WITHIN_TOLERANCE_CHANGE)
        difference = case.differences[0]
        self.assertEqual(difference.changed_count, 1)
        self.assertEqual(difference.mismatch_count, 0)
        self.assertAlmostEqual(difference.max_absolute_difference, 0.0005)
        self.assertEqual(difference.max_absolute_index, "$[0]")

    def test_fp16_outputs_use_numeric_tolerance(self) -> None:
        baseline = BinaryTensorPayload("half", "FP16", (2,), [1.0, 2.0])
        within = BinaryTensorPayload("half", "FP16", (2,), [1.0078125, 2.0])
        divergent = BinaryTensorPayload("half", "FP16", (2,), [1.25, 2.0])

        tolerated = _tensor_difference(baseline, within, atol=0.01, rtol=0.0)
        failed = _tensor_difference(baseline, divergent, atol=0.01, rtol=0.0)

        self.assertIsNotNone(tolerated)
        assert tolerated is not None
        self.assertEqual(
            tolerated.classification, DifferenceClass.WITHIN_TOLERANCE_CHANGE
        )
        self.assertEqual(tolerated.changed_count, 1)
        self.assertEqual(tolerated.mismatch_count, 0)
        self.assertIsNotNone(failed)
        assert failed is not None
        self.assertEqual(failed.classification, DifferenceClass.NUMERIC_DIVERGENCE)
        self.assertEqual(failed.mismatch_count, 1)

    def test_bf16_outputs_use_numeric_tolerance(self) -> None:
        baseline = BinaryTensorPayload("bfloat", "BF16", (2,), [1.0, 2.0])
        within = BinaryTensorPayload("bfloat", "BF16", (2,), [1.00390625, 2.0])
        divergent = BinaryTensorPayload("bfloat", "BF16", (2,), [1.25, 2.0])

        tolerated = _tensor_difference(baseline, within, atol=0.005, rtol=0.0)
        failed = _tensor_difference(baseline, divergent, atol=0.005, rtol=0.0)

        self.assertIsNotNone(tolerated)
        assert tolerated is not None
        self.assertEqual(
            tolerated.classification, DifferenceClass.WITHIN_TOLERANCE_CHANGE
        )
        self.assertEqual(tolerated.changed_count, 1)
        self.assertEqual(tolerated.mismatch_count, 0)
        self.assertIsNotNone(failed)
        assert failed is not None
        self.assertEqual(failed.classification, DifferenceClass.NUMERIC_DIVERGENCE)
        self.assertEqual(failed.mismatch_count, 1)

    def test_bytes_output_differences_remain_exact_and_unclassified(self) -> None:
        baseline = BinaryTensorPayload("text", "BYTES", (1,), [b"alpha"])
        identical = BinaryTensorPayload("text", "BYTES", (1,), [b"alpha"])
        different = BinaryTensorPayload("text", "BYTES", (1,), [b"bravo"])

        self.assertIsNone(_tensor_difference(baseline, identical, atol=1.0, rtol=1.0))
        result = _tensor_difference(baseline, different, atol=1.0, rtol=1.0)
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.classification, DifferenceClass.UNCLASSIFIED)
        self.assertEqual(result.changed_count, 1)

    def test_numeric_divergence_reports_max_absolute_relative_and_index(self) -> None:
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(routes([0.6, 1.0])) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
                atol=0.001,
                rtol=0.0,
            )
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        difference = report.cases[0].differences[0]
        self.assertEqual(
            report.cases[0].classification, DifferenceClass.NUMERIC_DIVERGENCE
        )
        self.assertAlmostEqual(difference.max_absolute_difference, 0.1)
        self.assertAlmostEqual(difference.max_relative_difference, 0.2)
        self.assertEqual(difference.max_absolute_index, "$[0]")
        self.assertEqual(difference.atol, 0.001)

    def test_integer_differences_remain_exact_above_float_integer_precision(
        self,
    ) -> None:
        baseline_value = 2**60
        candidate_value = baseline_value + 1
        baseline_metadata = dict(MODEL_METADATA)
        baseline_metadata["outputs"] = [
            {"name": "output-0", "datatype": "INT64", "shape": [-1, 1]}
        ]
        baseline_routes = routes(
            [baseline_value],
            datatype="INT64",
            shape=[1, 1],
            model_metadata=baseline_metadata,
        )
        candidate_routes = routes(
            [candidate_value],
            datatype="INT64",
            shape=[1, 1],
            model_metadata=baseline_metadata,
        )
        integer_case = GoldenTestCase(
            case_id="int64-precision",
            inputs=comparison_case().inputs,
            expected_outputs=(
                TensorPayload("output-0", "INT64", (1, 1), [[baseline_value]]),
            ),
        )
        with (
            LocalKServeFixture(baseline_routes) as baseline,
            LocalKServeFixture(candidate_routes) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url), target(candidate.base_url), (integer_case,)
            )
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(
            report.cases[0].classification, DifferenceClass.NUMERIC_DIVERGENCE
        )
        self.assertEqual(report.cases[0].differences[0].max_absolute_difference, 1)

    def test_output_tensor_name_or_shape_change_is_structural_failure(self) -> None:
        for candidate_routes in (
            routes([0.5, 1.0], tensor_name="different-output"),
            routes([0.5, 1.0], shape=[2, 1]),
        ):
            with (
                self.subTest(candidate_routes=candidate_routes),
                LocalKServeFixture(routes([0.5, 1.0])) as baseline,
                LocalKServeFixture(candidate_routes) as candidate,
            ):
                report = compare_suite(
                    target(baseline.base_url),
                    target(candidate.base_url),
                    (comparison_case(),),
                )
            self.assertEqual(report.outcome, GateOutcome.FAIL)
            self.assertEqual(
                report.cases[0].classification,
                DifferenceClass.OUTPUT_STRUCTURE_CHANGE,
            )

    def test_response_model_versions_are_recorded_and_classified(self) -> None:
        baseline_routes = routes([0.5, 1.0])
        candidate_routes = routes([0.5, 1.0])
        baseline_routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
            body=echo_inference([0.5, 1.0], model_version="version-a")
        )
        candidate_routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
            body=echo_inference([0.5, 1.0], model_version="version-b")
        )
        with (
            LocalKServeFixture(baseline_routes) as baseline,
            LocalKServeFixture(candidate_routes) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
        case = report.cases[0]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(case.classification, DifferenceClass.UNCLASSIFIED)
        self.assertEqual(case.baseline_model_name, "demo-model")
        self.assertEqual(case.candidate_model_name, "demo-model")
        self.assertEqual(case.baseline_model_version, "version-a")
        self.assertEqual(case.candidate_model_version, "version-b")
        case_document = case.to_dict()
        self.assertEqual(case_document["baseline_model_version"], "version-a")
        self.assertEqual(case_document["candidate_model_version"], "version-b")

    def test_metadata_datatype_change_is_contract_breaking(self) -> None:
        changed_metadata = dict(MODEL_METADATA)
        changed_metadata["inputs"] = [
            {"name": "input-0", "datatype": "FP64", "shape": [-1, 4]}
        ]
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(
                routes([0.5, 1.0], model_metadata=changed_metadata)
            ) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(
            report.cases[0].classification,
            DifferenceClass.CONTRACT_BREAKING,
        )
        self.assertEqual(report.contract_diff.classification.value, "breaking")  # type: ignore[union-attr]

    def test_endpoint_transport_error_is_error_and_other_endpoint_is_still_called(
        self,
    ) -> None:
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(routes([0.5, 1.0], status=503)) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
            baseline_posts = [
                item for item in baseline.requests if item.method == "POST"
            ]
            candidate_posts = [
                item for item in candidate.requests if item.method == "POST"
            ]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].state, CheckState.ERROR)
        self.assertEqual(
            report.cases[0].classification, DifferenceClass.REQUEST_TRANSPORT_ERROR
        )
        self.assertEqual(report.cases[0].candidate_status_code, 503)
        self.assertEqual(len(baseline_posts), 1)
        self.assertEqual(len(candidate_posts), 1)

    def test_protocol_response_error_is_not_mislabeled_as_transport(self) -> None:
        bad_response = FixtureResponse(
            body=lambda request: {
                "id": json.loads(request.body.decode("utf-8"))["id"],
                "outputs": [
                    {
                        "name": "output-0",
                        "datatype": "FP32",
                        "shape": [1, 2],
                        "data": [0.5, 1.0],
                    }
                ],
            }
        )
        candidate_routes = routes([0.5, 1.0])
        candidate_routes[("POST", "/v2/models/demo-model/infer")] = bad_response
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(candidate_routes) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].classification, DifferenceClass.UNCLASSIFIED)
        self.assertEqual(
            report.cases[0].candidate_diagnostic_code, "PROTOCOL_RESPONSE_INVALID"
        )

    def test_discovery_failure_prevents_any_inference_request(self) -> None:
        bad_candidate = routes([0.5, 1.0])
        bad_candidate[("GET", "/v2/models/demo-model")] = FixtureResponse(status=404)
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(bad_candidate) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(
            report.cases[0].classification, DifferenceClass.REQUEST_TRANSPORT_ERROR
        )
        self.assertFalse(any(item.method == "POST" for item in baseline.requests))
        self.assertFalse(any(item.method == "POST" for item in candidate.requests))

    def test_malformed_metadata_discovery_is_unclassified_not_transport(self) -> None:
        malformed = routes([0.5, 1.0])
        malformed[("GET", "/v2/models/demo-model")] = FixtureResponse(
            body={"name": "demo-model", "inputs": []}
        )
        with (
            LocalKServeFixture(routes([0.5, 1.0])) as baseline,
            LocalKServeFixture(malformed) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url),
                target(candidate.base_url),
                (comparison_case(),),
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].classification, DifferenceClass.UNCLASSIFIED)
        self.assertFalse(any(item.method == "POST" for item in baseline.requests))
        self.assertFalse(any(item.method == "POST" for item in candidate.requests))

    def test_non_numeric_difference_is_unclassified_not_claimed_as_numeric(
        self,
    ) -> None:
        bool_case = GoldenTestCase(
            case_id="bool-output",
            inputs=comparison_case().inputs,
            expected_outputs=(
                TensorPayload("output-0", "BOOL", (1, 2), [[True, False]]),
            ),
        )
        baseline_metadata = dict(MODEL_METADATA)
        baseline_metadata["outputs"] = [
            {"name": "output-0", "datatype": "BOOL", "shape": [-1, 2]}
        ]
        candidate_routes = routes([1.0, 0.0], datatype="FP32")
        candidate_metadata = dict(MODEL_METADATA)
        candidate_metadata["outputs"] = [
            {"name": "output-0", "datatype": "BOOL", "shape": [-1, 2]}
        ]
        candidate_routes[("GET", "/v2/models/demo-model")] = FixtureResponse(
            body=candidate_metadata
        )
        candidate_routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
            body=echo_inference([False, False], datatype="BOOL", shape=[1, 2])
        )
        with (
            LocalKServeFixture(
                routes(
                    [True, False],
                    datatype="BOOL",
                    shape=[1, 2],
                    model_metadata=baseline_metadata,
                )
            ) as baseline,
            LocalKServeFixture(candidate_routes) as candidate,
        ):
            report = compare_suite(
                target(baseline.base_url), target(candidate.base_url), (bool_case,)
            )
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.cases[0].classification, DifferenceClass.UNCLASSIFIED)


if __name__ == "__main__":
    unittest.main()
