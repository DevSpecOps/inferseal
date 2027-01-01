# InferSeal 1.0.0 Compatibility and Freeze Plan

- Document ID: IG-V1-COMPAT-001
- Opened: 2026-12-31
- Baseline release: `0.5.0` (published)
- Branch: `feature/phase-9-stabilization-1.0.0`
- Candidate package metadata: `1.0.0`, `Development Status :: 5 - Production/Stable` (not released). The wheel/sdist candidate passes metadata validation and is built locally, and the owner-approved 25-configuration mandatory CI gate remains the release criterion; Apple Silicon is temporarily optional/non-blocking.
- Status: `1.0.0` CANDIDATE VERSION SET; LOCAL ACCEPTANCE AND API/SCHEMA TESTS IN PLACE — OWNER ACCEPTANCE RECORDED; 25-CONFIGURATION MANDATORY HOSTED GATE OPEN

## 1. Objective

Prepare a defensible `1.0.0` public contract rather than merely changing the version number. Freeze the Python import surface, CLI behavior, versioned JSON/JSONL formats, security/side-effect guarantees and supported runtime matrix. The exact `v1.0.0` release tag may be published only after all 25 mandatory platform/interpreter configurations and all other mandatory release checks pass. Apple Silicon is temporarily optional/non-blocking.

`0.5.0` is the first public release and is now verified on PyPI. Its current API and schemas remain pre-1.0. Phase 9 does not retroactively claim that 0.5 was a stable 1.x API.

## 2. Verified 0.5.0 baseline

- PyPI version: `inferseal==0.5.0`; Requires-Python `>=3.11`; no `Requires-Dist` entries.
- External install from PyPI succeeded in a clean virtual environment; CLI reports `inferseal 0.5.0`, the 13 schema resources shipped in that public release are present, and `pip check` is clean.
- Phase 8 acceptance: 250 tests and 108 subtests; Ruff, strict mypy, Bandit, actionlint, compileall, 13 JSON Schemas, wheel/sdist metadata, Twine, clean install, CLI, PEP 561 and 89 Markdown links passed. The six new schemas and their 1.0 candidate validation belong to Phase 9.
- All three required hosted PR #11 jobs passed. The release workflow `52996464535` completed successfully.
- PyPI Integrity API and `pypi-attestations` verified publish attestations for both files. Publisher identity: GitHub repository `DevSpecOps/inferseal`, workflow `publish.yml`, environment `pypi`.
- Release files and SHA-256 values are recorded in `../PUBLISHING.md`.
- Latest Phase 9 full local acceptance on 2026-12-31 using version `1.0.0`: **298 passed, 424 subtests in 73.25s**; Ruff, strict mypy, Bandit, actionlint, compileall, 19 schemas/6 output fixtures/3 input examples/13 published-schema SHA baselines with CRLF normalization, 25-required-configuration gate validator plus optional Apple Silicon lane, 1.0.0 wheel/sdist, distribution metadata, Twine, clean 1.0.0 install, 19 packaged schemas, PEP 561, `pip check`, 111 docs links and project-doctor 8/8 all passed. Clean Trivy 0.77.0 scoped scan reported 0 vulnerability/misconfiguration/secret findings but found no dependency manifests or IaC/config targets; this remains a documented scope limitation.

The original six-platform × five-CPython coverage model has been amended: 25 configurations are release-blocking; Apple Silicon is optional/non-blocking until test-machine infrastructure normalizes.

## 3. Opening implementation inventory and findings

The Phase 9 security/threat-model refresh is recorded in [`../security/THREAT_MODEL.md`](../security/THREAT_MODEL.md); the current public-product competitive comparison is in [`../competitive/COMPETITIVE_MATRIX.md`](../competitive/COMPETITIVE_MATRIX.md). These are dated engineering reviews, not independent audits or exhaustive product teardowns.

### 3.1 Python API

The current explicit root namespace is `inferseal.__all__`; the aggregate application namespace is `inferseal.public_api.__all__`. The latter exports the implemented discovery, contract, golden test, benchmark, comparison, gate, receipt and replay-capsule functions/types. The complete list and signatures are now recorded in `API_SPECIFICATION.md`.

**Finding API-01 — outdated proposed facade:** the previous API specification contained a sample `InferSeal.from_config()` client and `client.inspect()/client.run()` methods. No such class or methods exist in the package. This was an illustrative proposal, not an implementation. The specification has been reconciled to the actual 0.5.0 exports; the facade is not part of the candidate 1.0.0 API unless separately designed and implemented.

**Finding API-02 — shallow frozen values and explicit hashability (decision recorded):** exported dataclasses guarantee frozen attribute assignment. `GateReport` mapping fields and `ReplayCapsule.manifest` are defensively copied and exposed through root-level read-only mapping proxies; nested JSON values are not recursively frozen and must be treated as read-only. `ContractDifference`, `ContractDiff`, `ComparisonReport`, `GateReport`, `ReplayCapsule` and `ReplayReport` are explicitly unhashable because they can contain mapping/open-ended JSON values. Other typed value dataclasses remain hashable when values satisfy their declared types. Constructor signatures, equality, root-mapping immutability and hashability are snapshot-tested. No promise of deep immutability is made.

**Finding API-03 — exception surface (decision recorded):** `InferSealError` is the stable catch-all base. `HttpStatusError` and `UnsupportedCapabilityError` remain the two explicitly exported specialized errors. Internal subclasses such as `ConfigurationError`, `ValidationError`, `TransportError` and `IntegrityError` remain implementation details; applications must not depend on their concrete types unless a future version explicitly promotes them. Contract tests lock the export list and subtype relationships.

**Finding API-04 — JSON document return types (decision recorded):** functions returning JSON-compatible dictionaries (`build_contract_draft`, `export_capsule`, `verify_gate_receipt`) deliberately return detached serialization documents, not dataclass wrappers. Their `schema_version`, required fields and semantics are documented in the schema catalogue and validated against fixtures. No additional wrapper types are introduced for 1.0 without a demonstrated ergonomic need.

### 3.2 CLI

The current command tree is:

- `discover` (`inspect` alias)
- `contract freeze`, `contract diff`
- `test`, `benchmark`, `compare`, `gate`, `verify`
- `capsule export`, `capsule verify`, `replay`

Every leaf command supports `--format human|json`. Exit codes are `0` success, `1` verification failure, `2` invalid input, `3` execution error, `4` integrity error and `5` internal error. Machine-readable errors use `inferseal.cli-error.v1` on stderr. The exact options/defaults and semantic behavior are captured in `CLI_SPECIFICATION.md`.

**Finding CLI-01 — opening snapshot implemented:** `tests/test_public_contract.py` locks the current leaf command tree, discover/inspect alias, option names, output format choices/defaults and repeatable-option behavior. Existing CLI tests cover JSON/human rendering and error-envelope behavior. The final 1.0 freeze still requires an approved root/leaf help and exit-code inventory and full regression on every matrix leg.

### 3.3 Schemas and persisted data

The 1.0 candidate now includes 19 Draft 2020-12 schema resources: the 13 files shipped in `0.5.0` plus six result-envelope schemas added in Phase 9. The full file/ID inventory is in `SCHEMA_COMPATIBILITY.md`. Each schema is meta-validated; six output fixtures and target/policy/JSONL input examples are validated against their schemas. The `0.5.0` release itself remains unchanged at 13 resources.

**Finding SCHEMA-01 — strict v1 compatibility:** because v1 object schemas commonly use `additionalProperties: false`, adding a new field to an existing v1 format may cause an older strict consumer to reject a newer producer's document. The safe default for 1.x is to freeze existing v1 resource semantics and field sets. A genuinely incompatible or forward-incompatible format change receives a new `v2` schema identifier and explicit read/write compatibility behavior.

**Finding SCHEMA-02 — migration evidence:** there is no published migration framework for prior schema versions. Before `1.0.0`, decide which of the 13 v1 schemas are user-persisted inputs, which are output/evidence documents, and which require explicit backward-reader fixtures. Add golden fixtures for representative valid/invalid documents and tampering cases.

### 3.4 Runtime and support metadata

The mandatory major gate includes CPython 3.11–3.15 across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64: 25 platform/interpreter combinations. macOS Apple Silicon ARM64 is exercised separately through a manual, non-blocking lane.

**Finding RUNTIME-01 — unbounded published metadata:** PyPI 0.5.0 metadata states `>=3.11`, while the tested support contract is CPython 3.11–3.15. That historic public metadata admits future Python minors not in the current matrix. The Phase 9 source branch now uses `>=3.11,<3.16` and adds CPython-only classifiers for the 1.0.0 candidate. This decision must be reconfirmed against Python lifecycle and matrix availability immediately before RC; the already-published 0.5.0 metadata cannot be retroactively changed.

CPython 3.11–3.13 were security-fix-only as of the 2026-12-31 support review; 3.14 and 3.15 were in bugfix phase. Reconfirm support status and the runner inventory before the `1.0.0` RC because the current support set may be stale by then.

### 3.5 Security/side-effect guarantees

Candidate guarantees requiring explicit 1.0 regression coverage:

- Discovery uses GET requests only.
- Inference POST is opt-in and explicit, sequential and never automatically retried.
- Offline receipt/capsule verification makes no endpoint request.
- Remote non-loopback endpoints require HTTPS and certificate validation; cleartext HTTP is limited to loopback and cannot carry credentials.
- Credentials are referenced through environment variable names and diagnostics must not leak their values.
- Network timeouts, request/response sizes and replay archive parsing remain bounded.
- The runtime dependency list remains empty; no model artifact is deserialized or executed.
- Receipt/capsule hashes are content-integrity controls, not signatures or producer identity.

## 4. Candidate 1.x compatibility policy

The following decisions are recorded as the current 1.0 candidate contract; final freeze remains contingent on complete review and major-release validation:

| Surface | Candidate 1.x rule |
|---|---|
| Python imports | Freeze the approved `inferseal.__all__` and `inferseal.public_api.__all__`; new exports may be added, existing names remain available. |
| Function signatures | Do not remove/reorder existing parameters or change their meaning. New optional parameters are keyword-only and have backward-compatible defaults. |
| Data classes/enums | Do not remove or rename public fields/members or change their meaning/value. New fields require safe defaults and explicit compatibility tests. Dataclass attribute assignment is frozen; `GateReport` and `ReplayCapsule` expose defensively copied root mapping proxies; nested values are not deeply immutable. Six mapping/open-value dataclasses are explicitly unhashable. |
| Exceptions | `InferSealError` is the catch-all public base; `HttpStatusError` and `UnsupportedCapabilityError` are the only specialized error exports in the candidate public lists. Other subtypes remain internal. |
| CLI | Do not remove/rename commands/options, change defaults or reinterpret existing switches in 1.x. New commands/options may be added. Exit codes 0–5 retain semantics. |
| JSON/JSONL schemas | Existing v1 IDs/field meanings remain frozen. Breaking or forward-incompatible format changes use new schema IDs and explicit migration/read behavior. |
| Security semantics | Do not weaken HTTPS, credential redaction, bounded parsing, explicit POST, no-retry, offline verification or fail-closed policy behavior. |
| Runtime dependencies | Keep `dependencies = []`; build/test tools are not runtime requirements. |
| Python/platform support | Package metadata must not advertise untested interpreter versions; the mandatory major matrix covers all five release-blocking platform/architecture pairs across each declared CPython minor. Apple Silicon remains an intended compatibility target with opt-in, per-commit evidence under temporary ADR-0020 policy; do not imply release certification when its optional lane is not run. |

Deprecation policy: no removal or behavior-breaking change within 1.x. Any deprecation requires a documented replacement, release notes, an observable warning where appropriate and a migration period. A removal requires a new major version.

## 5. Compatibility automation required

1. Export inventory test: exact top-level and `inferseal.public_api.__all__` allowlists, class/function identity and supported import paths.
2. Signature snapshots: inspect all 22 public application functions and lock parameter names, order, kind, defaults and return annotations. Do not blindly snapshot internal/private symbols.
3. Type behavior fixtures: 23 exported dataclass constructor signatures and field names/order/types; equality, frozen assignment and hashability contracts; enum values and the documented shallow mapping mutability rule.
4. CLI snapshots: root and leaf help/options/defaults, command aliases, exit-code mapping, JSON error envelope and human output invariants.
5. Schema compatibility: validate frozen v1 golden documents, unknown-field rejection, strict JSONL limits, report round-trip and archive/evidence integrity cases.
6. Cross-platform suite: complete tests on the 25 mandatory OS/architecture × CPython 3.11–3.15 configurations; Apple Silicon remains an optional manual lane under ADR-0020 until test-machine infrastructure normalizes.
7. Clean install: wheel/sdist metadata, exact `Requires-Python`, zero runtime dependencies, PEP 561 marker, every schema resource, CLI smoke and `pip check`.

## 6. Release gate for `1.0.0`

- Complete API/CLI/schema compatibility freeze and migration notes.
- Re-run protocol, schema, CPython lifecycle, GitHub runner/action, dependency/security advisory and PyPI Trusted Publisher forward-compatibility review immediately before RC freeze.
- Refresh exact supported Python/runtime metadata in `pyproject.toml`, `SUPPORT_CONTRACT.md` and CI matrix consistently.
- Add `major-release` label to the release PR; all 25 mandatory CI platform/interpreter configurations must pass before merge. Apple Silicon is manually dispatched and non-blocking under ADR-0020.
- Create the exact `v1.0.0` tag only from merged `main`; publish a non-prerelease GitHub Release.
- The release workflow repeats all 25 mandatory platform/interpreter combinations against the exact tag and separately runs static/security, build, metadata, Twine and clean-install checks. The publish job may run only when every required result is successful; it has no Apple Silicon dependency.
- Publish through PyPI OIDC only; verify wheel/sdist digests and attestations and install `inferseal==1.0.0` from PyPI in a fresh environment.
- Any failed, skipped or unavailable required matrix leg blocks publication. Infrastructure failures must be diagnosed/retried without dropping coverage.

## 7. Phase 9 work packages and status

| Work package | Current status | Exit evidence |
|---|---|---|
| P9.1 — Public API/CLI/schema inventory | COMPLETE | `API_SPECIFICATION.md`, `CLI_SPECIFICATION.md`, `SCHEMA_COMPATIBILITY.md`, actual source inventory and exact snapshots |
| P9.2 — Approve public export and exception surface | CANDIDATE DECISION + COMPLETE SIGNATURE TESTS IMPLEMENTED | `inferseal.__all__`, `inferseal.public_api.__all__`, 22 full function signature snapshots and public error subtype tests; final review pending |
| P9.3 — Data model mutability and return types | CANDIDATE DECISIONS + REGRESSION TESTS IMPLEMENTED | 23 dataclass constructor/field-order/type/equality/frozen/hashability snapshots; six open-mapping types explicitly unhashable; root mappings on GateReport/ReplayCapsule are defensive read-only proxies; detached JSON results use versioned schemas |
| P9.4 — CLI and error compatibility snapshots | IMPLEMENTED CANDIDATE; REVIEW PENDING | Root help/version, command paths, aliases, option names/defaults, format mode and repeatable options locked; JSON invalid/execution/integrity/internal errors and exit codes covered by integration tests |
| P9.5 — Schema v1 freeze/migration contract | IMPLEMENTED CANDIDATE; REVIEW PENDING | 19 schema resources meta-valid; six output fixtures, three input examples, source-ID registry and negative v2/unknown-field tests are in place; all 13 original 0.5.0 schema digests are pinned; migration/forward-reader review remains |
| P9.6 — Python metadata and platform contract | IMPLEMENTED ON PHASE 9 BRANCH; REVIEW PENDING | `>=3.11,<3.16`, CPython-only classifiers; lifecycle recheck required before RC |
| P9.7 — Security/protocol/standards and competitive review | INITIAL REVIEW COMPLETE; FINAL REVIEW REQUIRED BEFORE RC | `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`, updated threat model/residual-risk register and competitive matrix; residual risks explicitly accepted by the owner on 2027-01-01. Repeat action/advisory/standards review before RC freeze remains mandatory |
| P9.8 — Full major-release matrix and exact-tag gate | 25 REQUIRED CONFIGURATIONS; APPLE SILICON OPTIONAL; HOSTED VALIDATION PASSED ON PRIOR POLICY HEAD | Five mandatory platform objects × five CPython versions (25 required configurations); a separate manual Apple Silicon lane is optional/non-blocking. `scripts/validate_release_matrix.py` guards mandatory cross-product cardinality, optional ARM policy, PR label trigger and fail-closed publish condition. `.gitattributes` fixes JSON/JSONL LF; baseline hashes normalize CRLF. Local full acceptance and hosted major gate passed on the prior policy head; the new 25-required/optional-ARM policy is being implemented and must pass fresh hosted validation. |

**Phase 9 exit:** all decisions approved, the 1.0 contract and compatibility tests merged, every security/protocol blocker resolved or owner-accepted, and all 25 mandatory exact-tag platform/interpreter configurations PASS. Apple Silicon is optional/non-blocking until test-machine infrastructure normalizes. Only then may `1.0.0` be published.
