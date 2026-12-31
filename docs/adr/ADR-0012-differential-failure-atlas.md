# ADR-0012: Differential Failure Atlas

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Aggregate pass rates or latency deltas do not show which individual model outputs changed or why a test case failed.

## Decision

Compare baseline and candidate endpoint results for the same ordered golden suite. Report structural differences and bounded per-tensor numeric diagnostics, including max absolute/relative delta and element index/path where defined. Use evidence-based labels only; do not infer causal root causes.

## Consequences

- Each case is sent to the baseline first and candidate second, sequentially, with the same case ID and compact JSON serialization of the same immutable input tensors. Each inference POST is attempted once; there is no retry or concurrency.
- Endpoint discovery must pass before any inference POST is sent. A failed discovery produces ERROR and no partial inference comparison.
- The report includes observed HTTP status/diagnostic codes, per-case baseline/candidate response model names and versions, tensor names, datatype, shape and value differences. It must not infer why a difference happened.
- Contract metadata is classified with the conservative rules from ADR-0010. Breaking contract drift is FAIL; model identity/version/platform drift is ERROR/unclassified.
- Output datatype/shape/name mismatches are structural failures. Numeric datatypes use `abs(candidate - baseline) <= atol + rtol * abs(baseline)`. The report records maximum absolute difference, maximum relative difference where baseline is non-zero, and the multidimensional index path of the maximum absolute difference. Integer tensors preserve exact Python integer arithmetic, including values above `2**53`.
- BOOL and BYTES changes are not coerced into numbers. A differing non-numeric tensor is UNCLASSIFIED/ERROR; it is not assigned a numeric tolerance.
- The report retains aggregate counts and safe per-tensor numeric summaries but never includes raw input/output payload values by default. CLI terminal detail can be limited to 0–100 per-case tensor examples while a separately written, exclusive-create JSON report retains the complete bounded evidence.
- PASS for a comparison means no contract or output discrepancy exceeded the declared comparison rules; it is not a model-quality or accuracy claim.
