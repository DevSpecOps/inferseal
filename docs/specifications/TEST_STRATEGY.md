# InferSeal Test Strategy

- Document ID: IG-TEST-001
- Version: 0.1.0-draft
- Status: DRAFT

## 1. Test layers

### Unit tests

Pure domain behavior: canonical JSON, contract fingerprinting/diffing, tensor shape/count validation, numeric tolerances, comparison diagnostics, policy truth table, coverage arithmetic, percentile calculations and redaction.

### Protocol contract tests

Local deterministic HTTP server fixtures for all KServe V2 REST endpoints and response forms: valid responses, protocol errors, invalid status codes, missing fields, wrong types, malformed JSON, unexpected model identity, versioned paths, dynamic dimensions and unknown extensions.

### Integration tests

End-to-end CLI and Python API tests against a local mock inference server. Include discovery, contract freeze/diff, golden test, two-endpoint compare, gate receipt, capsule export/verify/replay and offline report verification.

### Security tests

TLS verification, cross-origin redirects, credentials not forwarded, token redaction, oversized request/response, ZIP traversal, duplicate members, hash mismatch, malformed JSON, malicious error strings, path handling and no import/exec of model artifacts.

### Packaging tests

Build wheel and sdist; inspect metadata to prove no `Requires-Dist` runtime dependencies; install wheel in a clean environment; run CLI smoke test; validate wheel contents and sdist contents.

## 2. Test environments

The release support target is Linux, Windows and macOS on x86_64 and ARM64 where official CPython is available. The project keeps distinct test status per OS/architecture/interpreter. Infrastructure allocation failures are not test passes and do not justify removing a matrix leg.

## 3. Test data

All protocol fixtures and mock endpoints must be local and deterministic. Golden test inputs must be synthetic. Never include production credentials, private customer data or real secret values in repository fixtures.

## 4. Determinism

Tests must use fixed request sequences and synthetic outputs. No public external service is required. Time-dependent tests should inject a clock or assert bounded invariants, not rely on sleep timing. Benchmark percentile tests use fixed sample arrays.

## 5. Quality gates

Required local checks are pytest, Ruff lint/format, strict mypy, Bandit and package build/wheel validation. Trivy is used where relevant for repository/artifact scanning; no runtime dependency is introduced. CI runs all required checks on the declared major-release matrix.

## 6. End-to-end acceptance fixture

At least one mock KServe endpoint must implement:

- server metadata, liveness and readiness;
- model metadata with fixed and dynamic dimensions;
- model readiness;
- valid inference responses;
- deterministic numeric mismatch;
- structural output mismatch;
- timeout and malformed response paths.

A second mock endpoint must support baseline/candidate comparison. Tests prove that the same serialized case is sent to both endpoints in identical order.

## 7. Release gate

A release candidate is not publishable until the full required matrix passes, packaging is clean, runtime dependency metadata is empty, the current upstream protocol/compatibility review is recorded, documentation matches implementation, and all open critical/high security findings are resolved or explicitly accepted with documented rationale.
