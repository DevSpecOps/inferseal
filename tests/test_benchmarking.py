"""Deterministic tests for the sequential, budgeted latency benchmark."""

from __future__ import annotations

import json
import unittest

from inferseal.application.benchmarking import (
    BenchmarkReport,
    nearest_rank_percentile,
    run_benchmark,
)
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ValidationError
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as GoldenTestCase
from tests.helpers.kserve_server import (
    FixtureResponse,
    LocalKServeFixture,
    RecordedRequest,
)
from tests.test_kserve_v2_rest import MODEL_METADATA, routes_with_defaults


def benchmark_case() -> GoldenTestCase:
    return GoldenTestCase(
        case_id="benchmark-vector",
        inputs=(TensorPayload("input-0", "FP32", (1, 4), [0.1, 0.2, 0.3, 0.4]),),
    )


def target(base_url: str, **kwargs: object) -> TargetConfig:
    return TargetConfig(base_url=base_url, model_name="demo-model", **kwargs)


def infer_response(request: RecordedRequest) -> dict[str, object]:
    request_document = json.loads(request.body.decode("utf-8"))
    return {
        "id": request_document["id"],
        "model_name": "demo-model",
        "outputs": [
            {
                "name": "output-0",
                "datatype": "FP32",
                "shape": [1, 2],
                "data": [0.5, 1.0],
            }
        ],
    }


def benchmark_routes(
    *, delay_seconds: float = 0.0
) -> dict[tuple[str, str], FixtureResponse]:
    routes = routes_with_defaults()
    routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=MODEL_METADATA)
    routes[("POST", "/v2/models/demo-model/infer")] = FixtureResponse(
        body=infer_response,
        delay_seconds=delay_seconds,
    )
    return routes


class PercentileTests(unittest.TestCase):
    def test_nearest_rank_p95_and_p99(self) -> None:
        samples = tuple(range(1, 101))
        self.assertEqual(nearest_rank_percentile(samples, 0.95), 95)
        self.assertEqual(nearest_rank_percentile(samples, 0.99), 99)
        self.assertEqual(nearest_rank_percentile((10, 20, 30, 40), 0.5), 20)

    def test_nearest_rank_rejects_empty_or_invalid_inputs(self) -> None:
        for samples, percentile in (
            ((), 0.95),
            ((1, 2), 0),
            ((1, -2), 0.9),
            ((1.0,), 0.9),
        ):
            with self.subTest(samples=samples, percentile=percentile):
                with self.assertRaises(ValidationError):
                    nearest_rank_percentile(samples, percentile)  # type: ignore[arg-type]


class BenchmarkTests(unittest.TestCase):
    def test_sequential_warmup_and_sample_request_order(self) -> None:
        with LocalKServeFixture(benchmark_routes()) as server:
            report = run_benchmark(
                target(server.base_url),
                benchmark_case(),
                request_count=4,
                warmup_count=3,
            )
            inference_requests = [
                item for item in server.requests if item.method == "POST"
            ]
        self.assertEqual(report.outcome, GateOutcome.PASS)
        self.assertEqual(report.completed_warmups, 3)
        self.assertEqual(len(report.completed_samples_ns), 4)
        self.assertEqual(
            [
                json.loads(item.body.decode("utf-8"))["id"]
                for item in inference_requests
            ],
            [
                "inferseal-benchmark-warmup-0001",
                "inferseal-benchmark-warmup-0002",
                "inferseal-benchmark-warmup-0003",
                "inferseal-benchmark-sample-00001",
                "inferseal-benchmark-sample-00002",
                "inferseal-benchmark-sample-00003",
                "inferseal-benchmark-sample-00004",
            ],
        )
        self.assertEqual(len(inference_requests), 7)
        self.assertTrue(report.warnings)
        self.assertEqual(report.to_dict()["execution"]["concurrency"], 1)  # type: ignore[index]
        self.assertFalse(report.to_dict()["execution"]["automatic_post_retries"])  # type: ignore[index]

    def test_statistics_use_median_and_nearest_rank(self) -> None:
        report = BenchmarkReport(
            target=target("http://127.0.0.1:8000"),
            case_id="statistics",
            requested_samples=4,
            requested_warmups=0,
            completed_samples_ns=(1_000_000, 2_000_000, 3_000_000, 4_000_000),
            completed_warmups=0,
            model_signature=None,
            elapsed_seconds=0.01,
            max_duration_seconds=1.0,
        )
        self.assertEqual(report.statistics["median_ms"], 2.5)
        self.assertEqual(report.statistics["p95_ms"], 4.0)
        self.assertEqual(report.statistics["p99_ms"], 4.0)
        self.assertEqual(report.statistics["mean_ms"], 2.5)

    def test_duration_budget_stops_additional_requests_and_returns_error(self) -> None:
        class DeadlineClock:
            calls = 0

            def __call__(self) -> int:
                self.calls += 1
                if self.calls <= 4:
                    return 0
                return 31_000_000_000 + (self.calls - 5) * 1_000_000_000

        with LocalKServeFixture(benchmark_routes()) as server:
            report = run_benchmark(
                target(server.base_url),
                benchmark_case(),
                request_count=3,
                warmup_count=0,
                # Keep real loopback I/O well inside its socket timeout; the
                # injected clock deterministically expires the 30-second budget
                # after the first sample, independent of host scheduling jitter.
                max_duration_seconds=30.0,
                clock_ns=DeadlineClock(),
            )
            inference_requests = [
                item for item in server.requests if item.method == "POST"
            ]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertTrue(report.budget_exceeded)
        self.assertEqual(report.diagnostic_code, "BENCHMARK_TIME_BUDGET_EXCEEDED")
        self.assertEqual(len(inference_requests), 1)
        self.assertEqual(len(report.completed_samples_ns), 1)

    def test_target_read_timeout_is_enforced_without_retry(self) -> None:
        with LocalKServeFixture(benchmark_routes(delay_seconds=0.08)) as server:
            report = run_benchmark(
                target(server.base_url, read_timeout_seconds=0.01),
                benchmark_case(),
                request_count=3,
                warmup_count=0,
                max_duration_seconds=0.2,
            )
            inference_requests = [
                item for item in server.requests if item.method == "POST"
            ]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(report.diagnostic_code, "TRANSPORT_FAILED")
        self.assertEqual(len(inference_requests), 1)
        self.assertEqual(len(report.completed_samples_ns), 0)

    def test_input_validation_failure_prevents_inference_post(self) -> None:
        bad_case = GoldenTestCase(
            case_id="wrong-input",
            inputs=(TensorPayload("wrong-name", "FP32", (1, 4), [1.0, 2.0, 3.0, 4.0]),),
        )
        with LocalKServeFixture(benchmark_routes()) as server:
            report = run_benchmark(
                target(server.base_url),
                bad_case,
                request_count=1,
                warmup_count=0,
            )
            methods = [item.method for item in server.requests]
        self.assertEqual(report.outcome, GateOutcome.ERROR)
        self.assertEqual(methods, ["GET"])

    def test_request_count_warmup_and_duration_budgets_are_validated(self) -> None:
        for kwargs in (
            {"request_count": 0},
            {"request_count": 10_001},
            {"warmup_count": -1},
            {"warmup_count": 1_001},
            {"max_duration_seconds": 0},
            {"max_duration_seconds": 3_601},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValidationError):
                    run_benchmark(
                        target("http://127.0.0.1:8000"),
                        benchmark_case(),
                        **kwargs,
                    )

    def test_report_statistics_empty_are_null_not_fabricated(self) -> None:
        report = BenchmarkReport(
            target=target("http://127.0.0.1:8000"),
            case_id="no-samples",
            requested_samples=2,
            requested_warmups=0,
            completed_samples_ns=(),
            completed_warmups=0,
            model_signature=None,
            elapsed_seconds=0.0,
            max_duration_seconds=1.0,
            diagnostic_code="BENCHMARK_TIME_BUDGET_EXCEEDED",
        )
        self.assertIsNone(report.statistics["mean_ms"])
        self.assertEqual(report.outcome, GateOutcome.ERROR)


if __name__ == "__main__":
    unittest.main()
