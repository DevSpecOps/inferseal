# InferSeal Documentation Index

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints and producing auditable release-gate evidence.

## Release and repository policies

- [PyPI publishing and Trusted Publisher](PUBLISHING.md)
- [Phase 1 foundation API and input contracts](specifications/FOUNDATION_API.md)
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

Most documents in this tree remain first-MVP specification drafts. The Phase 1 foundation currently implements typed domain values, strict JSON/JSONL loaders, canonical JSON primitives and a help/version-only CLI. Endpoint operations remain unavailable until their respective roadmap phases are implemented and tested.
