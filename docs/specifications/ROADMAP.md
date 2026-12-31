# InferSeal Roadmap

- Document ID: IG-ROADMAP-001
- Version: 0.1.0-draft
- Status: DRAFT

Roadmap items are gated by architecture and acceptance criteria. A feature is not complete because its CLI option exists; it must have tests, documented limitations and safe failure behavior.

## Phase 0 — Product and architecture closure

- Finalize Product Spec, FR/NFR, architecture and threat model.
- Accept ADRs for Python floor, zero dependencies, protocol, config/suite formats, execution semantics and evidence design.
- Define report, policy, target, contract and capsule schema v1 drafts.
- Agree MVP acceptance criteria and supported compatibility matrix.

**Exit gate:** user-approved scope; no unresolved high-impact ambiguity in data types, outcomes, security or report trust semantics.

## Phase 1 — Foundation

**Implementation status:** merged in PR #2 (`880f911`). See [Foundation API and Input Contracts](FOUNDATION_API.md).

- src-layout package and pyproject metadata.
- Python >=3.11; empty runtime dependencies.
- CLI parser and stable outcome/error types.
- Typed domain models and canonical JSON.
- JSON target/policy loaders and JSONL suite loader.
- Initial unit-test harness and local HTTP fixture server.

**Exit gate:** clean install, CLI skeleton, strict typing and initial unit test suite pass. Every PR runs the single-platform regression/quality/package gate. Fifth-patch milestones may publish after this gate; `X.0.0` releases additionally require the complete supported OS/CPU/CPython matrix.

## Phase 2 — Protocol and discovery

**Phase 2 implementation status:** merged in PR #3 (`4ae7a30`). Standard-library GET-only transport, KServe V2 health/metadata adapter, `discover` CLI command and signature-only contract drafts are covered by local HTTP fixtures. Local validation passed: 126 tests, 45 subtests, static/security checks and wheel/sdist packaging. A real MLServer 1.7.1 smoke test returned PASS on all five discovery checks and confirmed no inference call (predict sentinel absent). The complete supported OS/CPU matrix remains a precondition for the first public major release. See [KServe V2 REST implementation profile](../protocols/KServe-V2-REST.md).

- Standard Library HTTP(S) transport.
- KServe V2 REST health, server metadata, model readiness and model metadata.
- Safe `discover` command and draft config/contract generation.
- Strict protocol parsing, limits, timeout and auth redaction.

**Exit gate:** protocol contract fixtures pass; no inference POST during default discovery; real compatible server smoke test recorded.

## Phase 3 — Contract Lock and golden verification

**Implementation status:** implemented on `feature/phase-3-contract-lock`; pending full validation and PR review.

- Canonical model signature and contract fingerprint (`inferseal.contract-lock.v1`).
- Explicit `contract freeze` and read-only `contract diff` with conservative compatibility classes.
- JSONL golden cases with an explicit JSON tensor datatype allowlist.
- Strict input/response validation, sequential inference POST requests (no retries/redirects) and numeric tolerances.
- CLI commands `contract freeze`, `contract diff` and `test`; typed Python API and versioned schema resources.

**Exit gate:** deterministic local KServe-compatible end-to-end tests prove PASS, FAIL and ERROR outcomes; fixed/dynamic shape, datatype and identity changes are classified; no implicit lock updates or POST retries.

## Phase 4 — Benchmark and Differential Failure Atlas

**Implementation status:** implemented on `feature/phase-4-benchmark-atlas`; pending full validation and PR review.

- Sequential warm-up and latency measurement using `perf_counter_ns`.
- Min/max/mean/median and nearest-rank p95/p99; low-sample warnings and explicit request/duration budgets.
- Baseline/candidate same-suite execution using identical request IDs and input serialization.
- Per-case/per-tensor classifications, output structure checks, max absolute/relative differences and element-index paths.
- CLI commands `benchmark` and `compare`; typed Python APIs and versioned report schemas.

**Exit gate:** known-sample benchmark tests and deterministic two-endpoint comparison fixtures pass; no concurrency/retry and no causal root-cause claims.

## Phase 5 — Release Gate and evidence receipt

- Strict JSON policy.
- PASS/FAIL/ERROR semantics and required-check coverage ledger.
- Versioned JSON report and receipt.
- Offline receipt verification.

**Exit gate:** no vacuous PASS, all omissions visible, offline verification works without network.

## Phase 6 — Replay Capsules

**Implementation status:** implemented on `feature/phase-6-replay-capsules`; pending full validation and PR review.

- Deterministic `.iscapsule` ZIP archive with a strict four-member allowlist, fixed metadata and byte-for-byte reproducibility.
- Manifest v1 with per-member sizes/SHA-256, contract/policy identity, ordered case IDs and a manifest self-hash.
- Strict offline verifier with bounded parsing and rejection of traversal, absolute/drive/backslash paths, duplicate/unexpected members, symlinks, encryption/compression, oversized contents, unsupported versions, CRC/hash mismatch and noncanonical ZIP structure. No archive member path is extracted.
- CLI `capsule export`, `capsule verify` and `replay`; typed Python API and manifest/verification/replay schemas.
- Replay is against a separately selected target, checks discovery and contract compatibility before sending POST, and runs sequential golden cases without retries.

**Exit gate:** byte-for-byte reproducibility, malicious archive rejection, offline verification and deterministic local end-to-end replay all pass.

## Phase 7 — Quality and security closure

- Full tests, type/lint/security checks.
- Build wheel and sdist; verify empty runtime dependency metadata.
- Install wheel in clean environments.
- Cross-platform/architecture/interpreter matrix.
- Documentation, threat model, upstream protocol and compatibility review.

**Exit gate:** all declared gates pass; infrastructure gaps remain explicitly unresolved and are not represented as passing.

## Phase 8 — Release candidate and release

- Public API and schema compatibility review.
- Competitive scan refresh.
- Supply-chain and security review.
- Fifth-patch milestone releases (`X.Y.5`, `X.Y.10`, ...) after single-platform regression, quality/security and packaging gates; Apple Silicon optional/non-blocking.
- Major releases (`X.0.0`) only after the full OS/CPU/CPython matrix passes, including Apple Silicon ARM64.
- PyPI Trusted Publishing workflow after release approval; ineligible tags fail closed.

**Exit gate:** release checklist complete and all blocking issues closed.

## Post-MVP candidates

- N-way Runtime Parity Matrix across endpoints/backends/hardware.
- Explicit smoke/standard/deep budget profiles with transparent selection and coverage.
- gRPC adapter.
- KServe V2 binary tensor transport.
- Detached signature support for receipts/capsules via established external signing formats.
- Optional generic HTTP adapter only if it can be specified without weakening protocol guarantees.

No background daemon, hosted control plane, model registry or live telemetry service is planned for the core package.
