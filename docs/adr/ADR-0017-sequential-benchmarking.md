# ADR-0017: Sequential, Budgeted Inference Benchmarking

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Latency comparisons are meaningful only when the measurement scope, warm-up, sample statistics and workload limits are explicit. InferSeal is a verification CLI, not a load generator.

## Decision

- Benchmark one explicitly selected golden case against one KServe V2 target.
- Perform the configured number of sequential warm-up POSTs before measured samples. Warm-ups are excluded from latency statistics.
- Use Python's monotonic high-resolution `perf_counter_ns` clock to measure client-observed inference request duration. This includes transport, response parsing and protocol response validation performed by the inference call; it does not claim server-only compute latency.
- Report requested/completed warm-up and sample counts, every bounded sample latency, minimum, maximum, arithmetic mean, conventional median and p95/p99 nearest-rank percentiles. Nearest rank is one-based rank `ceil(p*n)`; p95 uses `p=0.95`, p99 uses `p=0.99`. Median uses the conventional midpoint average for an even sample count.
- Fewer than 30 measured samples produces an explicit low-sample warning. These are descriptive statistics, not confidence intervals or guarantees.
- Bound measured requests (1–10,000), warm-ups (0–1,000), and total duration (0.01–3,600 seconds). The deadline includes metadata acquisition and all warm-up/measured requests. No new request starts after the deadline; connection/read timeout for each request is reduced according to remaining budget. A timed-out/incomplete run is ERROR.
- Keep execution strictly sequential (concurrency 1); no throughput/load testing and no automatic inference POST retry.
- Reports disclose scope, limits, completed/requested counts, warnings and diagnostics. Missing statistics remain null; values are never fabricated.

## Consequences

- p95/p99 remain deterministic for a known sample vector and do not depend on third-party statistics packages.
- A small sample may still be useful for a smoke measurement but must not be presented as statistically robust.
- Client-observed latency must not be described as server-side model execution time.
- Benchmarking uses only explicit user-provided golden inputs and does not synthesize or mutate model data.
