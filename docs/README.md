# InferSeal Documentation Index

InferSeal is a Python-only, dependency-free-by-default toolkit for verifying deployed ML inference endpoints and producing auditable release-gate evidence. Its base and REST-only paths have no mandatory third-party runtime dependencies; optional transports use explicit extras.

## Release and repository policies

- [PyPI publishing and Trusted Publisher](PUBLISHING.md)
- [Changelog](../CHANGELOG.md)
- [Python API specification](specifications/API_SPECIFICATION.md)
- [1.0.0 compatibility and freeze plan](specifications/V1_COMPATIBILITY_AND_FREEZE_PLAN.md)
- [JSON/JSONL schema compatibility catalogue](specifications/SCHEMA_COMPATIBILITY.md)
- [Phase 9 forward-compatibility review](specifications/PHASE9_FORWARD_COMPATIBILITY_REVIEW.md)
- [Threat model and residual risk register](security/THREAT_MODEL.md)
- [Competitive context matrix](competitive/COMPETITIVE_MATRIX.md)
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

## Product vision, requirements and roadmap governance

- [Product vision](product/PRODUCT_VISION.md)
- [Product charter and 2.0 definition of done](product/PRODUCT_CHARTER.md)
- [Product boundaries](product/PRODUCT_BOUNDARIES.md)
- [Product principles](product/PRODUCT_PRINCIPLES.md)
- [Master product roadmap (2.0 / 2.x / 3.x+)](roadmap/MASTER_PRODUCT_ROADMAP.md)
- [2.x candidate portfolio](roadmap/ROADMAP_2.X.md)
- [3.x+ research portfolio](roadmap/ROADMAP_3.X_PLUS.md)
- [Roadmap and requirement governance](roadmap/ROADMAP_GOVERNANCE.md)
- [Product lifecycle release policy](roadmap/RELEASE_POLICY.md)
- [Next-generation functional requirements](requirements/FUNCTIONAL_REQUIREMENTS.md)
- [Next-generation non-functional requirements](requirements/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Next-generation security requirements](requirements/SECURITY_REQUIREMENTS.md)
- [Next-generation compatibility requirements](requirements/COMPATIBILITY_REQUIREMENTS.md)
- [Next-generation requirement traceability](requirements/REQUIREMENTS_TRACEABILITY.md)
- [Target 2.0 architecture](architecture/TARGET_ARCHITECTURE.md)
- [Architecture evolution](architecture/ARCHITECTURE_EVOLUTION.md)
- [Product roadmap decision ADR-0026](adr/ADR-0026-product-roadmap-governance.md)

## Existing 1.x product specifications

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

- [N-way Runtime Parity Matrix (Phase 10; merged to main)](specifications/RUNTIME_PARITY_MATRIX.md)
- [Cumulative roadmap to 1.5.0](specifications/ROADMAP_TO_1.5.0.md)
- [Cumulative roadmap to 2.0.0](specifications/ROADMAP_TO_2.0.0.md)
- [Phase 12 binary REST specification](specifications/BINARY_TENSOR_REST.md)
- [Phase 13 KServe V2 gRPC specification](specifications/KServe_V2_GRPC.md)
- [Phase 14 detached evidence signatures](specifications/DETACHED_SIGNATURES.md)
- [Phase 14 signing ADR](adr/ADR-0028-detached-evidence-signatures.md)
- [Phase 13 KServe V2 gRPC ADR](adr/ADR-0027-kserve-v2-grpc.md)
- [Verification Profiles (Phase 11)](specifications/VERIFICATION_PROFILES.md)
- [Architecture Decision Records](adr/README.md)
- [Differentiation and competitive scan](competitive/DIFFERENTIATION.md)
- [Competitive context matrix](competitive/COMPETITIVE_MATRIX.md)

Phases 1–12 are complete, Phases 13–15 remain on the cumulative 1.5.0 plan, and the stable `1.0.0` release is published on PyPI. Its exact-tag publisher workflow passed all 25 mandatory platform/interpreter configurations, baseline/static/security/package checks and OIDC publication. Both wheel and source distribution PEP 740 attestations are cryptographically verified against the `DevSpecOps/inferseal` repository and `publish.yml@refs/tags/v1.0.0` identity. Phase 12 REST Binary Tensor Data merged in PR #20 (`02c2ffc`) after hosted run `53142746096` passed all three mandatory baseline checks. The owner ratified the public Python API, CLI and schema compatibility contracts for 1.x on 2027-01-01; they are frozen for the 1.x line. Apple Silicon remains a manually dispatched, non-blocking five-interpreter lane until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization, the complete native ARM64 lane passes and a separate owner-approved policy PR restores mandatory status, per ADR-0020.
