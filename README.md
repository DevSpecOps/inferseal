# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a proposed Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status (2026-12-31):** Phase 1 Foundation is under implementation on `feature/foundation`. The installable package skeleton, typed domain/configuration foundation and local test harness are being added. Endpoint operations are not implemented yet; do not treat the current development package as production-ready.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

The public GitHub repository is [DevSpecOps/inferseal](https://github.com/DevSpecOps/inferseal). The PyPI Trusted Publisher is configured, but the PyPI project has not yet been created by a successful publication. Name checks are point-in-time observations, not reservations.

## Publication status

No PyPI package has been published. The first public release is blocked on implementation, the complete cross-platform quality/security gate and explicit release approval. Intermediate development versions are not released to PyPI.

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

These remain roadmap capabilities and are not implemented by the Phase 1 foundation. See [WOW Features](docs/specifications/WOW_FEATURES.md) and the [competitive scan](docs/competitive/DIFFERENTIATION.md).

## Documentation

Start with [the documentation index](docs/README.md), then review:

- [Phase 1 foundation API and input contracts](docs/specifications/FOUNDATION_API.md)
- [Example target, policy and JSONL suite](docs/examples/README.md)
- [Product specification](docs/specifications/PRODUCT_SPEC.md)
- [Functional requirements](docs/specifications/FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](docs/specifications/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Architecture](docs/architecture/ARCHITECTURE.md)
- [Threat model](docs/security/THREAT_MODEL.md)
- [Roadmap](docs/specifications/ROADMAP.md)

## Continuous integration and publishing

Major-release PRs carrying the `major-release` label run the hosted Python 3.11–3.15 matrix, static quality/security checks and a wheel/sdist clean-install packaging gate. Routine development PRs use the documented local quality gate. The complete supported OS/CPU matrix remains a mandatory precondition for the first `X.0.0` release and is not represented by the current Linux-only bootstrap workflow. Releases are published through GitHub Actions using PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).
