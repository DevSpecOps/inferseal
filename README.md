# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status (2026-12-31):** Phase 1 and Phase 2 are merged (PRs #2 and #3). Phase 2 adds read-only KServe V2 REST transport, five-check discovery and explicit signature-only contract drafts. Contract locking, inference-suite execution, gate receipts and differential comparison remain in later phases; the full supported OS/CPU matrix and public `X.0.0` release gate are also outstanding. The current development package is not production-ready.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

The public GitHub repository is [DevSpecOps/inferseal](https://github.com/DevSpecOps/inferseal). The PyPI Trusted Publisher is configured, but the PyPI project has not yet been created by a successful publication. Name checks are point-in-time observations, not reservations.

## Publication status

No PyPI package has been published yet. Public patch releases are planned at every fifth patch milestone (`X.Y.5`, `X.Y.10`, and so on) after the single-platform regression, quality/security and packaging gates pass. Major releases (`X.0.0`) require the full supported OS/CPU/Python matrix before publication.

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

Phase 2 now implements the read-only discovery slice of Discover-to-Contract. Contract lock/drift detection, replay, gate receipts and differential comparison remain roadmap capabilities. See [WOW Features](docs/specifications/WOW_FEATURES.md) and the [competitive scan](docs/competitive/DIFFERENTIATION.md).

## Documentation

Start with [the documentation index](docs/README.md), then review:

- [Phase 1 foundation API and input contracts](docs/specifications/FOUNDATION_API.md)
- [KServe V2 REST implementation profile](docs/protocols/KServe-V2-REST.md)
- [Example target, policy and JSONL suite](docs/examples/README.md)
- [Product specification](docs/specifications/PRODUCT_SPEC.md)
- [Functional requirements](docs/specifications/FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](docs/specifications/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Architecture](docs/architecture/ARCHITECTURE.md)
- [Threat model](docs/security/THREAT_MODEL.md)
- [Roadmap](docs/specifications/ROADMAP.md)

## Read-only discovery

After installing the local development package (`python -m pip install -e .`), create a target configuration using the versioned format in [`docs/examples/target.json`](docs/examples/target.json), then run:

```console
inferseal discover --target target.json
inferseal discover --target target.json --contract-out contract-draft.json
```

Remote targets require HTTPS. Cleartext HTTP is limited to loopback targets without credentials. Credentials are supplied through the configured environment variable, never stored in the target file. Contract drafts are created only when explicitly requested and never overwrite an existing file. See the [KServe V2 REST implementation profile](docs/protocols/KServe-V2-REST.md) for response handling and the real-server smoke-test record.

## Continuous integration and publishing

Every pull request runs the full test suite on Linux x86_64 / Python 3.11, static quality/security checks and wheel/sdist clean-install validation. Fifth-patch milestone releases (`X.Y.5`, `X.Y.10`, ...) use this single-platform release gate; Apple Silicon testing is optional and non-blocking. Major releases (`X.0.0`) require the full 30-job matrix: six OS/CPU combinations (Linux x86_64/ARM64, Windows x86_64/ARM64, macOS Intel/Apple Silicon) across Python 3.11–3.15. GitHub Actions publishes verified artifacts through PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).
