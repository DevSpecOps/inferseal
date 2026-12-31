# InferSeal Documentation Index

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints and producing auditable release-gate evidence.

## Release and repository policies

- [PyPI publishing and Trusted Publisher](PUBLISHING.md)
- [Changelog](../CHANGELOG.md)
- [0.5.0 pre-RC compatibility and security review](specifications/PRE_RC_COMPATIBILITY_REVIEW.md)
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

Most documents in this tree are implementation specifications and compatibility contracts. Phases 1–7 are merged: foundation and strict configuration parsing; read-only KServe V2 discovery; canonical contract locks and golden verification; sequential benchmarking and differential diagnosis; policy-driven gate receipts and offline verification; deterministic replay capsules; and Phase 7 CLI/NFR/support-contract/quality closure. Phase 8 first-public `0.5.0` implementation and local release gates pass; hosted PR validation and OIDC publication remain pending. `1.0.0` remains gated on a separate API/schema freeze and the complete 30-job OS/CPU/CPython matrix.
