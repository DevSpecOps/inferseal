# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a proposed Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status:** specification and architecture drafting. The application implementation has not started yet.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

All names were checked on 2026-12-31. The PyPI project and GitHub repository were not found at that time; these names are not reserved until actually registered/created.

## Publication status

The PyPI name `inferseal` was available during the 2026-12-31 preflight, but it has not yet been registered or published. Installation instructions will be added with the first verified release.

## Why InferSeal?

A successful deployment does not by itself prove that the serving endpoint exposes the expected model contract or returns outputs consistent with approved test cases. InferSeal is intended to provide an independent, framework-neutral verification step between deployment and production acceptance.

## Design principles

- Python `>=3.11`.
- Zero runtime dependencies; Python Standard Library only.
- KServe / Open Inference Protocol V2 REST as the initial serving protocol.
- No model artifact loading, deserialization or execution.
- Local-first; no required SaaS, telemetry or hosted control plane.
- Strict PASS / FAIL / ERROR release-gate semantics.
- Versioned JSON contracts, reports and portable replay capsules.
- Explicit coverage accounting: no silent skips and no vacuous PASS.

## Planned signature features

1. **Discover-to-Contract** — inspect endpoint metadata and generate reviewed draft configuration/contract files.
2. **Contract Lock / Drift Sentinel** — detect unexpected model input/output signature changes.
3. **Replay Capsules** — portable, verifiable regression cases that can be replayed against another endpoint.
4. **Proof-Carrying Gate Receipt** — record exactly which checks ran, which inputs/policy were used and what was skipped; verify offline.
5. **Differential Failure Atlas** — pinpoint baseline/candidate divergence down to output tensor and element index.

These are planned product differentiators, not yet implemented features. See [WOW Features](docs/specifications/WOW_FEATURES.md) and the [competitive scan](docs/competitive/DIFFERENTIATION.md).

## Documentation

Start with [the documentation index](docs/README.md), then review:

- [Product specification](docs/specifications/PRODUCT_SPEC.md)
- [Functional requirements](docs/specifications/FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](docs/specifications/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Architecture](docs/architecture/ARCHITECTURE.md)
- [Threat model](docs/security/THREAT_MODEL.md)
- [Roadmap](docs/specifications/ROADMAP.md)

## Continuous integration and publishing

Pull requests run tests on Python 3.11–3.15 plus a static quality/security job. Releases are published through GitHub Actions using PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).
