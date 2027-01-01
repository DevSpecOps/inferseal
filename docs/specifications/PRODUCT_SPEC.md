# InferSeal Product Specification

> This document preserves the original product and MVP scope used to establish the 1.x line. For current product intent, 2.0 scope and longer-range horizons, use the [Product Vision](../product/PRODUCT_VISION.md), [Product Charter](../product/PRODUCT_CHARTER.md) and [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md).

- Document ID: IG-PS-001
- Version: 0.2.0-draft
- Status: Original 1.x / MVP product baseline; long-term product direction is governed by `docs/product/` and `docs/roadmap/`
- Product: InferSeal
- Brand line: “Seal every inference. Trust every release.”
- Tagline: Deploy with confidence. Verify every inference.

## 1. Product statement

InferSeal is an independent, local-first verification toolkit for deployed machine-learning inference endpoints. It checks protocol health, model metadata and tensor contracts, runs user-supplied golden inference cases, measures request latency, compares endpoints, and evaluates explicit release policies. The post-1.0.0 development line has added N-way Runtime Parity, Verification Profiles, KServe V2 REST Binary Tensor support and KServe V2 gRPC through an opt-in extra; these 1.x development capabilities are not included in the immutable published PyPI 1.0.0 package. InferSeal emits machine-readable reports that show both the outcome and the exact scope of verification.

InferSeal is not a training framework, model registry, deployment platform, general observability stack, model explanation system, or unrestricted load-testing tool.

## 2. Product promise

A developer should be able to install InferSeal from PyPI, point it at a compatible inference endpoint, supply a small test suite and a policy, and obtain a reproducible PASS / FAIL / ERROR decision without installing a numerical or ML framework.

A PASS means that every required check declared by the selected policy was executed and passed against the supplied test inputs under the recorded conditions. It is not a proof that a model is universally correct, unbiased, safe, or fit for every business purpose.

## 3. Target users

- Python application developers integrating a served model.
- ML engineers validating a candidate model before promotion.
- MLOps, DevOps and platform engineers building deployment gates.
- Teams operating one or more inference servers across development, staging and production.
- Open-source serving-runtime authors who need protocol conformance and regression fixtures.

## 4. Core use cases

1. Inspect a KServe V2 REST endpoint and verify server/model readiness.
2. Discover a model's input/output metadata and scaffold a reviewed contract file.
3. Detect an incompatible change in a model's published input/output signature.
4. Execute a JSONL golden suite against an endpoint and compare returned tensors with expected outputs.
5. Measure sequential end-to-end request latency after warm-up.
6. Run one suite against baseline and candidate endpoints and produce per-case/per-tensor differences.
7. Apply a policy and fail a CI/CD job when required checks fail or cannot be completed.
8. Export a replay capsule for a failing case and reproduce it against another endpoint.
9. Verify an evidence receipt offline to determine what was checked, with which inputs and policy, and which checks were skipped.
10. (Phase 10 development) Replay one verified capsule across multiple named endpoints and compare every unordered endpoint pair without re-running inference requests for each pair.

## 5. Product principles

### 5.1 Dependency-free base installation

The base package MUST declare no mandatory runtime dependencies and the base/REST-only import paths MUST use only Python's standard library. An optional protocol feature may use a narrow, explicitly selected extra only when its dependency is pinned, separately audited and not imported by the base or REST-only path. Development/test tools are not runtime dependencies.

### 5.2 Protocol-first, framework-independent

The MVP MUST implement KServe / Open Inference Protocol V2 over HTTP/REST. It MUST NOT import, load, deserialize or execute target model artifacts, nor import PyTorch, TensorFlow, ONNX Runtime, NumPy or another ML framework.

### 5.3 Local-first and privacy-preserving

No telemetry, account, SaaS backend or external control plane is required. Requests are sent only to the explicitly configured target. Sensitive request/response bodies are not included in reports or capsules by default.

### 5.4 Explicit, fail-closed decisions

The final gate has exactly three outcomes: `PASS`, `FAIL`, and `ERROR`. Missing evidence, incomplete required checks, malformed protocol responses, timeouts, or internal failures MUST NOT be converted into PASS.

### 5.5 Explainable results

Each check produces a stable check identifier, status, scope, safe diagnostic, and evidence references. A result should identify why it passed or failed without unnecessarily exposing input values or credentials.

### 5.6 Conservative defaults

No automatic retries for inference POST requests; no hidden request sampling; no unbounded output capture; no implicit network redirects carrying credentials; no model artifact execution.

## 6. MVP scope

### Included

- Python 3.11 or newer.
- CLI and typed Python API.
- KServe V2 HTTP/REST server health, server metadata, model readiness, and model metadata checks.
- JSON tensor requests and responses with explicit supported-datatype rules.
- Model contract snapshots and semantic contract diffs.
- JSONL golden test suites and numeric tolerance comparison.
- Sequential benchmark with warm-up and documented percentile calculation.
- Baseline/candidate endpoint comparison with detailed per-case and per-tensor diagnostics.
- N-way capsule parity is in Phase 10 implementation on the main development branch; it is not included in the published 1.0.0 wheel yet.
- Explicit JSON policy evaluation.
- Versioned JSON report and evidence receipt with coverage accounting.
- First version of replay capsules built only from explicit test fixtures or explicit user opt-in.
- Discovery command that reads protocol metadata and creates draft configuration/contract files; it does not invent expected predictions.
- Offline receipt and capsule integrity verification.

### Excluded from MVP

- Model training, conversion, optimization or deployment.
- Direct model file loading or execution.
- Kubernetes operator/controller functionality.
- gRPC and KServe binary tensor transport are excluded from the original MVP scope; later 1.x phases add them as explicit opt-in transport features without changing the base install.
- Unrestricted or distributed load generation.
- Continuous production monitoring or drift detection from live data streams.
- Data quality profiling and ground-truth ML metric computation (accuracy, ROC-AUC, F1, etc.).
- LLM-as-a-judge, prompt evaluation or generative model scoring.
- Cloud service, hosted dashboard or telemetry.
- Automatic rollout, rollback or traffic shifting.

## 7. MVP success criteria

- A clean base install from a built wheel works without mandatory runtime dependencies; optional transports are installed only through an explicit extra.
- A developer can inspect a compliant KServe V2 REST endpoint and generate a reviewed contract scaffold.
- A test suite can be executed against a local test server and an actual compatible inference server.
- Contract drift, output mismatch, timeout, malformed response and policy failure are correctly distinguished.
- Benchmark outputs include sample count, warm-up count, p50/p95/p99, method and warnings for insufficient sample sizes.
- A PASS receipt contains complete coverage accounting for all required checks; skipped/not-run checks remain visible.
- A replay capsule can be verified and re-run against a new endpoint without the original CI workspace.
- The full supported OS/architecture/interpreter matrix and release-quality gates pass before a public major release.

## 8. Competitive positioning

InferSeal does not aim to reproduce the broad metric catalogue, dashboards, training lifecycle, model registry or serving-specific performance tuning of larger platforms. Its intended position is a small, framework-independent release verification CLI/API with zero mandatory runtime dependencies in its base installation (optional transports use explicit extras), protocol contracts, portable replay fixtures, per-tensor failure diagnostics and evidence receipts. See [Differentiation and competitive scan](../competitive/DIFFERENTIATION.md).

## 9. Licensing and distribution

- Product brand: `InferSeal`.
- PyPI distribution: `inferseal` (created and published; first public version `0.5.0` on 2026-12-31, stable `1.0.0` on 2027-01-01).
- Python import package: `inferseal`.
- Public command: `inferseal`.
- GitHub repository: `DevSpecOps/inferseal` (public; created and active).
- License: MIT (repository license file added).
- Runtime: CPython 3.11+ floor. The published 1.0.0 contract narrows the declared range to `>=3.11,<3.16` (CPython 3.11–3.15); the earlier 0.5.0 retains its original `>=3.11` metadata.
- Source layout: `src/inferseal/`.
- Capsule file extension: `.iscapsule`.
- Release policy: first public release is exactly `0.5.0` and must pass complete single-platform gates; no other `0.x` tags are eligible. From `1.x` onward, publish fifth-patch milestones (`X.Y.5`, `X.Y.10`, ...) after single-platform regression, quality/security and packaging gates; Apple Silicon is optional/non-blocking for these releases. Major releases (`X.0.0`) require the 25 mandatory OS/CPU/CPython configurations across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64. Apple Silicon ARM64 remains a manually dispatched, optional/non-blocking verification lane until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization and the full five-version native ARM64 manual lane passes, as specified in ADR-0020; a runner label or isolated successful job is insufficient. Do not report an unavailable optional run as PASS.

## 10. Open product boundary

The published 1.0.0 baseline includes single-endpoint operations and a two-endpoint `compare` command. N-way fleet parity is now under Phase 10 implementation as an additive 1.x development capability. It reuses the capsule/contract/comparison primitives and remains sequential, bounded and opt-in. The already-published 1.0.0 package is unchanged; parity will be publicly available only after a future eligible 1.x release passes its release gates.
