# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status (2026-12-31):** Phases 1–7 are merged through PR #10. The first public `0.5.0` release candidate is being prepared on a dedicated branch; it is not published until the release workflow and PyPI OIDC publication both succeed. The `0.x` API and schemas remain pre-1.0 and may change incompatibly.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

The public GitHub repository is [DevSpecOps/inferseal](https://github.com/DevSpecOps/inferseal). The PyPI Trusted Publisher is configured, but the PyPI project has not yet been created by a successful publication. Name checks are point-in-time observations, not reservations.

## Publication status

No PyPI package has been published yet. The first public release is exactly `0.5.0` and uses a dedicated `first-public` channel with the complete Linux x86_64 / CPython 3.11 regression, quality/security and packaging gate. No other `0.x` tag is publishable. Subsequent fifth-patch milestones apply only from `1.x` onward; major releases (`X.0.0`, X >= 1) require the full supported OS/CPU/Python matrix before publication.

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

## Core capabilities in the 0.5.0 release candidate

1. **Discover-to-Contract** — inspect endpoint metadata and generate reviewed draft configuration/contract files without issuing inference requests.
2. **Contract Lock / Drift Sentinel** — fingerprint model input/output signatures and classify contract drift.
3. **Golden verification** — run explicit, sequential test vectors with strict tensor validation and numeric tolerances.
4. **Differential Failure Atlas** — compare baseline and candidate endpoints and localize tensor-level output differences.
5. **Proof-Carrying Gate Receipt** — record check coverage, inputs and policy; verify receipt integrity offline.
6. **Replay Capsules** — export deterministic, bounded, portable regression cases and verify/replay them against an explicitly selected target.

The product remains deliberately local-first and framework-independent. See [WOW Features](docs/specifications/WOW_FEATURES.md), the [architecture](docs/architecture/ARCHITECTURE.md) and the [competitive scan](docs/competitive/DIFFERENTIATION.md).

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

## Replay capsules

Package explicit regression cases, a policy and a contract lock in a deterministic `.iscapsule` archive:

```console
inferseal capsule export --suite golden.jsonl --case-id case-042 --policy policy.json --contract-lock contract.lock.json --out case-042.iscapsule
inferseal capsule verify case-042.iscapsule
inferseal replay --capsule case-042.iscapsule --target candidate.json --report replay.json
```

Capsule verification is offline; replay requires a separately selected target. The archive never stores credentials or target settings, and breaking/unclassified contract drift stops replay before inference POST. ZIP hashes provide integrity consistency, not creator authentication. See [ADR-0009](docs/adr/ADR-0009-replay-capsule.md).

## Policy gate and offline receipt verification

Run the policy-required checks and create a self-hashed receipt:

```console
inferseal gate --target target.json --policy policy.json --suite golden.jsonl --report gate-receipt.json
```

Verify the receipt offline, optionally comparing the original inputs to their recorded fingerprints:

```console
inferseal verify --receipt gate-receipt.json --policy policy.json --target target.json --suite golden.jsonl
```

Every required check appears in a coverage ledger; missing/skipped/unsupported checks cannot silently produce PASS. The receipt excludes raw tensor payloads and credential values. Its SHA-256 is a content-integrity checksum, not a digital signature; it attests only to recorded execution, coverage and integrity, not universal model correctness or accuracy. See [ADR-0013](docs/adr/ADR-0013-proof-carrying-gate-receipt.md).

## Benchmark and differential comparison

Measure a single explicit golden case sequentially with warm-up and sample limits:

```console
inferseal benchmark --target target.json --suite golden.jsonl --requests 100 --warmup 10
```

Compare the exact same suite against baseline and candidate endpoints:

```console
inferseal compare --baseline-target baseline.json --candidate-target candidate.json --suite golden.jsonl --atol 0.0001 --rtol 0.001
```

Reports distinguish client-observed request latency from server-side compute time, disclose low sample counts, and include only evidence-backed output differences—not causal guesses. See [ADR-0012](docs/adr/ADR-0012-differential-failure-atlas.md) and [ADR-0017](docs/adr/ADR-0017-sequential-benchmarking.md).

## Contract lock and golden tests

After discovery, explicitly freeze a reviewed model interface:

```console
inferseal contract freeze --target target.json --out contract.lock.json
inferseal contract diff --target target.json --lock contract.lock.json
```

The lock is never silently modified; `freeze` refuses to overwrite an existing lock. Run an explicit JSONL suite with:

```console
inferseal test --target target.json --suite golden.jsonl
```

Tests run sequentially, each inference POST is sent exactly once, and POST redirects/retries are not followed. Numeric comparison is performed only where expected outputs are present. See [the Phase 3 foundation/API contract](docs/specifications/FOUNDATION_API.md), [ADR-0010](docs/adr/ADR-0010-contract-lock.md) and [ADR-0016](docs/adr/ADR-0016-kserve-json-tensor-profile.md).

## CLI output modes

Commands print readable summaries by default. Add `--format json` for machine-readable results and the versioned `cli-error.v1` error envelope. `inspect` is an alias for `discover`:

```console
inferseal inspect --target target.json
inferseal discover --target target.json --format json
```

See the [CLI specification](docs/specifications/CLI_SPECIFICATION.md) and [runtime/platform support contract](docs/specifications/SUPPORT_CONTRACT.md).

## Read-only discovery

After installing the local development package (`python -m pip install -e .`), create a target configuration using the versioned format in [`docs/examples/target.json`](docs/examples/target.json), then run:

```console
inferseal discover --target target.json
inferseal discover --target target.json --contract-out contract-draft.json
```

Remote targets require HTTPS. Cleartext HTTP is limited to loopback targets without credentials. Credentials are supplied through the configured environment variable, never stored in the target file. Contract drafts are created only when explicitly requested and never overwrite an existing file. See the [KServe V2 REST implementation profile](docs/protocols/KServe-V2-REST.md) for response handling and the real-server smoke-test record.

## Continuous integration and publishing

Every pull request runs the full test suite on Linux x86_64 / Python 3.11, static quality/security checks and wheel/sdist clean-install validation. The first public `0.5.0` release and subsequent fifth-patch milestones use this complete single-platform gate; Apple Silicon testing is optional and non-blocking for these channels. Major releases (`X.0.0`) require the full 30-job matrix: six OS/CPU combinations (Linux x86_64/ARM64, Windows x86_64/ARM64, macOS Intel/Apple Silicon) across Python 3.11–3.15. GitHub Actions publishes verified artifacts through PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).
