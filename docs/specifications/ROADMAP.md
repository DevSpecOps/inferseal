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

**Implementation status:** merged in PR #6 (`53b07a9`). Local and hosted baseline gates passed; hosted Linux suite 156 passed / 72 subtests.

- Canonical model signature and contract fingerprint (`inferseal.contract-lock.v1`).
- Explicit `contract freeze` and read-only `contract diff` with conservative compatibility classes.
- JSONL golden cases with an explicit JSON tensor datatype allowlist.
- Strict input/response validation, sequential inference POST requests (no retries/redirects) and numeric tolerances.
- CLI commands `contract freeze`, `contract diff` and `test`; typed Python API and versioned schema resources.

**Exit gate:** deterministic local KServe-compatible end-to-end tests prove PASS, FAIL and ERROR outcomes; fixed/dynamic shape, datatype and identity changes are classified; no implicit lock updates or POST retries.

## Phase 4 — Benchmark and Differential Failure Atlas

**Implementation status:** merged in PR #7 (`e11f72d`). Local and hosted baseline gates passed; local suite 190 passed / 86 subtests.

- Sequential warm-up and latency measurement using `perf_counter_ns`.
- Min/max/mean/median and nearest-rank p95/p99; low-sample warnings and explicit request/duration budgets.
- Baseline/candidate same-suite execution using identical request IDs and input serialization.
- Per-case/per-tensor classifications, output structure checks, max absolute/relative differences and element-index paths.
- CLI commands `benchmark` and `compare`; typed Python APIs and versioned report schemas.

**Exit gate:** known-sample benchmark tests and deterministic two-endpoint comparison fixtures pass; no concurrency/retry and no causal root-cause claims.

## Phase 5 — Release Gate and evidence receipt

**Implementation status:** merged in PR #8 (`6ca249f`). Local and hosted baseline gates passed; local suite 211 passed / 91 subtests.

- Strict JSON policy with skipped/unsupported behavior.
- PASS/FAIL/ERROR semantics and required-check coverage ledger.
- Versioned JSON report/receipt, input fingerprints and receipt self-hash.
- Offline receipt verification.

**Exit gate:** closed; no vacuous PASS, all omissions visible, offline verification works without network.

## Phase 6 — Replay Capsules

**Implementation status:** merged in PR #9 (`007ec2b`). Local and hosted baseline gates passed; local suite 239 passed / 97 subtests.

- Deterministic `.iscapsule` ZIP archive with a strict four-member allowlist, fixed metadata and byte-for-byte reproducibility.
- Manifest v1 with per-member sizes/SHA-256, contract/policy identity, ordered case IDs and a manifest self-hash.
- Strict offline verifier with bounded parsing and rejection of traversal, absolute/drive/backslash paths, duplicate/unexpected members, symlinks, encryption/compression, oversized contents, unsupported versions, CRC/hash mismatch and noncanonical ZIP structure. No archive member path is extracted.
- CLI `capsule export`, `capsule verify` and `replay`; typed Python API and manifest/verification/replay schemas.
- Replay is against a separately selected target, checks discovery and contract compatibility before sending POST, and runs sequential golden cases without retries.

**Exit gate:** byte-for-byte reproducibility, malicious archive rejection, offline verification and deterministic local end-to-end replay all pass.

## Phase 7 — Quality and security closure

**Implementation status:** merged in PR #10 (`b8f4e25`). Local gates and all three required hosted baseline jobs passed. The full 30-job matrix remains configured for the `1.0.0` major-release checkpoint and has not been run yet.

- Human-readable CLI default, `--format json`, `inspect` alias and versioned CLI error envelope.
- Bounded line-by-line JSONL suite parsing; no full source-text/splitlines duplication.
- Support contract for CPython 3.11–3.15 and six OS/architecture pairs; distinguish configured matrix from completed test evidence.
- Full tests, type/lint/security and filesystem supply-chain scan; wheel/sdist, metadata, clean install and all schema resources.
- Review NFR/FR traceability, threat model, KServe protocol compatibility and platform lifecycle.

**Exit gate:** all declared local gates pass; required hosted PR baseline jobs succeed; findings and infrastructure gaps are documented, never converted to PASS.

## Phase 8 — First public release `0.5.0`

**Implementation status:** implementation and full local release validation PASS on `feature/phase-8-first-public-release`; hosted PR checks remain pending. Pre-RC compatibility/security review is recorded in `PRE_RC_COMPATIBILITY_REVIEW.md`. No tag or PyPI publication has been created.

- Dedicated first-public channel: exact `v0.5.0` only; no other `0.x` tag is eligible.
- Complete Linux x86_64 / CPython 3.11 tests, static/security and wheel/sdist/clean-install gate remains mandatory.
- Refresh first-party GitHub Actions to currently reviewed immutable SHAs; keep PyPI Trusted Publishing OIDC isolated to the publish job.
- Publish the first release notes and confirm the `0.x` API/schema compatibility boundary.
- Create a tag and GitHub Release only after the release PR is merged and the full release gate passes.
- Verify the created PyPI project, uploaded artifacts, metadata, provenance/attestation information where available, and a clean `pip install inferseal==0.5.0`.

**Exit gate:** published wheel and sdist for exact version `0.5.0`, zero runtime dependencies, correct schemas/CLI, and successful clean external installation verified from PyPI.

## Phase 9 — Stabilization and `1.0.0` major-release closure

- Collect and triage feedback from the first public `0.5.0` release; fix defects without weakening current security or fail-closed behavior.
- Review and freeze the public Python API, CLI semantics, JSON/JSONL schemas, error envelope, report/receipt/capsule contracts and compatibility/deprecation policy.
- Refresh the competitive and threat-model reviews; resolve all critical/high findings or document explicitly approved mitigations.
- Re-run the KServe/Open Inference Protocol, CPython lifecycle, GitHub runner/action, JSON Schema and PyPI OIDC forward-compatibility review before RC freeze.
- Run all 30 mandatory OS/architecture × CPython 3.11–3.15 legs against the exact `v1.0.0` candidate/tag. Every leg, including macOS Intel and Apple Silicon, must pass.
- Publish `1.0.0` only after the full exact-tag matrix, baseline tests, static/security and packaging gates pass.

**Exit gate:** documented API/schema compatibility freeze, migration/deprecation policy, full 30-job exact-tag matrix PASS, and successful OIDC PyPI publication of `1.0.0`.

## Post-MVP candidates

- N-way Runtime Parity Matrix across endpoints/backends/hardware.
- Explicit smoke/standard/deep budget profiles with transparent selection and coverage.
- gRPC adapter.
- KServe V2 binary tensor transport.
- Detached signature support for receipts/capsules via established external signing formats.
- Optional generic HTTP adapter only if it can be specified without weakening protocol guarantees.

No background daemon, hosted control plane, model registry or live telemetry service is planned for the core package.
