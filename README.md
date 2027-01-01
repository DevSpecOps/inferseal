# InferSeal

**Seal every inference. Trust every release.**

InferSeal is a Python-only, dependency-free-by-default toolkit for verifying deployed ML inference endpoints. Its base and REST-only paths have no mandatory third-party runtime dependencies; optional transports are installed explicitly through extras such as `inferseal[grpc]`. It is designed to inspect serving health and model metadata, lock input/output contracts, run golden inference cases, compare baseline and candidate endpoints, measure sequential latency, and produce auditable release-gate evidence.

> **Project status (2027-01-01):** `inferseal==1.0.0` is the latest public PyPI release. The stable 1.x API/CLI/schema contract is owner-ratified and frozen. The exact `v1.0.0` publisher run `53068863454` passed all 27 jobs, including the 25 mandatory platform/interpreter configurations and OIDC publication. PyPI wheel/sdist hashes and both PEP 740 attestations were independently verified. Apple Silicon remains temporarily optional/non-blocking until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization, our full five-version native ARM64 manual lane passes, and a separate reviewed policy PR restores it as mandatory under ADR-0020.

## Unified project identity

- Brand: **InferSeal**
- PyPI distribution: `inferseal`
- Python import: `inferseal`
- CLI: `inferseal`
- GitHub: `DevSpecOps/inferseal`
- Replay capsule: `.iscapsule`

The public GitHub repository is [DevSpecOps/inferseal](https://github.com/DevSpecOps/inferseal). The PyPI project was created by the successful first Trusted Publishing upload; the active publisher identity is the `DevSpecOps/inferseal` repository, `publish.yml` workflow and `pypi` environment.

## Publication status

Published release: [`inferseal 1.0.0`](https://pypi.org/project/inferseal/1.0.0/) · [GitHub Release](https://github.com/DevSpecOps/inferseal/releases/tag/v1.0.0). Install it with:

```console
python -m pip install inferseal==1.0.0
inferseal --version
```

The 1.0.0 wheel and source distribution were published through the exact-tag GitHub OIDC Trusted Publishing workflow. All 25 mandatory platform/interpreter configurations and the baseline/security/package gates passed. PyPI PEP 740 attestations for both files were cryptographically verified against `DevSpecOps/inferseal` and the exact `publish.yml@refs/tags/v1.0.0` workflow identity. The package declares no runtime dependencies. The previous [`0.5.0` release](https://pypi.org/project/inferseal/0.5.0/) remains the first public pre-1.0 baseline; its schemas are preserved in 1.0.0 by digest.

The published stable support contract is CPython 3.11–3.15 (`Requires-Python >=3.11,<3.16`), CPython-only, with zero mandatory dependencies in the base install; optional transports are installed only through an explicit extra. Fifth-patch milestones begin from `1.x`; future major releases require the full supported OS/CPU/Python matrix.

## Why InferSeal?

A successful deployment does not by itself prove that the serving endpoint exposes the expected model contract or returns outputs consistent with approved test cases. InferSeal is intended to provide an independent, framework-neutral verification step between deployment and production acceptance.

## Design principles

- CPython `>=3.11,<3.16` for the published 1.0.0 support matrix.
- Zero mandatory runtime dependencies in the base install; the REST-only path uses the Python Standard Library. Optional gRPC support is installed explicitly via `inferseal[grpc]`.
- KServe / Open Inference Protocol V2 REST as the initial serving protocol.
- No model artifact loading, deserialization or execution.
- Local-first; no required SaaS, telemetry or hosted control plane.
- Strict PASS / FAIL / ERROR release-gate semantics.
- Versioned JSON contracts, reports and portable replay capsules.
- Explicit coverage accounting: no silent skips and no vacuous PASS.

## Core capabilities in 1.0.0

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
- [Product vision and charter](docs/product/PRODUCT_VISION.md) · [2.0 product charter](docs/product/PRODUCT_CHARTER.md)
- [Master product roadmap](docs/roadmap/MASTER_PRODUCT_ROADMAP.md) · [2.x candidates](docs/roadmap/ROADMAP_2.X.md) · [3.x+ research](docs/roadmap/ROADMAP_3.X_PLUS.md)
- [Product specification (1.x baseline)](docs/specifications/PRODUCT_SPEC.md)
- [Functional requirements](docs/specifications/FUNCTIONAL_REQUIREMENTS.md)
- [Non-functional requirements](docs/specifications/NON_FUNCTIONAL_REQUIREMENTS.md)
- [Architecture](docs/architecture/ARCHITECTURE.md)
- [Threat model](docs/security/THREAT_MODEL.md)
- [Roadmap history](docs/specifications/ROADMAP.md)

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



## N-way Runtime Parity Matrix — Phase 10 (merged to main)

The main branch includes `inferseal parity` for replaying one verified `.iscapsule` against 2–8 named endpoints and comparing every unordered pair. It completes all discovery, capsule-contract and case-tensor validation checks, re-fetches model metadata from every discovery-eligible endpoint and confirms the signatures are unchanged before the first inference POST. It then calls each endpoint once per case, validates each response against live server metadata and computes pairwise diagnostics from the same captured responses. Hard limits are 2,000 requests and 10,000 pair-case rows; execution is sequential with no automatic POST retries.

```console
inferseal parity --capsule release.iscapsule \
  --target cpu=cpu-target.json \
  --target cuda=cuda-target.json \
  --report parity-report.json --format json
```

**Release boundary:** Phase 10 is merged to `main` but is not included in the already-published PyPI `inferseal==1.0.0`. It will be available in a future eligible 1.x release after its complete validation and release gates. The cumulative engineering roadmap to the designated `1.5.0` milestone is in [ROADMAP_TO_1.5.0.md](docs/specifications/ROADMAP_TO_1.5.0.md). See the [Runtime Parity Matrix specification](docs/specifications/RUNTIME_PARITY_MATRIX.md) and [ADR-0021](docs/adr/ADR-0021-runtime-parity-matrix.md).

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

## Python API and compatibility

The stable published Python interface is exported from `inferseal` and `inferseal.public_api`; its 1.0.0 baseline is listed in the [Python API specification](docs/specifications/API_SPECIFICATION.md). The pre-1.0 `0.5.0` surface is retained as historical context. There is no `InferSeal` client/facade class in the published 1.x API. The owner-ratified Python API, CLI and schema compatibility contracts are frozen for 1.x; Phase 10 parity additions are additive development scope and are not included in the 1.0.0 PyPI files.

## CLI output modes

Commands print readable summaries by default. Add `--format json` for machine-readable results and the versioned `cli-error.v1` error envelope. `inspect` is an alias for `discover`:

```console
inferseal inspect --target target.json
inferseal discover --target target.json --format json
```

See the [CLI specification](docs/specifications/CLI_SPECIFICATION.md) and [runtime/platform support contract](docs/specifications/SUPPORT_CONTRACT.md).

## Read-only discovery

After installing the published package (`python -m pip install inferseal==0.5.0`), create a target configuration using the versioned format in [`docs/examples/target.json`](docs/examples/target.json), then run:

```console
inferseal discover --target target.json
inferseal discover --target target.json --contract-out contract-draft.json
```

Remote targets require HTTPS. Cleartext HTTP is limited to loopback targets without credentials. Credentials are supplied through the configured environment variable, never stored in the target file. Contract drafts are created only when explicitly requested and never overwrite an existing file. See the [KServe V2 REST implementation profile](docs/protocols/KServe-V2-REST.md) for response handling and the real-server smoke-test record.

## Continuous integration and publishing

Every pull request runs the full test suite on Linux x86_64 / Python 3.11, static quality/security checks and wheel/sdist clean-install validation. The first public `0.5.0` release and subsequent fifth-patch milestones use this complete single-platform gate; Apple Silicon testing is optional and non-blocking for these channels. Major releases (`X.0.0`) require 25 mandatory OS/CPU/CPython configurations across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64, for CPython 3.11–3.15. Apple Silicon ARM64 is retained as a manually dispatched, sequential five-version verification lane, but remains optional/non-blocking while test-machine infrastructure normalizes. GitHub Actions publishes verified artifacts through PyPI Trusted Publishing (OIDC). See [the publishing guide](docs/PUBLISHING.md). No PyPI API token is stored in GitHub Secrets.

## License

MIT. See [LICENSE](LICENSE).


## Verification Profiles — Phase 11 development preview

The active 1.x development branch adds optional deterministic suite profiles to `test`, `compare`, `parity` and `gate`:

```bash
inferseal test --target target.json --suite golden.jsonl --profile smoke --report smoke-report.json
inferseal compare --baseline-target baseline.json --candidate-target candidate.json --suite golden.jsonl --profile standard
inferseal parity --capsule verified.iscapsule --target cpu=cpu.json --target gpu=gpu.json --profile deep --report parity-report.json
```

Built-ins are `smoke`, `standard` and `deep`. Reports record selected and omitted cases, request budgets and `NOT_RUN` execution. A profile-driven gate requires an explicit `minimum_gate_coverage`; a complete selected subset may PASS only for that scope when the gate coverage floor is met, while deadline-limited or `NOT_RUN` work cannot pass and omitted cases are never hidden. These are Phase 11 development features and are **not included** in the published PyPI `inferseal==1.0.0` package. See [Verification Profiles](docs/specifications/VERIFICATION_PROFILES.md) and the [roadmap to 1.5.0](docs/specifications/ROADMAP_TO_1.5.0.md).
