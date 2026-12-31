"""Sequential, budgeted client-observed KServe V2 latency benchmark."""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

from inferseal import __version__
from inferseal.application.golden_testing import validate_payloads_against_metadata
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import InferSealError, InternalError, ValidationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.outcomes import GateOutcome
from inferseal.domain.test_cases import TestCase
from inferseal.protocols.kserve_v2_rest import KServeV2RestClient
from inferseal.transport.http_client import HttpTransport

MAX_BENCHMARK_REQUESTS = 10_000
MAX_WARMUP_REQUESTS = 1_000
MAX_BENCHMARK_DURATION_SECONDS = 3_600.0
LOW_SAMPLE_THRESHOLD = 30


def nearest_rank_percentile(samples: tuple[int, ...], percentile: float) -> int:
    """Return the nearest-rank statistic; ranks are ceil(p*n), one-based."""
    if not samples:
        raise ValidationError("Percentiles require at least one sample")
    if any(type(sample) is not int or sample < 0 for sample in samples):
        raise ValidationError(
            "Percentile samples must be non-negative integer nanoseconds"
        )
    if type(percentile) not in (int, float) or not 0 < percentile <= 1:
        raise ValidationError("Percentile must be greater than 0 and no more than 1")
    ordered = sorted(samples)
    rank = max(1, math.ceil(float(percentile) * len(ordered)))
    return ordered[rank - 1]


def _milliseconds(value_ns: int | float) -> float:
    return round(float(value_ns) / 1_000_000.0, 6)


def _bounded_target(target: TargetConfig, remaining_seconds: float) -> TargetConfig:
    """Constrain each socket phase to no more than half the remaining budget."""
    if remaining_seconds <= 0:
        raise ValidationError("Benchmark duration budget is exhausted")
    phase_timeout = remaining_seconds / 2.0
    return replace(
        target,
        connect_timeout_seconds=min(target.connect_timeout_seconds, phase_timeout),
        read_timeout_seconds=min(target.read_timeout_seconds, phase_timeout),
    )


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Immutable latency summary and explicit request-budget coverage."""

    target: TargetConfig
    case_id: str
    requested_samples: int
    requested_warmups: int
    completed_samples_ns: tuple[int, ...]
    completed_warmups: int
    model_signature: ModelSignature | None
    elapsed_seconds: float
    max_duration_seconds: float
    diagnostic_code: str | None = None
    error_summary: str | None = None
    budget_exceeded: bool = False

    @property
    def outcome(self) -> GateOutcome:
        if self.diagnostic_code is not None:
            return GateOutcome.ERROR
        if len(self.completed_samples_ns) != self.requested_samples:
            return GateOutcome.ERROR
        if self.completed_warmups != self.requested_warmups:
            return GateOutcome.ERROR
        return GateOutcome.PASS

    @property
    def statistics(self) -> dict[str, float | int | None]:
        samples = self.completed_samples_ns
        if not samples:
            return {
                "sample_count": 0,
                "min_ms": None,
                "max_ms": None,
                "mean_ms": None,
                "median_ms": None,
                "p95_ms": None,
                "p99_ms": None,
            }
        return {
            "sample_count": len(samples),
            "min_ms": _milliseconds(min(samples)),
            "max_ms": _milliseconds(max(samples)),
            "mean_ms": _milliseconds(statistics.fmean(samples)),
            "median_ms": _milliseconds(statistics.median(samples)),
            "p95_ms": _milliseconds(nearest_rank_percentile(samples, 0.95)),
            "p99_ms": _milliseconds(nearest_rank_percentile(samples, 0.99)),
        }

    @property
    def warnings(self) -> tuple[str, ...]:
        if len(self.completed_samples_ns) < LOW_SAMPLE_THRESHOLD:
            return (
                f"Low sample count: fewer than {LOW_SAMPLE_THRESHOLD} measured requests; "
                "latency percentiles are descriptive, not confidence bounds.",
            )
        return ()

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "schema_version": "inferseal.benchmark-report.v1",
            "inferseal_version": __version__,
            "outcome": self.outcome.value,
            "target": {
                "protocol": self.target.protocol,
                "base_url": self.target.base_url,
                "model_name": self.target.model_name,
                "model_version": self.target.model_version,
            },
            "case_id": self.case_id,
            "execution": {
                "mode": "sequential",
                "concurrency": 1,
                "automatic_post_retries": False,
                "latency_scope": "client-observed-end-to-end-request",
                "duration_budget_seconds": self.max_duration_seconds,
            },
            "requests": {
                "warmup_requested": self.requested_warmups,
                "warmup_completed": self.completed_warmups,
                "samples_requested": self.requested_samples,
                "samples_completed": len(self.completed_samples_ns),
            },
            "statistics": self.statistics,
            "sample_latencies_ms": [
                _milliseconds(item) for item in self.completed_samples_ns
            ],
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "warnings": list(self.warnings),
        }
        if self.model_signature is not None:
            value["model_signature"] = self.model_signature.to_dict()
        if self.diagnostic_code is not None:
            value["diagnostic_code"] = self.diagnostic_code
        if self.error_summary is not None:
            value["error"] = self.error_summary
        if self.budget_exceeded:
            value["budget_exceeded"] = True
        return value


def run_benchmark(
    target: TargetConfig,
    case: TestCase,
    *,
    request_count: int = 100,
    warmup_count: int = 10,
    max_duration_seconds: float = 300.0,
    environ: Mapping[str, str] | None = None,
    clock_ns: Callable[[], int] | None = None,
) -> BenchmarkReport:
    """Run one case sequentially with bounded warmups, samples and duration.

    The duration deadline prevents starting more requests after expiry. Each
    in-flight socket phase is also clamped to at most half the remaining time;
    an OS/network stack may still take slightly longer than the wall-clock
    budget to tear down a timed-out connection.
    """
    if (
        type(request_count) is not int
        or not 1 <= request_count <= MAX_BENCHMARK_REQUESTS
    ):
        raise ValidationError(
            f"request_count must be between 1 and {MAX_BENCHMARK_REQUESTS}"
        )
    if type(warmup_count) is not int or not 0 <= warmup_count <= MAX_WARMUP_REQUESTS:
        raise ValidationError(
            f"warmup_count must be between 0 and {MAX_WARMUP_REQUESTS}"
        )
    try:
        duration_is_finite = type(max_duration_seconds) in (
            int,
            float,
        ) and math.isfinite(float(max_duration_seconds))
    except OverflowError:
        duration_is_finite = False
    if (
        not duration_is_finite
        or not 0.01 <= max_duration_seconds <= MAX_BENCHMARK_DURATION_SECONDS
    ):
        raise ValidationError(
            "max_duration_seconds must be between 0.01 and 3600 seconds"
        )
    now_ns = time.perf_counter_ns if clock_ns is None else clock_ns
    started_ns = now_ns()
    deadline_ns = started_ns + int(float(max_duration_seconds) * 1_000_000_000)
    samples: list[int] = []
    completed_warmups = 0
    signature: ModelSignature | None = None
    diagnostic_code: str | None = None
    error_summary: str | None = None
    budget_exceeded = False

    def remaining_seconds() -> float:
        return (deadline_ns - now_ns()) / 1_000_000_000.0

    def fail_budget() -> None:
        nonlocal diagnostic_code, error_summary, budget_exceeded
        diagnostic_code = "BENCHMARK_TIME_BUDGET_EXCEEDED"
        error_summary = (
            "Benchmark duration budget expired before all requests completed"
        )
        budget_exceeded = True

    try:
        remaining = remaining_seconds()
        if remaining <= 0:
            fail_budget()
        else:
            bounded_target = _bounded_target(target, remaining)
            discovery_client = KServeV2RestClient(
                bounded_target,
                HttpTransport(bounded_target, environ=environ),
            )
            metadata = discovery_client.model_metadata()
            signature = metadata.signature
            validate_payloads_against_metadata(
                case.inputs,
                signature.inputs,
                exact_names=True,
                label="Benchmark input",
            )

            total_requests = warmup_count + request_count
            for request_index in range(total_requests):
                remaining = remaining_seconds()
                if remaining <= 0:
                    fail_budget()
                    break
                request_target = _bounded_target(target, remaining)
                client = KServeV2RestClient(
                    request_target,
                    HttpTransport(request_target, environ=environ),
                )
                is_warmup = request_index < warmup_count
                phase_index = (
                    request_index + 1 if is_warmup else request_index - warmup_count + 1
                )
                request_id = (
                    f"inferseal-benchmark-warmup-{phase_index:04d}"
                    if is_warmup
                    else f"inferseal-benchmark-sample-{phase_index:05d}"
                )
                request_started_ns = now_ns()
                response = client.infer(case.inputs, request_id=request_id)
                request_finished_ns = now_ns()
                validate_payloads_against_metadata(
                    response.outputs,
                    signature.outputs,
                    exact_names=True,
                    label="Benchmark output",
                )
                if request_finished_ns < request_started_ns:
                    raise InternalError("Benchmark monotonic clock moved backwards")
                elapsed_ns = request_finished_ns - request_started_ns
                if is_warmup:
                    completed_warmups += 1
                else:
                    samples.append(elapsed_ns)
                if request_finished_ns >= deadline_ns:
                    fail_budget()
                    break
    except InferSealError as exc:
        diagnostic_code = exc.diagnostic_code
        error_summary = str(exc)
    except Exception:
        diagnostic_code = InternalError.diagnostic_code
        error_summary = "Benchmark stopped after an unexpected internal error"

    finished_ns = now_ns()
    elapsed_seconds = max(0.0, (finished_ns - started_ns) / 1_000_000_000.0)
    return BenchmarkReport(
        target=target,
        case_id=case.case_id,
        requested_samples=request_count,
        requested_warmups=warmup_count,
        completed_samples_ns=tuple(samples),
        completed_warmups=completed_warmups,
        model_signature=signature,
        elapsed_seconds=elapsed_seconds,
        max_duration_seconds=float(max_duration_seconds),
        diagnostic_code=diagnostic_code,
        error_summary=error_summary,
        budget_exceeded=budget_exceeded,
    )
