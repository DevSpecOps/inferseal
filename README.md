# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a Python-only, zero-runtime-dependency toolkit for verifying deployed ML inference endpoints. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status (2026-12-31):** Phases 1–3 are merged (PRs #2–#6). Phase 4 (sequential benchmarking and Differential Failure Atlas) is merged (PR #7). Phase 5 (policy-driven gate, coverage ledger and offline-verifiable receipt) is merged (PR #8). Phase 6 (deterministic replay capsules and explicit-target replay) is implemented on an active feature branch and pending full validation/review. The current development package is not production-ready.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

The public GitHub repository is [DevSpecOps/inferseal](https://github.com/DevSpecOps/inferseal). The PyPI Trusted Publisher is configured, but the PyPI project has not yet been created by a successful publication. Name checks are point-in-time observations, not reservations.

## Publication status

No PyPI package has been published yet. The initial public release target is `0.5.0`; its release exception will be narrowly added to the validator and workflow when the complete planned MVP and all single-platform regression, quality/security and packaging gates are closed. Thereafter, public patch releases follow every fifth patch milestone (`X.Y.5`, `X.Y.10`, and so on). Major releases (`X.0.0`) require the full supported OS/CPU/Python matrix before publication.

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

Every pull request runs the full test suite on Linux x86_64 / Python 3.11, static quality/security checks and wheel/sdist clean-install validation. Fifth-patch milestone releases (`X.Y.5`, `X.Y.10`, ...) use this single-platform release gate; Apple Silicon testing is optional and non-blocking. Major releases (`X.0.0`) require the full 30-job matrix: six OS/CPU combinations (Linux x86_64/ARM64, Windows x86_64/ARM64, macOS Intel/Apple Silicon) across Python 3.11–3.15. GitHub Actions publishes verified artifacts through PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).
