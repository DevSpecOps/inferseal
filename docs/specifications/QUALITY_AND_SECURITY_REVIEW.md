# InferSeal Quality and Security Closure Review

- Document ID: IG-QA-SEC-001
- Version: 0.1.0
- Status: PHASE 7 LOCAL AND HOSTED BASELINE GATES PASS; PHASE 8 PRE-RC REVIEW COMPLETE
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

Major release tags additionally require all 30 OS/architecture/CPython matrix legs in `SUPPORT_CONTRACT.md`. Missing runner infrastructure is not a pass.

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

No release tag or PyPI upload is permitted as part of this phase.

## Phase 7 local closure result

The full local acceptance script completed with exit 0 on 2026-12-31. Results: 248 passed / 98 subtests in 72.30 seconds; Ruff, source strict mypy (37 files), Bandit, actionlint, compileall, 13 JSON schemas, live CLI error-envelope schema validation, wheel/sdist, distribution metadata with zero runtime dependencies, Twine, clean install, public API, PEP 561, 13 packaged schemas, `pip check`, 86 relative Markdown links and `project-doctor` 8/8 all passed.

Trivy 0.77.0 completed with exit 0 and no secret findings reported. It detected zero language-specific dependency manifests and zero configuration/IaC files, so no dependency or misconfiguration targets were available. This is a scope limitation; it is not represented as a dependency-lock or infrastructure-as-code audit.

Phase 7 PR #10 was merged on 2026-12-31 as `b8f4e258be217212fbf006da225b3ce68b6af4b3`. Hosted Linux x86_64 / CPython 3.11 tests, static quality/security, and packaging/clean-install jobs all passed. The 30-leg major matrix remains configured but was correctly skipped for this non-major PR; it is not represented as completed evidence. The Phase 8 forward-compatibility review is recorded in `PRE_RC_COMPATIBILITY_REVIEW.md`.
