# Changelog

All notable user-facing changes to InferSeal are recorded here.

## 1.0.0 — Stable major release (2027-01-01)

InferSeal 1.0.0 establishes the stable public contract for the 1.x series. The implementation and owner-ratified contract are merged to `main`; the final Pre-RC compatibility and security-advisory review is recorded in `docs/specifications/PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`. The documented Threat Model residual risks were explicitly accepted by the owner for the 1.0.0 scope; the register remains published and those risks are not represented as eliminated or externally audited.

### Compatibility contract

- Freeze the documented Python exports, application-function signatures, dataclass behavior and exception surface for the 1.x line.
- Freeze CLI command paths, aliases, option/default semantics, exit codes and the JSON error envelope; byte-identical argparse help layout is not promised.
- Package 19 JSON Schema Draft 2020-12 resources; preserve the original 13 schemas from 0.5.0 byte-for-byte, verified by release-wheel SHA-256 baselines. Unsupported schema majors and undeclared fields in closed v1 formats fail closed; no automatic migration framework is promised.
- `Requires-Python >=3.11,<3.16`, CPython-only, covering CPython 3.11–3.15.
- Runtime remains Python Standard Library only (`dependencies = []`).
- Supported serving profile is KServe / Open Inference Protocol V2 JSON over HTTP/REST. Discovery is GET-only; explicit inference POSTs are sequential and are never retried automatically. InferSeal does not load or execute model artifacts.

### Supply-chain and security

- Hash-locked development and test toolchains; `pip-audit` checks both full dependency graphs and each mandatory platform/interpreter environment.
- Pinned setuptools 84.2.1 build backend; wheel/sdist are built with `--no-isolation` from the verified lock.
- CI actions are pinned to immutable commit SHAs; the four JavaScript actions use Node 24.
- PyPI distribution uses GitHub OIDC Trusted Publishing and PEP 740 attestations; no long-lived PyPI API token is required.
- Threat model controls and explicit residual risks are documented. Owner acceptance on 2027-01-01 is scoped to the current release and does not replace independent security auditing.

### Major-release verification

- The exact `v1.0.0` tag is the input to `.github/workflows/publish.yml`. Before the OIDC publish job can run, the workflow must pass metadata validation, hash-locked development/test dependency audits, static quality/security checks, schema validation, wheel/sdist and clean-install validation, plus all 25 mandatory OS/architecture × CPython 3.11–3.15 configurations.
- Mandatory platforms are Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64. Apple Silicon ARM64 remains a manually dispatched, non-blocking lane under ADR-0020 until explicit GitHub capacity/scheduling normalization confirmation, complete native CPython 3.11–3.15 validation and a separate reviewed owner-approved policy change.
- The final Pre-RC review is complete as of 2027-01-01. Recheck advisories and upstream standards immediately before any future tag/publication because their status can change.

## 0.5.0 — First public release

This was the first public PyPI release, published on 2026-12-31. It packages the completed Phases 1–7 and preserves the pre-1.0 compatibility boundary: public Python APIs, CLI details and versioned schemas may still evolve incompatibly before `1.0.0`.

### Added

- Read-only KServe / Open Inference Protocol V2 REST discovery with health and model metadata checks.
- Canonical model contract locks, drift classification and golden test suites.
- Sequential latency benchmarking and baseline/candidate differential tensor diagnostics.
- Policy-driven PASS / FAIL / ERROR release gates with explicit required-check coverage and offline-verifiable receipts.
- Deterministic replay capsules with bounded parsing, integrity verification and explicit-target replay.
- Human-readable CLI defaults, machine-readable JSON output and versioned CLI error envelopes.
- Bounded line-by-line JSONL suite parsing and a published CPython/platform support contract.

### Security and compatibility

- Python Standard Library only at runtime; zero runtime dependencies.
- HTTPS verification for remote targets; loopback-only cleartext mode; credential redaction; bounded requests/responses and explicit timeouts.
- No model artifact loading or deserialization; discovery issues GET requests only. Inference POSTs are explicit, sequential and never retried automatically.
- Release artifacts are validated for matching metadata, empty runtime dependency declarations, schema resources and clean installation.
- PyPI publication uses GitHub OIDC Trusted Publishing; no long-lived PyPI API token is required.

### Known limitations

- Initial protocol support is KServe / Open Inference Protocol V2 JSON over HTTP/REST. gRPC, binary tensor transport and server-specific extensions are not included.
- FP16 and BF16 JSON tensor payloads are unsupported; unsupported datatypes return an explicit capability error.
- The package does not load or execute model artifacts and does not claim model accuracy, fairness, safety or fitness for purpose from supplied test vectors.
- Receipt and capsule hashes establish content integrity, not a digital signature or producer identity.
- The `0.x` API/schema contract is not yet frozen for `1.0.0`.
