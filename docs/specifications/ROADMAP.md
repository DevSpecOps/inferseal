# InferSeal Roadmap

> Product horizons, requirements and governance now live in the [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md). This document preserves the historical phase chronology and links to detailed execution plans.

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
- Python floor >=3.11; the published 1.0.0 support range is CPython 3.11–3.15 (`>=3.11,<3.16`); empty runtime dependencies.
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

**Implementation status:** merged in PR #10 (`b8f4e25`). Local gates and all three required hosted baseline jobs passed. The 25-configuration matrix is mandatory for the `1.0.0` major-release checkpoint; Apple Silicon remains optional/non-blocking under the temporary infrastructure exception.

- Human-readable CLI default, `--format json`, `inspect` alias and versioned CLI error envelope.
- Bounded line-by-line JSONL suite parsing; no full source-text/splitlines duplication.
- Support intent for CPython 3.11–3.15 across six OS/architecture pairs; distinguish the 25-configuration mandatory release gate from optional Apple Silicon evidence and from completed test results.
- Full tests, type/lint/security and filesystem supply-chain scan; wheel/sdist, metadata, clean install and all schema resources.
- Review NFR/FR traceability, threat model, KServe protocol compatibility and platform lifecycle.

**Exit gate:** all declared local gates pass; required hosted PR baseline jobs succeed; findings and infrastructure gaps are documented, never converted to PASS.

## Phase 8 — First public release `0.5.0`

**Implementation status:** COMPLETE — published on 2026-12-31. PR #11 merged as `d64c9b8`; tag `v0.5.0` and GitHub Release are live. PyPI OIDC workflow `52996464535` succeeded, both wheel/sdist PEP 740 publisher attestations were verified, and a clean external PyPI install passed. Release evidence and SHA-256 values are recorded in `PUBLISHING.md`.

- Exact `v0.5.0` first-public channel was enforced; all other `0.x` tags are rejected.
- Local release gate passed: 250 tests / 108 subtests; static/security, schema, package metadata, Twine, clean install and CLI gates passed.
- All three required hosted PR #11 baseline checks passed.
- Annotated `v0.5.0` tag and GitHub Release were created only from merged `main`.
- PyPI OIDC workflow `52996464535` uploaded wheel and sdist successfully.
- Both PEP 740 publish attestations were verified; clean external PyPI install passed; zero runtime dependencies and 13 shipped schemas verified.

**Exit gate:** COMPLETE. Release proof and artifact digests are recorded in `PUBLISHING.md`.

## Phase 9 — Stabilization and `1.0.0` major-release closure

**Release status (2027-01-01):** InferSeal `1.0.0` is published on PyPI and the GitHub Release is live. Implementation and owner-ratified 1.x contracts are merged to `main`; the final Pre-RC review is complete. Pre-publication exact-tag CI run `53068056626` passed all 25 mandatory platform/interpreter configurations and three baseline jobs; the publisher workflow `53068863454` independently repeated the full 25-config matrix and completed 27/27 jobs successfully, including OIDC publication. Both PyPI artifacts and PEP 740 attestations were independently verified; hashes and upload details are in `docs/PUBLISHING.md`. Apple Silicon remains temporarily optional/non-blocking under ADR-0020 until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization, the full five-version native ARM64 manual lane passes and a separate reviewed policy PR restores it as mandatory.

- Public Python API, exception, dataclass, CLI, v1 schema/migration and runtime compatibility decisions are owner-ratified and frozen for 1.x on 2027-01-01. Exact exports/signatures/data-model behavior are in `API_SPECIFICATION.md`; tests are in `tests/test_public_contract.py`.
- Bound interpreter metadata to the actually tested CPython set (or expand the matrix before advertising additional interpreters).
- CLI command/option/default/alias semantics, stable exit codes and JSON error envelope are frozen for 1.x; exact argparse help whitespace is not part of the promise.
- The 19 existing v1 schema IDs/field semantics and the no-automatic-migration, fail-closed unknown-major policy are frozen for 1.x. New breaking/forward-incompatible formats require explicit v2 identifiers, readers/writers and migration guidance.
- Collect and triage feedback from the first public `0.5.0` release; fix defects without weakening current security or fail-closed behavior.
- Approve a documented 1.x deprecation and migration policy; preserve frozen contracts for the full 1.x line.
- The Phase 9 competitive matrix and threat model were refreshed in `docs/competitive/COMPETITIVE_MATRIX.md` and `docs/security/THREAT_MODEL.md`; the owner accepted the documented threat-model residual risks on 2027-01-01. Keep these records current and resolve newly identified critical/high findings or document explicitly approved mitigations. The final Pre-RC source/advisory refresh is complete; repeat it immediately before a future tag/publication.
- Final Pre-RC KServe/Open Inference Protocol, CPython lifecycle, GitHub runner/action, JSON Schema, dependency/security advisory and PyPI OIDC review completed 2027-01-01; evidence and watch items are recorded in section 14 of `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`. Repeat the source/advisory check immediately before a future tag/publication because advisory status can change.
- Exact `v1.0.0` tag release completed on 2027-01-01: pre-publication full gate passed 25/25 mandatory OS/architecture × CPython 3.11–3.15 configurations plus all baseline checks; `publish.yml` repeated the same matrix on the exact tag and completed the OIDC PyPI upload only after success. See the release record in `docs/PUBLISHING.md`.
- Keep Apple Silicon ARM64 manually dispatched and non-blocking under ADR-0020 until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization, the full five-version native ARM64 lane passes, and a separate reviewed owner-approved policy PR restores it as mandatory.

**Exit gate: COMPLETE.** Final Pre-RC compatibility/advisory review, owner release authorization, all 25 mandatory exact-tag configurations, baseline/static/security/package checks and OIDC PyPI publication all passed. `inferseal==1.0.0` is published and both artifact attestations were verified. The owner-approved 1.x API/CLI/schema freeze is active. Apple Silicon remains non-blocking under ADR-0020 until the explicit GitHub confirmation and native-run criteria are fulfilled.



## Phase 10 — N-way Runtime Parity Matrix (1.x development line)

**Status:** COMPLETE. PR #17 merged to `main` on 2027-01-01 as `c064fbbf0064c39c7ed485eeefeca5cb58c14a4f`; hosted run `53124516794` passed all three required PR baseline checks. This is additive to the 1.x API and does not change the immutable `v1.0.0` tag or PyPI files.

- Add `compare_capsule_matrix` and `inferseal parity` to run a single verified `.iscapsule` against 2–8 explicitly named endpoints.
- Enforce an all-target preflight: offline capsule verification, sequential read-only discovery, comparison of every live signature to the capsule lock, validation of every case input/expected-output tensor against every endpoint signature, and a second model-metadata fingerprint read for every discovery-eligible endpoint. Any failed freshness check blocks all inference POSTs; the check narrows but cannot eliminate a server-side TOCTOU window.
- Execute one inference POST per endpoint/case in deterministic order; derive all unordered pair comparisons from those responses rather than re-running requests for each pair. Relative tolerance is explicitly left-anchored and recorded.
- Bound the feature at 2,000 requests and 10,000 pair-case records; keep it sequential, redact payloads and refuse report overwrite.
- Add the development-only twentieth JSON Schema resource `inferseal.parity-matrix-report.v1`; the published 1.0.0 wheel remains at 19 resources until a future release includes the extension.
- Local acceptance: `tests/test_parity_matrix.py`, additive public API/CLI contract snapshots, strict schema/fixture validation, 314 full-suite tests / 449 subtests, strict quality/security, clean package install and zero known lockfile vulnerabilities. Hosted PR baseline `53124516794`: all three required checks SUCCESS; optional major/Apple Silicon jobs correctly SKIPPED.
- Merge: PR #17 squash-merged as `c064fbb`; `main` and `origin/main` synchronized and clean.

The feature is in the main development tree but is not included in the published PyPI 1.0.0 files. The cumulative release plan to 1.5.0 is in [Roadmap to 1.5.0](ROADMAP_TO_1.5.0.md) and [ADR-0022](../adr/ADR-0022-roadmap-to-1.5.0.md).

## Product horizons and future candidates

The strategic product horizon is maintained in the [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md). The 1.5.0 and 2.0.0 documents remain the detailed engineering plans. The 2.x portfolio is candidate-only and the 3.x+ portfolio is research-only until the governance gates are met.

The core product remains local-first and does not imply a background daemon, hosted control plane, model registry or live telemetry service.


## Phases 11–15 — cumulative development plan to 1.5.0

**Status:** owner-directed execution plan accepted 2027-01-01; Phases 11 and 12 are complete, with Phase 12 merged as PR #20 (`02c2ffc`). Detailed milestone scopes and exit gates are in [ROADMAP_TO_1.5.0.md](ROADMAP_TO_1.5.0.md) and [ADR-0022](../adr/ADR-0022-roadmap-to-1.5.0.md). The sequence is: Phase 11 Verification Profiles; Phase 12 KServe V2 REST Binary Tensor Data; Phase 13 KServe V2 gRPC; Phase 14 detached evidence signatures; Phase 15 integrated interoperability and release hardening.

The `1.1.0`–`1.4.0` values are planning checkpoints only, not package bumps or external releases. The package remains at 1.0.0 while development proceeds. Exactly `1.5.0` is the designated cumulative feature-milestone candidate; before its tag, the release validator/workflow must gain a narrow exact-tag exception and the candidate must pass all baseline gates plus the full 25-configuration mandatory matrix. PyPI publication remains a separate final authorization after exact-tag proof.


## Phase 11 — Verification Profiles (1.1.0 engineering checkpoint)

**Status:** COMPLETE. PR #19 merged to `main` as `f853449` after all three mandatory hosted baseline checks passed. The phase adds versioned `verification-profile.v1` and `profiled-execution-report.v1` documents, deterministic `smoke`/`standard`/`deep` selection, explicit case/request/coverage accounting, best-effort duration enforcement with `NOT_RUN` reporting, and profile-aware test/compare/parity/gate CLI and Python APIs. Local regression passed 355 tests /559 subtests; strict lint/type/security/package/schema gates passed. Existing `suite.v1`, legacy report schemas and frozen public runner signatures remain unchanged. No package version bump, release tag or PyPI upload was made. See [VERIFICATION_PROFILES.md](VERIFICATION_PROFILES.md) and [ADR-0023](../adr/ADR-0023-verification-profiles.md).


## Phases 16–22 — cumulative roadmap to 2.0.0

**Status:** owner-directed roadmap established 2027-01-01 in [ROADMAP_TO_2.0.0.md](ROADMAP_TO_2.0.0.md) and [ADR-0025](../adr/ADR-0025-roadmap-to-2.0.0.md). After the cumulative 1.5.0 release, the major line proceeds through: (16) architecture and compatibility closure; (17) unified transport core and conformance; (18) declarative verification plans; (19) deterministic counterexample minimization; (20) evidence trust policy v2; (21) pinned interoperability lab and mandatory internal dogfooding; (22) Pre-RC closure, full matrix, RC and release.

Phase 21 requires three independent successful end-to-end runs from clean installed artifacts against pinned, independently implemented local inference servers. A source checkout or mocks alone do not satisfy the 2.0 self-test requirement. Phase 22 repeats the forward-compatibility/security review and requires the complete then-supported platform/interpreter matrix. Breaking decisions are closed before implementation; v1 contracts remain immutable.
