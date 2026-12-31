# ADR-0006: Sequential Execution in MVP

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Parallel requests complicate reproducibility, server load interpretation and resource limits. The MVP's first goal is trustworthy functional verification, not maximum throughput.

## Decision

Golden suite execution, baseline/candidate comparison per case and benchmark requests are sequential in MVP. Suite order is preserved. No automatic retries of inference POST requests are performed.

## Consequences

- Results are easier to reproduce and diagnose.
- Benchmark values describe sequential client-observed latency.
- Concurrency and load-generation profiles are deferred and must be designed separately.
