# Changelog

All notable user-facing changes to InferSeal are recorded here.

## 1.0.0 — Major release candidate (2026-12-31)

Source candidate prepared on `feature/phase-9-stabilization-1.0.0`. **Not yet published.** Owner has accepted the documented Phase 9 residual risks. Release requires the 25-configuration mandatory OS/architecture × CPython 3.11–3.15 matrix, final PR review and the exact-tag release workflow. Apple Silicon ARM64 is temporarily optional/non-blocking pending normalization of test-machine infrastructure.

### Compatibility contract

- Freeze the documented Python exports and function/dataclass signatures for the 1.x line.
- Define the CLI command/options/exit-code and JSON error-envelope compatibility rules.
- Package 19 JSON Schema Draft 2020-12 resources; preserve the original 13 schemas from 0.5.0 byte-for-byte, verified by release-wheel SHA-256 baselines.
- Unknown schema major versions and unknown properties in closed v1 formats fail closed.
- `Requires-Python >=3.11,<3.16`, CPython-only; the support range must match every tested matrix leg.
- Runtime remains Python Standard Library only (`dependencies = []`).

### Supply-chain and security

- Hash-locked development and test toolchains; `pip-audit` checks both full dependency graphs and each mandatory platform/interpreter environment.
- Pinned setuptools 84.2.1 build backend; wheel/sdist are built with `--no-isolation` from the verified lock.
- CI actions pinned to immutable commit SHAs and Node 24 runtime.
- Threat model includes tested controls and explicit residual-risk register; owner accepted the documented residual risks for the 1.0.0 release on 2027-01-01.

### Release boundary

No `v1.0.0` tag, GitHub Release or PyPI upload has been created. The final forward-compatibility/advisory review must be repeated immediately before RC freeze.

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
