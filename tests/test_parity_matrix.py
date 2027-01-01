"""N-way runtime parity tests: one POST per endpoint/case and all pairs in memory."""

from __future__ import annotations

import contextlib
import io
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema.exceptions import ValidationError as JSONSchemaValidationError

from inferseal.application.parity import (
    MAX_PARITY_INFERENCE_REQUESTS,
    MAX_PARITY_TARGETS,
    compare_capsule_matrix,
)
from inferseal.cli import main
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ValidationError
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.tensors import TensorPayload
from inferseal.evidence.capsule import export_capsule
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.schema_assertions import assert_schema_valid
from tests.test_replay import MODEL_METADATA, lock, policy, suite


def parity_routes(
    values: list[float],
    *,
    status: int = 200,
    metadata: dict[str, object] | None = None,
    output_datatype: str = "FP32",
) -> dict[tuple[str, str], FixtureResponse]:
    from tests.test_replay import routes

    result = routes(metadata=metadata, inference_status=200)

    def body(request: RecordedRequest) -> dict[str, object]:
        if status != 200:
            return {"error": "fixture inference failure"}
        request_document = json.loads(request.body.decode("utf-8"))
        return {
            "id": request_document["id"],
            "model_name": "replay-model",
            "model_version": "v1",
            "outputs": [
                {
                    "name": "y",
                    "datatype": output_datatype,
                    "shape": [1],
                    "data": (
                        [int(value) for value in values]
                        if output_datatype.startswith(("INT", "UINT"))
                        else values
                    ),
                }
            ],
        }

    result[("POST", "/v2/models/replay-model/infer")] = FixtureResponse(
        status=status, body=body
    )
    return result


def write_capsule(
    path: Path,
    *,
    case_count: int = 1,
    atol: float | None = None,
    rtol: float | None = None,
    input_datatype: str | None = None,
) -> None:
    original = suite()[0]
    if input_datatype is not None:
        original = replace(
            original,
            inputs=(
                TensorPayload(
                    name=original.inputs[0].name,
                    datatype=input_datatype,
                    shape=original.inputs[0].shape,
                    data=(1,)
                    if input_datatype.startswith(("INT", "UINT"))
                    else original.inputs[0].data,
                ),
            ),
        )
    cases = tuple(
        replace(original, case_id=f"parity-case-{index:03d}")
        for index in range(case_count)
    )
    export_capsule(
        path,
        suite=cases,
        case_ids=tuple(case.case_id for case in cases),
        policy=replace(
            policy(),
            atol=0.0 if atol is None else atol,
            rtol=0.0 if rtol is None else rtol,
        ),
        contract_lock=lock(),
    )


def target(base_url: str) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="replay-model")


def post_requests(server: LocalKServeFixture) -> tuple[RecordedRequest, ...]:
    return tuple(item for item in server.requests if item.method == "POST")


class RuntimeParityMatrixTests(unittest.TestCase):
    def test_three_targets_are_each_called_once_and_all_three_pairs_are_compared(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "parity.iscapsule"
            write_capsule(capsule_path, case_count=2)
            with (
                LocalKServeFixture(parity_routes([2.5])) as cpu,
                LocalKServeFixture(parity_routes([2.5])) as cuda,
                LocalKServeFixture(parity_routes([2.6])) as onnx,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "cpu": target(cpu.base_url),
                        "cuda": target(cuda.base_url),
                        "onnx": target(onnx.base_url),
                    },
                )
                posts = [post_requests(item) for item in (cpu, cuda, onnx)]

        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(report.requests_attempted, 6)
        self.assertEqual([len(items) for items in posts], [2, 2, 2])
        self.assertEqual(
            [(pair.left_target_id, pair.right_target_id) for pair in report.pairs],
            [("cpu", "cuda"), ("cpu", "onnx"), ("cuda", "onnx")],
        )
        self.assertEqual(
            [pair.outcome for pair in report.pairs],
            [GateOutcome.PASS, GateOutcome.FAIL, GateOutcome.FAIL],
        )
        for case_index in range(2):
            request_bodies = [items[case_index].body for items in posts]
            self.assertEqual(len(set(request_bodies)), 1)
            self.assertEqual(
                json.loads(request_bodies[0])["id"], f"parity-case-{case_index:03d}"
            )
        document = report.to_dict()
        assert_schema_valid(self, "parity-matrix-report.v1.schema.json", document)
        malformed_discovery = json.loads(json.dumps(document))
        malformed_discovery["targets"][0]["discovery"]["undeclared"] = True
        with self.assertRaises(JSONSchemaValidationError):
            assert_schema_valid(
                self, "parity-matrix-report.v1.schema.json", malformed_discovery
            )
        self.assertEqual(
            document["schema_version"], "inferseal.parity-matrix-report.v1"
        )
        self.assertEqual(document["summary"]["pair_count"], 3)
        self.assertEqual(document["summary"]["requests_attempted"], 6)
        self.assertTrue(
            document["semantics"][
                "all_target_case_preflights_completed_before_inference"
            ]
        )
        self.assertNotIn("2.5", json.dumps(document))
        self.assertNotIn("2.6", json.dumps(document))

    def test_all_discoveries_and_capsule_contract_checks_precede_every_post(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "preflight.iscapsule"
            write_capsule(capsule_path)
            changed_metadata = dict(MODEL_METADATA)
            changed_metadata["outputs"] = [
                {"name": "y", "datatype": "FP32", "shape": [1]}
            ]
            with (
                LocalKServeFixture(parity_routes([2.5])) as healthy,
                LocalKServeFixture(
                    parity_routes([2.5], metadata=changed_metadata)
                ) as breaking,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "healthy": target(healthy.base_url),
                        "breaking": target(breaking.base_url),
                    },
                )
                request_sets = (healthy.requests, breaking.requests)

        self.assertEqual(report.outcome, GateOutcome.FAIL)
        self.assertEqual(report.requests_attempted, 0)
        self.assertTrue(
            all(not post_requests(server) for server in (healthy, breaking))
        )
        self.assertEqual([pair.execution_status for pair in report.pairs], ["NOT_RUN"])
        self.assertEqual(
            [item.discovery.outcome for item in report.targets],
            [GateOutcome.PASS, GateOutcome.PASS],
        )
        self.assertEqual(report.targets[1].preflight_outcome, GateOutcome.FAIL)
        self.assertEqual(report.targets[1].case_input_preflight_outcome, "PASS")
        self.assertEqual(report.targets[1].metadata_freshness_outcome, "PASS")
        self.assertGreater(len(request_sets[0]), 0)
        self.assertGreater(len(request_sets[1]), 0)

    def test_one_failed_discovery_blocks_posts_to_every_target(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "discovery-fail.iscapsule"
            write_capsule(capsule_path)
            with (
                LocalKServeFixture(parity_routes([2.5])) as healthy,
                LocalKServeFixture(
                    {
                        ("GET", "/v2/health/live"): FixtureResponse(status=503),
                    }
                ) as unavailable,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "healthy": target(healthy.base_url),
                        "unavailable": target(unavailable.base_url),
                    },
                )
                all_requests = (healthy.requests, unavailable.requests)

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.requests_attempted, 0)
        assert_schema_valid(
            self, "parity-matrix-report.v1.schema.json", report.to_dict()
        )
        self.assertFalse(any(item.method == "POST" for item in all_requests[0]))
        self.assertFalse(any(item.method == "POST" for item in all_requests[1]))
        self.assertEqual(report.pairs[0].execution_status, "NOT_RUN")
        self.assertEqual(report.targets[0].case_input_preflight_outcome, "PASS")
        self.assertEqual(report.targets[1].case_input_preflight_outcome, "NOT_RUN")
        self.assertFalse(
            report.to_dict()["semantics"][
                "all_target_case_preflights_completed_before_inference"
            ]
        )
        self.assertIsNotNone(report.diagnostic_code)

    def test_invalid_capsule_inputs_for_any_target_block_every_post(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "input-mismatch.iscapsule"
            # The capsule lock still describes FP32, but the case itself declares INT64.
            write_capsule(capsule_path, input_datatype="INT64")
            with (
                LocalKServeFixture(parity_routes([2.5])) as first,
                LocalKServeFixture(parity_routes([2.5])) as second,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "first": target(first.base_url),
                        "second": target(second.base_url),
                    },
                )
                requests = (first.requests, second.requests)

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.requests_attempted, 0)
        self.assertEqual(report.diagnostic_code, "PARITY_CASE_INPUT_PREFLIGHT_ERROR")
        self.assertEqual(report.targets[0].preflight_outcome, GateOutcome.ERROR)
        self.assertEqual(report.targets[0].invalid_case_ids, ("parity-case-000",))
        self.assertFalse(any(item.method == "POST" for item in requests[0]))
        self.assertFalse(any(item.method == "POST" for item in requests[1]))
        self.assertTrue(
            all(pair.execution_status == "NOT_RUN" for pair in report.pairs)
        )
        assert_schema_valid(
            self, "parity-matrix-report.v1.schema.json", report.to_dict()
        )

    def test_model_metadata_change_after_discovery_blocks_all_inference_posts(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "metadata-race.iscapsule"
            write_capsule(capsule_path)
            changing_routes = parity_routes([2.5])
            metadata_calls = {"count": 0}

            def changing_metadata(_request: RecordedRequest) -> dict[str, object]:
                metadata_calls["count"] += 1
                value = dict(MODEL_METADATA)
                if metadata_calls["count"] >= 2:
                    value["platform"] = "onnxruntime_onnx_changed"
                return value

            changing_routes[("GET", "/v2/models/replay-model")] = FixtureResponse(
                body=changing_metadata
            )
            with (
                LocalKServeFixture(changing_routes) as changing,
                LocalKServeFixture(parity_routes([2.5])) as stable,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "changing": target(changing.base_url),
                        "stable": target(stable.base_url),
                    },
                )
                request_sets = (changing.requests, stable.requests)

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.diagnostic_code, "PARITY_METADATA_FRESHNESS_ERROR")
        self.assertEqual(report.requests_attempted, 0)
        self.assertEqual(metadata_calls["count"], 2)
        self.assertEqual(
            [
                sum(
                    item.method == "GET" and item.path == "/v2/models/replay-model"
                    for item in requests
                )
                for requests in request_sets
            ],
            [2, 2],
        )
        self.assertFalse(any(item.method == "POST" for item in request_sets[0]))
        self.assertFalse(any(item.method == "POST" for item in request_sets[1]))
        self.assertEqual(report.targets[0].metadata_freshness_outcome, "ERROR")
        self.assertEqual(
            report.targets[0].freshness_diagnostic_code,
            "PARITY_MODEL_CHANGED_AFTER_DISCOVERY",
        )
        self.assertNotEqual(
            report.targets[0].contract_fingerprint,
            report.targets[0].refreshed_contract_fingerprint,
        )
        self.assertEqual(report.targets[1].metadata_freshness_outcome, "PASS")
        self.assertTrue(
            report.to_dict()["semantics"][
                "all_target_metadata_rechecked_before_inference"
            ]
        )
        self.assertTrue(
            all(pair.execution_status == "NOT_RUN" for pair in report.pairs)
        )
        assert_schema_valid(
            self, "parity-matrix-report.v1.schema.json", report.to_dict()
        )

    def test_request_error_affects_only_pairs_containing_the_failed_target(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "request-error.iscapsule"
            write_capsule(capsule_path)
            with (
                LocalKServeFixture(parity_routes([2.5])) as first,
                LocalKServeFixture(parity_routes([2.5])) as second,
                LocalKServeFixture(parity_routes([2.5], status=503)) as failed,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "first": target(first.base_url),
                        "second": target(second.base_url),
                        "failed": target(failed.base_url),
                    },
                )
                posts = [post_requests(item) for item in (first, second, failed)]

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.requests_attempted, 3)
        assert_schema_valid(
            self, "parity-matrix-report.v1.schema.json", report.to_dict()
        )
        self.assertEqual([len(items) for items in posts], [1, 1, 1])
        self.assertEqual(
            [pair.outcome for pair in report.pairs],
            [GateOutcome.PASS, GateOutcome.ERROR, GateOutcome.ERROR],
        )
        self.assertEqual(report.pairs[1].cases[0].right_status_code, 503)
        self.assertEqual(report.pairs[2].cases[0].right_status_code, 503)

    def test_inference_response_is_validated_and_error_is_pair_local(self) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "response-shape.iscapsule"
            write_capsule(capsule_path)
            with (
                LocalKServeFixture(
                    parity_routes([2.5], output_datatype="INT64")
                ) as malformed,
                LocalKServeFixture(parity_routes([2.5])) as first,
                LocalKServeFixture(parity_routes([2.5])) as second,
            ):
                report = compare_capsule_matrix(
                    capsule_path,
                    {
                        "malformed": target(malformed.base_url),
                        "first": target(first.base_url),
                        "second": target(second.base_url),
                    },
                )
                post_counts = [
                    len(post_requests(item)) for item in (malformed, first, second)
                ]

        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.requests_attempted, 3)
        self.assertEqual(post_counts, [1, 1, 1])
        self.assertEqual(
            [pair.outcome for pair in report.pairs],
            [GateOutcome.ERROR, GateOutcome.ERROR, GateOutcome.PASS],
        )
        self.assertEqual(report.pairs[0].cases[0].left_status_code, 200)
        self.assertIsNotNone(report.pairs[0].cases[0].left_diagnostic_code)
        self.assertTrue(
            report.to_dict()["semantics"][
                "inference_responses_validated_against_model_metadata"
            ]
        )
        assert_schema_valid(
            self, "parity-matrix-report.v1.schema.json", report.to_dict()
        )

    def test_relative_tolerance_is_left_anchored_and_direction_is_recorded(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "directional.iscapsule"
            write_capsule(capsule_path, rtol=0.1)
            with (
                LocalKServeFixture(parity_routes([10.0])) as small,
                LocalKServeFixture(parity_routes([11.05])) as large,
            ):
                left_small = compare_capsule_matrix(
                    capsule_path,
                    {"small": target(small.base_url), "large": target(large.base_url)},
                )
                left_large = compare_capsule_matrix(
                    capsule_path,
                    {"large": target(large.base_url), "small": target(small.base_url)},
                )

        self.assertEqual(left_small.pairs[0].outcome, GateOutcome.FAIL)
        self.assertEqual(left_large.pairs[0].outcome, GateOutcome.PASS)
        self.assertEqual(left_small.pairs[0].to_dict()["direction"], "left-to-right")
        self.assertEqual(
            left_small.to_dict()["semantics"]["relative_tolerance_reference"],
            "left-output",
        )
        self.assertEqual(left_large.pairs[0].left_target_id, "large")

    def test_target_count_ids_and_work_budgets_are_validated_before_network(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            capsule_path = Path(directory) / "bounds.iscapsule"
            write_capsule(capsule_path)
            dummy = target("http://127.0.0.1:1")
            with self.assertRaisesRegex(ValidationError, "between 2"):
                compare_capsule_matrix(capsule_path, {"only": dummy})
            with self.assertRaisesRegex(ValidationError, "unique ignoring case"):
                compare_capsule_matrix(capsule_path, {"GPU": dummy, "gpu": dummy})
            with self.assertRaisesRegex(ValidationError, "target IDs"):
                compare_capsule_matrix(
                    capsule_path, {"not valid": dummy, "other": dummy}
                )
            with self.assertRaisesRegex(ValidationError, "between 2 and 8"):
                compare_capsule_matrix(
                    capsule_path,
                    {
                        f"target-{index}": dummy
                        for index in range(MAX_PARITY_TARGETS + 1)
                    },
                )

            large_capsule = Path(directory) / "large.iscapsule"
            case_count = MAX_PARITY_INFERENCE_REQUESTS // 2 + 1
            write_capsule(large_capsule, case_count=case_count)
            with self.assertRaisesRegex(ValidationError, "inference requests"):
                compare_capsule_matrix(large_capsule, {"one": dummy, "two": dummy})

    def test_cli_parity_command_writes_exclusive_report_and_emits_json(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            capsule_path = root / "cli-parity.iscapsule"
            report_path = root / "parity-report.json"
            write_capsule(capsule_path)
            target_paths = (root / "cpu.json", root / "cuda.json")
            with (
                LocalKServeFixture(parity_routes([2.5])) as cpu,
                LocalKServeFixture(parity_routes([2.5])) as cuda,
            ):
                target_paths[0].write_text(
                    json.dumps(target(cpu.base_url).to_dict()), encoding="utf-8"
                )
                target_paths[1].write_text(
                    json.dumps(target(cuda.base_url).to_dict()), encoding="utf-8"
                )
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exit_code = main(
                        [
                            "parity",
                            "--capsule",
                            str(capsule_path),
                            "--target",
                            f"cpu={target_paths[0]}",
                            "--target",
                            f"cuda={target_paths[1]}",
                            "--report",
                            str(report_path),
                            "--format",
                            "json",
                        ]
                    )
            report = json.loads(stdout.getvalue())
            persisted = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(report["outcome"], "PASS")
        self.assertEqual(persisted, report)
        self.assertEqual(report["matrix"]["target_order"], ["cpu", "cuda"])
        self.assertTrue(
            all(
                item["execution_status"] == "COMPLETED"
                for item in report["matrix"]["pairs"]
            )
        )


if __name__ == "__main__":
    unittest.main()
