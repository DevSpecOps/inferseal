# ADR-0012: Differential Failure Atlas

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

Aggregate pass rates or latency deltas do not show which individual model outputs changed or why a test case failed.

## Decision

Compare baseline and candidate endpoint results for the same ordered golden suite. Report structural differences and bounded per-tensor numeric diagnostics, including max absolute/relative delta and element index/path where defined. Use evidence-based labels only; do not infer causal root causes.

## Consequences

- Numeric semantics for datatypes, NaN/Infinity and tolerances must be specified.
- Detailed mismatch output must be bounded and privacy-conscious.
- Comparison is not a substitute for ground-truth model evaluation metrics.
