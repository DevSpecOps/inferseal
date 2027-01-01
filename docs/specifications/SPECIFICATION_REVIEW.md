# InferSeal Specification Review Register

- Document ID: IG-REVIEW-001
- Version: 0.1.0-draft
- Status: HISTORICAL DESIGN REGISTER; 1.0.0 PUBLIC CONTRACT RATIFIED, RELEASED AND FROZEN FOR 1.x

This register separates decisions already accepted at the product-direction level from detailed engineering parameters that must be pinned before they become public contracts.

## Accepted direction

- CPython floor >=3.11; the published 1.0.0 support range is `>=3.11,<3.16` (3.11–3.15).
- Zero runtime dependencies / Python Standard Library only.
- KServe / Open Inference Protocol V2 HTTP/REST first.
- JSON configuration, policy and reports; JSONL golden suites.
- Framework-independent; do not load, deserialize or execute model artifacts.
- Sequential MVP execution; no automatic inference POST retries.
- PASS / FAIL / ERROR with required-check coverage and fail-closed behavior.
- The five MVP differentiators listed in `WOW_FEATURES.md`.

## Detailed design decisions and implementation closure

| ID | Topic | Proposed resolution | Closure evidence |
|---|---|---|---|
| SR-01 | Tensor datatype support | Publish a strict allowlist for JSON scalar representations; initially BOOL, integer types, FP32/FP64 and BYTES strings where confirmed by protocol fixtures. FP16/BF16 and binary transport remain unsupported for golden numeric comparison in MVP. | Datatype matrix and KServe conformance tests. |
| SR-02 | Numeric comparison | Integers exact; floating values use `abs(a-e) <= atol + rtol*abs(e)`; reject non-finite values in test JSON; structural mismatch is never hidden by tolerance. | Boundary test vectors. |
| SR-03 | Percentiles | Median as P50; P95/P99 nearest-rank; warnings for low sample counts; record algorithm ID. | Known-sample table tests. |
| SR-04 | Cleartext HTTP | Permit only literal loopback hosts without credentials; require HTTPS for any non-loopback target. | URL policy and transport tests. |
| SR-05 | Contract change classification | Conservative classifier: signature changes are breaking or unclassified unless a documented rule proves compatibility; policy explicitly controls allowed classes. | Compatibility truth table. |
| SR-06 | Coverage ledger | Build expected check inventory from policy/capabilities before execution; every expected check receives exactly one state. | No-vacuous-PASS and duplicate-ID tests. |
| SR-07 | Receipt integrity | Hash canonical inputs and report sections; explicitly no signature/authorship claim in MVP. | Offline verify tests and security documentation. |
| SR-08 | Capsule determinism | ZIP_STORED, sorted member paths, fixed timestamp, normalized permissions and canonical JSON/JSONL members. | Byte-for-byte repeatability tests. |
| SR-09 | Resource limits | Define conservative defaults and hard ceilings for input file, JSONL line, case count, tensor elements, request/response bytes, archive expansion and benchmark requests. | Implemented: JSONL 16 MiB/1 MiB/10k cases, target HTTP body ceilings, bounded tensor elements, benchmark bounds and 32 MiB/16 MiB capsule limits; boundary tests. |
| SR-10 | Public API stability | API is provisional in 0.x; freeze named public objects and compatibility policy before 1.0. | Provisional `inferseal.public_api`; public API freeze is a Phase 9 task. |

## User scope approval gate

Before implementation, approve or amend:

1. The MVP feature set in Product Spec sections 6–7.
2. The five MVP differentiators in `WOW_FEATURES.md`.
3. The post-MVP deferral of Runtime Parity Matrix, budget profiles, gRPC and binary tensor transport.
4. The security/privacy boundaries and PASS/FAIL/ERROR semantics.

After approval, detailed resolutions SR-01 through SR-10 can be closed through implementation design and tests without reopening the product scope unless a material trade-off is discovered.

## Published release and Phase 9 addendum (2026-12-31)

- `0.5.0` is published on PyPI. Its wheel and sdist PEP 740 publisher attestations were verified; details are in [PUBLISHING.md](../PUBLISHING.md).
- The first Phase 9 inventory is in [API_SPECIFICATION.md](API_SPECIFICATION.md) and [V1_COMPATIBILITY_AND_FREEZE_PLAN.md](V1_COMPATIBILITY_AND_FREEZE_PLAN.md). The API/schema freeze is open and must not be mistaken for an approved 1.0 contract.

## Implementation review addendum (2026-12-31)

- SR-01–SR-09 have versioned parser/protocol implementations and regression evidence across Phases 1–7. SR-10 remains intentionally provisional for `0.x`; Phase 9 is responsible for approving and testing the `1.0.0` public API compatibility contract. No such guarantee is claimed for `0.5.0`.
- NFR-053's streaming interpretation is bounded line-by-line file parsing with at most 10,000 validated case objects held for deterministic execution; raw source file/text is not duplicated in memory.
- NFR-061's machine contract is explicit `--format json`, including `cli-error.v1` JSON on stderr. Human-readable output remains the default.
- The 30-leg matrix is configured in CI. It is not marked passed in this review unless a major-release matrix run has actually completed. See [SUPPORT_CONTRACT.md](SUPPORT_CONTRACT.md).

## Phase 7 quality closure addendum (2026-12-31)

- NFR-053 bounded streaming input is implemented: one JSONL line is read at a time, with declared/observed total-file limits, per-line limit and max-case cap; no full-file `read_bytes()` or `splitlines()` path is used by the suite loader.
- NFR-061 is implemented: human-readable output by default, `--format json` for command output, and a stable `cli-error.v1` machine-readable envelope on stderr for both argparse and application errors. `inspect` aliases `discover`.
- CI tool front-ends are pinned to pytest 9.2.0, Ruff 0.17.8, mypy 2.5.0, Bandit 1.9.4, build 1.6.1 and Twine 7.0.0; isolated setuptools backend is pinned to 84.2.1. Dev/test transitive packages are hash-locked in `requirements-dev.lock` and `requirements-test.lock`; the complete dev lock is checked with `pip-audit`. These are build/test tools only, not runtime dependencies.
- The 30-leg runner matrix is configured but remains a major-release blocking run, not a Phase 7 result. Current ordinary PR/hosted evidence is the single-platform baseline plus static/security and packaging gates.
- Trivy 0.77.0 filesystem run completed exit 0. Secret scan reported no issues. Trivy detected no language-specific package manifests and no infrastructure/config files; therefore its vulnerability and misconfiguration scanners had no dependency or IaC targets in this zero-runtime-dependency source repository. This is recorded as a scope limitation, not a full dependency/IaC audit.


## 1.0.0 release closure — 2027-01-01

This section supersedes earlier statements in this design register that the API/schema freeze or release verification remained open. Those statements describe the review state when their dated addenda were written.

- The owner ratified all six 1.x public-contract decisions on 2027-01-01. API, CLI and schema specifications are frozen for 1.x and effective in the published `1.0.0` release.
- Final Pre-RC compatibility and security-advisory review is complete; see `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`, section 14.
- The exact `v1.0.0` tag passed the pre-publication full gate (25/25 mandatory platform/interpreter jobs and three baseline jobs) in run `53068056626`.
- The tag-triggered publisher workflow `53068863454` passed 27/27 jobs, including its independent 25-configuration matrix and OIDC publication.
- PyPI wheel and sdist SHA-256 values were independently verified against PyPI metadata; both PEP 740 attestations were cryptographically verified against the exact `publish.yml@refs/tags/v1.0.0` identity. A clean official-PyPI installation, CLI version, zero runtime dependencies, PEP 561 marker and all 19 schema resources were verified. Full evidence is recorded in `PUBLISHING.md` and `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`, section 15.
- The temporary Apple Silicon ARM64 non-blocking policy remains unchanged under ADR-0020; a future policy change requires the documented explicit GitHub confirmation, native five-version run and separate owner-approved PR.

**Release outcome: COMPLETE.** InferSeal `1.0.0` is published on PyPI and its GitHub Release is public.


## Phase 10 scope promotion — 2027-01-01

The earlier design-review item that deferred Runtime Parity Matrix describes the pre-1.0 product boundary; it is superseded by the approved Phase 10 implementation scope. ADR-0021 now defines the additive N-way feature. It is not part of the published 1.0.0 wheel and does not change its frozen API/CLI/schema contracts. The development branch preflights every endpoint and every capsule case tensor before any inference POST, and enforces deterministic sequential all-pairs execution with the documented hard limits. See `RUNTIME_PARITY_MATRIX.md` and `FUNCTIONAL_REQUIREMENTS.md` FR-066/FR-071–FR-075.
