# InferSeal Quality and Security Closure Review

- Document ID: IG-QA-SEC-001
- Version: 0.1.0
- Status: PHASE 7/8 BASELINE AND FIRST-PUBLIC RELEASE PASS; PHASE 9 API/SCHEMA FREEZE REVIEW OPEN
- Review date: 2026-12-31

## Product security boundaries

InferSeal is a local, framework-independent verification CLI/library. It does not load or deserialize model artifacts, execute user Python, run plugins, or require a hosted control plane. Network interaction is limited to explicitly configured KServe V2 REST endpoints. Discovery uses GET; golden tests, benchmarks, comparisons and replay send explicit inference POSTs, sequentially and without automatic retries.

Security controls already implemented include:

- Strict target/policy/suite/contract/report/capsule parsers with unknown-key and type rejection.
- TLS certificate and hostname verification by default; cleartext HTTP restricted to literal loopback and no credentials.
- Environment-variable credential references; no literal credential fields in target configuration.
- Same-origin redirect protections and no authorization forwarding across origins.
- Request/response byte limits, connection/read timeouts, benchmark request/duration limits and JSONL line/file/case limits.
- Secret-aware redaction and credential-free report/capsule projections.
- A fixed four-member deterministic capsule ZIP profile; archive-controlled paths are never extracted.
- SHA-256 integrity checks for contract locks, receipts, capsule members and manifest. These hashes are checksums, not digital signatures or creator identity authentication.
- Human-readable CLI summaries are default; explicit JSON output and JSON errors are versioned. Suite JSONL source parsing is bounded and line-by-line.
- Pinned CI front-end tool versions and an exact isolated setuptools build backend to avoid accidental gate drift from unreviewed latest-version upgrades.
- Offline receipt and capsule verification; neither command contacts an inference endpoint.
- Coverage-ledger fail-closed gate semantics: missing, skipped or unsupported required checks cannot silently become PASS.

## Release gates

Every PR must pass:

1. Complete baseline pytest suite on Linux x86_64 / CPython 3.11.
2. Ruff lint and format.
3. Strict mypy.
4. Bandit.
5. Python compileall.
6. Wheel and sdist build, exact metadata validation, zero runtime dependencies, Twine, clean wheel install, CLI and schema resource checks, and `pip check`.

Major release tags additionally require all 25 mandatory OS/architecture/CPython configurations in `SUPPORT_CONTRACT.md`. Missing infrastructure in a required configuration blocks publication. Apple Silicon is temporarily optional/non-blocking under ADR-0020.

## Known limitations and non-claims

- Receipt/capsule SHA-256 checks provide content integrity only, not signatures or producer authenticity.
- Replay uses the capsule's embedded policy only for golden-suite numeric tolerances. It does not assert that latency benchmark and differential checks were re-executed.
- Unversioned model targets delegate version selection to the serving implementation. Operators should pin model versions where possible for repeatable release verification.
- Latency is client-observed end-to-end request time, not pure model compute time.
- A golden suite is evidence for its supplied vectors, not a calibrated model-accuracy, fairness, safety or fitness-for-purpose assessment.
- The package does not provide sandboxing against a compromised host or same-user malicious process.

## Phase 7 closure evidence

The following fields must be completed from the final local/hosted run before this review is marked CLOSED:

| Gate | Required evidence | Status |
|---|---|---|
| Full pytest | 248 passed, 98 subtests passed (2026-12-31) | PASS |
| Ruff | Lint and format | PASS |
| Strict mypy | 37 production source files | PASS |
| Bandit | No unresolved high/critical findings | PASS |
| Trivy filesystem scan | Trivy 0.77.0 exited 0; secret scanner reported no findings. Vulnerability/misconfiguration scanners detected no language-specific package manifests or configuration files, so no dependency/IaC targets were available. | PASS WITH SCOPE LIMITATION |
| actionlint | All workflows pass | PASS |
| Packaging | Wheel/sdist; exact internal metadata; zero runtime dependencies; Twine | PASS |
| Clean install | CLI, public API, PEP 561, all 13 schemas, `pip check` | PASS |
| Schemas | All 13 Draft 2020-12 meta-valid; live `cli-error.v1` conforms | PASS |
| Docs | 86 relative links; CLI/NFR/support/traceability consistency | PASS |
| Doctor | `project-doctor` 8/8 | PASS |
| Hosted PR | PR #10: Linux baseline, static/security and packaging all success | PASS |

Phase 7 closure is historical; Phases 8 and 9 are recorded separately below.

## Phase 7 local closure result

The full local acceptance script completed with exit 0 on 2026-12-31. Results: 248 passed / 98 subtests in 72.30 seconds; Ruff, source strict mypy (37 files), Bandit, actionlint, compileall, 13 JSON schemas, live CLI error-envelope schema validation, wheel/sdist, distribution metadata with zero runtime dependencies, Twine, clean install, public API, PEP 561, 13 packaged schemas, `pip check`, 86 relative Markdown links and `project-doctor` 8/8 all passed.

Trivy 0.77.0 completed with exit 0 and no secret findings reported. It detected zero language-specific dependency manifests and zero configuration/IaC files, so no dependency or misconfiguration targets were available. This is a scope limitation; it is not represented as a dependency-lock or infrastructure-as-code audit.

Phase 7 PR #10 and Phase 8 PR #11 were merged on 2026-12-31. Phase 8's local release gate passed (250 tests, 108 subtests) and all three mandatory hosted baseline jobs passed. GitHub Release `v0.5.0` was published and the PyPI OIDC workflow completed successfully. Both uploaded distributions have publisher attestations that were verified against the `DevSpecOps/inferseal` repository identity. At this Phase 7/8 closure snapshot, the 30-combination matrix was the then-proposed `1.0.0` major gate. This was subsequently amended by owner-approved ADR-0020: 25 platform/interpreter configurations are mandatory and Apple Silicon is temporarily optional/non-blocking. The current policy and Phase 9 forward-compatibility evidence are recorded in `ADR-0020` and `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`; the release proof is in `PUBLISHING.md`.


## Phase 9 — 1.0.0 contract and schema closure (opening review)

- Actual Python API exports, 22 complete public function signatures, 23 dataclass constructor signatures/fields/types/equality/frozen/hashability semantics and shallow root-mapping immutability, enum/error relationships, CLI root help and leaf paths/options/defaults/exit codes are inventory-tested in `tests/test_public_contract.py`.
- Candidate CPython metadata is now `>=3.11,<3.16` and CPython-only; the published 0.5.0 metadata remains historically `>=3.11`.
- The Phase 9 branch packages 19 Draft 2020-12 schema resources (13 shipped in 0.5.0 plus six versioned JSON result schemas newly documented). `scripts/validate_schemas.py` and full pytest meta-validate every schema, six output fixtures and three public input examples.
- `jsonschema==4.26.0` is a pinned development/CI validation dependency only; runtime `dependencies=[]` remains mandatory.
- The 1.0 compatibility contract and schema evolution are documented in `V1_COMPATIBILITY_AND_FREEZE_PLAN.md`, `SCHEMA_COMPATIBILITY.md`, `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`, ADR-0018 and ADR-0019. The threat model/residual-risk register and competitive matrix have also been refreshed. No API/schema freeze is claimed yet. The prior candidate's hosted matrix passed; the amended 25-configuration mandatory release gate and optional Apple Silicon lane must be revalidated on the current PR head.
- Development and matrix-test tooling now uses universal SHA-256 hash-locked `requirements-dev.lock` and `requirements-test.lock`; all CI/release installs use `--require-hashes`. `pip-audit` found 3 advisories in the old setuptools 79.0.1 backend pin. The backend was upgraded to 84.2.1, both lockfiles regenerated, and full-graph hash-mode `pip-audit` reports **No known vulnerabilities found** for both the 73-package dev lock and the 39-package test/matrix lock. `pip check` is clean; wheel/sdist are built with `--no-isolation` so the hash-verified build backend is the one actually used.
- Phase 9 full local acceptance against the exact `1.0.0` candidate on 2026-12-31: **298 passed, 424 subtests in 73.25s**; Ruff (69 files), strict mypy (39 source/script files), Bandit, actionlint, compileall, 19 schemas/6 output fixtures/3 input examples/13 published-schema SHA baselines/CRLF normalization, 1.0.0 wheel/sdist, distribution metadata, Twine, clean `inferseal==1.0.0` wheel install, PEP 561, `pip check`, 111 Markdown relative links, the 25-required-configuration matrix validator plus optional five-version Apple Silicon lane, and project-doctor 8/8 PASS.
- Trivy 0.77.0 clean scoped run exited 0 with zero vulnerability/misconfiguration/secret findings; it detected zero language-specific dependency manifests and zero IaC/config targets. This is a scanner scope limitation, not an external security audit or dependency/IaC inventory.
- PR #12 first hosted matrix review found two test infrastructure issues before release: the original `matrix.include` definition generated only five Apple Silicon jobs, and Windows Git checkout converted schema JSON to CRLF before SHA tests. The matrix is now explicit 6-platform × 5-Python axes, guarded by `scripts/validate_release_matrix.py`; `.gitattributes` pins JSON/JSONL to LF and baseline test canonicalizes CRLF. A full local 1.0.0 acceptance with both corrections passed (298 tests / 424 subtests). Hosted rerun is still required.
- The prior exact-head hosted validation completed the 25 mandatory configurations successfully. Apple Silicon coverage is temporarily optional/non-blocking under the owner-approved test-infrastructure exception; its manual lane remains available.


## 2026-12-31 — Apple Silicon hosted-runner allocation review

- The first hosted 30-combination PR run had 28 completed configurations and two macOS Apple Silicon combinations waiting/cancelled before obtaining runners. The targeted retry completed the Apple Silicon CPython 3.11 run natively on an M1 runner: `pip-audit` found no known vulnerabilities and the full suite passed (298 tests, 424 subtests).
- The retry API exposed duplicate same-name check-run records for that single Apple Silicon configuration: one execution succeeded while four duplicate check records remained queued; the workflow concluded success but the PR check context stayed pending. This is treated as hosted runner/check-run infrastructure instability, not a test failure or a passing result for unresolved configurations.
- CI is being changed to retain every one of the 30 OS/architecture × CPython combinations while consolidating Apple Silicon 3.11–3.15 into one sequential job on one native `macos-26` M1 runner. The other 25 combinations remain independent parallel matrix jobs. The exact-tag publish workflow will apply the same split and require both gates to succeed.
- The Apple Silicon PR job has no job dependencies and an isolated concurrency group, so it can be re-run without replaying the other 25 configurations. Infrastructure unavailability remains a release blocker; it is never converted to PASS or silently skipped.
