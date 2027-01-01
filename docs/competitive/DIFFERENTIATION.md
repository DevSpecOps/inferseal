# InferSeal Differentiation and Competitive Scan

- Document ID: IG-MKT-001
- Version: 0.1.0-draft
- Research date: 2026-12-31
- Status: directional scan, not an exhaustive product teardown

## 0. Naming and package namespace — implemented

The unified identity is implemented and publicly released:

- Product brand: **InferSeal**.
- PyPI distribution: `inferseal` — first public release `0.5.0` published on 2026-12-31.
- Python import package: `inferseal`.
- Console command: `inferseal`.
- GitHub repository: `DevSpecOps/inferseal`.

The earlier project-name and PyPI-name checks in the initial draft were pre-creation observations and are historical only. The project now exists on PyPI, and the OIDC Trusted Publisher is verified against repository `DevSpecOps/inferseal`, workflow `publish.yml` and environment `pypi`. See [the publishing record](../PUBLISHING.md).

## 1. Why a narrow position is necessary

Basic model evaluation, metrics, monitoring, and inference performance tooling already exist. InferSeal must not claim uniqueness for ordinary latency measurement, golden tests, threshold checks, or model comparison.

Publicly documented examples reviewed:

- MLflow documents built-in classification/regression metrics and visualizations, plus custom evaluators. See https://mlflow.org/docs/latest/ml/evaluation and https://www.mlflow.org/classical-ml/model-evaluation/.
- Evidently describes an open-source evaluation, testing and monitoring framework for ML/LLM systems with a broad metric catalogue and custom metrics. See https://github.com/evidentlyai/evidently.
- NVIDIA Triton Perf Analyzer and Model Analyzer cover inference performance measurement, configuration exploration and performance reports. See https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/performance_tuning.html and https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/perf_benchmark/model-analyzer-README.html.
- KServe / Open Inference Protocol V2 standardizes health, server/model metadata and inference endpoints over REST and/or gRPC. It is a protocol foundation, not a complete cross-vendor release verification product. See https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/.
- Adjacent projects such as [infer-check](https://pypi.org/project/infer-check/) and [gatecheck](https://pypi.org/project/gatecheck/) demonstrate demand for model/LLM regression checks and CI gates. Their publicly described scope is adjacent rather than identical to InferSeal's KServe V2 contract-first focus.

This scan is based on public documentation, not source-code audits or a feature-by-feature test of every commercial tier. It cannot prove that a capability does not exist in any competitor product or private edition.

## 2. Intended differentiation

InferSeal should differentiate by combining five capabilities into one local, framework-neutral workflow:

1. **Discover-to-contract bootstrap** — inspect a V2 endpoint and generate a draft config and input/output contract from its metadata. The generated artifact is explicitly a draft; expected outputs and business acceptance rules must be supplied by a human.
2. **Contract Lock / Drift Sentinel** — canonicalize model signature metadata into a stable fingerprint, compare it with an approved contract lock, and classify compatible, additive, breaking or unclassified changes. This detects a server that remains healthy while its input/output interface changes.
3. **Replay Capsules** — portable, self-contained regression bundles containing selected explicit test cases, approved expected outputs, contract snapshot, policy reference and integrity hashes. Capsules can be verified offline and replayed against a different endpoint. Capture of live traffic is not enabled by default.
4. **Proof-Carrying Gate Receipt** — a report that accounts for every required check as PASS, FAIL, SKIPPED or NOT_RUN; binds the run to hashes of its suite, policy and contract; records safe target/protocol metadata and run parameters; and can be verified offline. It attests to the execution evidence and coverage, not to universal model correctness.
5. **Differential Failure Atlas** — comparison diagnostics at test-case, output-tensor and element level: shape/dtype/name changes, maximum absolute/relative error, first/top differing indices, and stable failure categories. It must not infer causal explanations unsupported by the observations.

A sixth differentiator, **Runtime Parity Matrix**, is being implemented in Phase 10 on the main development branch: execute one verified capsule against 2–8 named endpoints (for example CPU/GPU, framework/backend or staging/production) and generate a pairwise parity matrix with environment identity and contract fingerprints. This is not part of the published PyPI 1.0.0 release yet.

## 3. Product experience: one workflow

```text
inferseal discover  -> draft target + contract
inferseal contract freeze -> approved signature lock
inferseal test      -> run golden suite
inferseal compare   -> differential failure atlas
inferseal capsule export -> portable replay artifact
inferseal gate      -> PASS / FAIL / ERROR + receipt
inferseal verify    -> offline evidence integrity check
```

## 4. Guardrails against false differentiation

- Never advertise a feature as "not available anywhere else" without a reproducible, dated competitive review.
- Prefer wording such as "InferSeal's distinctive combination" or "designed differentiator".
- Re-run the competitive scan before major releases and update the comparison against current competitor documentation. The Phase 9 dated refresh is in [COMPETITIVE_MATRIX.md](COMPETITIVE_MATRIX.md). The Phase 9 dated refresh is in [COMPETITIVE_MATRIX.md](COMPETITIVE_MATRIX.md).
- The product must win on simple onboarding, trustworthy defaults, portability, transparent results, and zero runtime dependencies—not on unsupported exclusivity claims.

## 5. Acceptance of differentiators

A feature is not accepted merely because a command exists. It must have a documented file format/contract, stable behavior, unit and integration tests, security review, clear failure modes, and at least one end-to-end example.
