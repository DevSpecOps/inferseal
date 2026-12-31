# InferSeal Test Strategy

- Document ID: IG-TEST-001
- Version: 0.1.0-draft
- Status: DRAFT

## 1. Test layers

### Unit tests

Pure domain behavior: canonical JSON, contract fingerprinting/diffing, tensor shape/count/datatype validation, numeric tolerances, comparison diagnostics, policy truth table, coverage arithmetic, percentile calculations and redaction.

### Protocol contract tests

Local deterministic HTTP server fixtures for all KServe V2 REST endpoints and response forms: valid responses, protocol errors, invalid status codes, missing fields, wrong types, malformed JSON, unexpected model identity, versioned paths, dynamic dimensions and unknown extensions.

### Integration tests

End-to-end CLI and Python API tests against a local mock inference server. Include discovery, contract freeze/diff, golden test, two-endpoint compare, gate receipt, capsule export/verify/replay and offline report verification.

### Security tests

TLS verification, cross-origin redirects, credentials not forwarded, token redaction, oversized request/response, ZIP traversal, duplicate members, hash mismatch, malformed JSON, malicious error strings, path handling and no import/exec of model artifacts.

### Packaging tests

Build wheel and sdist; inspect metadata to prove no `Requires-Dist` runtime dependencies; install wheel in a clean environment; run CLI smoke test; validate wheel contents and sdist contents.

## 2. Test environments

The supported release matrix is Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64/Apple Silicon ARM64, across CPython 3.11–3.15. Every pull request runs the complete test suite on Linux x86_64 / CPython 3.11. Fifth-patch milestone releases use the same single-platform regression gate and may run Apple Silicon as an optional, non-blocking check. Major releases (`X.0.0`) must pass every OS/CPU/interpreter combination; Apple Silicon is mandatory. The project keeps distinct test status per combination. Infrastructure allocation failures are not test passes and do not justify removing a mandatory major-release matrix leg.

## 3. Test data

All protocol fixtures and mock endpoints must be local and deterministic. Golden test inputs must be synthetic. Never include production credentials, private customer data or real secret values in repository fixtures.

## 4. Determinism

Tests must use fixed request sequences and synthetic outputs. No public external service is required. Time-dependent tests should inject a clock or assert bounded invariants, not rely on sleep timing. Benchmark percentile tests use fixed sample arrays.

## 5. Quality gates

Required PR/release checks are the complete pytest suite on the baseline Linux x86_64 / CPython 3.11 runner, Ruff lint/format, strict mypy, Bandit, compileall, wheel/sdist build, distribution metadata validation, Twine and clean wheel installation. Trivy is used where relevant for repository/artifact scanning; no runtime dependency is introduced. Major releases additionally run all 30 six-platform/architecture × five-interpreter combinations: 25 independent matrix jobs and one native Apple Silicon job that sequentially sets up, audits and tests CPython 3.11–3.15. Apple Silicon is optional and non-blocking only for fifth-patch milestone releases.

## 6. End-to-end acceptance fixture

At least one mock KServe endpoint must implement:

- server metadata, liveness and readiness;
- model metadata with fixed and dynamic dimensions;
- model readiness;
- valid inference responses with mandatory matching request ID and model identity;
- deterministic numeric mismatch and tolerance boundaries;
- structural output mismatch, unsupported datatype, and malformed tensor values;
- POST redirect and disconnect paths proving no retry or redirect-follow;
- baseline/candidate same-request body equality, request-ID preservation, endpoint failure isolation and output-difference classification;
- known-sample benchmark statistics (median and nearest-rank p95/p99), sequential warm-up order, request/duration budgets and low-sample warnings;
- timeout and malformed response paths.

A second mock endpoint must support baseline/candidate comparison. Tests prove that the same serialized case is sent to both endpoints in identical order.

## 7. Release gate

A fifth-patch milestone is not publishable until the single-platform full test suite, static/security checks and packaging gates pass, runtime dependency metadata is empty, documentation matches implementation, and all open critical/high security findings are resolved or explicitly accepted with documented rationale. A major release (`X.0.0`) additionally requires every OS/CPU/CPython matrix leg, including macOS Apple Silicon, to pass. Infrastructure failures remain unresolved blockers for major releases.
