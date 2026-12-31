# InferSeal Documentation Index

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints and producing auditable release-gate evidence.

## Release and repository policies

- [PyPI publishing and Trusted Publisher](PUBLISHING.md)
- [Phase 1 foundation API and input contracts](specifications/FOUNDATION_API.md)
- [Discovery report schema](../src/inferseal/schemas/discovery.v1.schema.json)
- [Contract lock schema](../src/inferseal/schemas/contract-lock.v1.schema.json)
- [Benchmark report schema](../src/inferseal/schemas/benchmark-report.v1.schema.json)
- [Comparison report schema](../src/inferseal/schemas/comparison-report.v1.schema.json)
- [Gate receipt schema](../src/inferseal/schemas/gate-receipt.v1.schema.json)
- [Capsule manifest schema](../src/inferseal/schemas/capsule-manifest.v1.schema.json)
- [Capsule verification schema](../src/inferseal/schemas/capsule-verification.v1.schema.json)
- [Capsule replay report schema](../src/inferseal/schemas/capsule-replay-report.v1.schema.json)
- [CLI error schema](../src/inferseal/schemas/cli-error.v1.schema.json)
- [KServe V2 REST implementation profile](protocols/KServe-V2-REST.md)
- [Runtime and platform support contract](specifications/SUPPORT_CONTRACT.md)
- [Quality and security closure review](specifications/QUALITY_AND_SECURITY_REVIEW.md)
- [Example target, policy and JSONL suite](examples/README.md)

## Repository policies

- [Contributing](../CONTRIBUTING.md)
- [Security policy](../SECURITY.md)

## Product and requirements

- [Product specification](specifications/PRODUCT_SPEC.md)
- [Functional requirements](specifications/FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](specifications/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Requirements traceability](specifications/REQUIREMENTS_TRACEABILITY.md)
- [Specification review register](specifications/SPECIFICATION_REVIEW.md)
- [WOW features](specifications/WOW_FEATURES.md)
- [Roadmap](specifications/ROADMAP.md)

## Technical contracts

- [Architecture](architecture/ARCHITECTURE.md)
- [CLI specification](specifications/CLI_SPECIFICATION.md)
- [Python API specification](specifications/API_SPECIFICATION.md)
- [KServe V2 REST protocol profile](protocols/KServe-V2-REST.md)
- [Report and evidence receipt](specifications/REPORT_SCHEMA.md)
- [Test strategy](specifications/TEST_STRATEGY.md)
- [Threat model](security/THREAT_MODEL.md)

## Decisions and market position

- [Architecture Decision Records](adr/README.md)
- [Differentiation and competitive scan](competitive/DIFFERENTIATION.md)
- [Competitive context matrix](competitive/COMPETITIVE_MATRIX.md)

Most documents in this tree remain first-MVP specification drafts. The merged Phase 1 foundation provides typed domain values, strict JSON/JSONL loaders, canonical JSON primitives and packaging. Phase 2 is merged in PR #3 and adds GET-only KServe V2 transport, health/metadata discovery and signature-only contract drafts. Phase 3 adds canonical contract locks, drift classification, strict JSON tensor datatypes and sequential golden execution (merged PR #6). Phase 4 implements sequential latency benchmarking and the two-endpoint Differential Failure Atlas (merged PR #7). Phase 5 implements policy-driven execution, complete coverage ledgers and offline-verifiable self-hashed receipts (merged PR #8). Phase 6 implements deterministic replay capsules, offline archive verification and explicit-target replay; it is currently under feature-branch validation.
