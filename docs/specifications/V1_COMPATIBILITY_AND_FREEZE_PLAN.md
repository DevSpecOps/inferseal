# InferSeal 1.0.0 Compatibility and Freeze Plan

- Document ID: IG-V1-COMPAT-001
- Opened: 2026-12-31
- Baseline release: `0.5.0` (published)
- Branch: `main` (candidate merged in PR #12 at `0eef4818ddf2b3bb25dc6adb26983f74221a2a9a`)
- Published package metadata: `1.0.0`, `Development Status :: 5 - Production/Stable`, published to PyPI on 2027-01-01 through GitHub OIDC Trusted Publishing.
- Status: OWNER RATIFIED THE SIX 1.x PUBLIC-CONTRACT DECISIONS; API/CLI/SCHEMA FROZEN FOR 1.x; FINAL PRE-RC REVIEW COMPLETE; EXACT-TAG PUBLISHER GATE PASSED (27/27 JOBS); 25/25 REQUIRED CONFIGURATIONS PASSED; PYPI FILES AND PEP 740 ATTESTATIONS VERIFIED; 1.0.0 RELEASED; APPLE SILICON TEMPORARY NON-BLOCKING EXCEPTION ACTIVE

## 1. Objective

Prepare a defensible `1.0.0` public contract rather than merely changing the version number. Freeze the Python import surface, CLI behavior, versioned JSON/JSONL formats, security/side-effect guarantees and supported runtime matrix. The exact `v1.0.0` release tag was published only after all 25 mandatory platform/interpreter configurations and all other mandatory release checks passed. Future major-release tags follow the same gate. Apple Silicon is temporarily optional/non-blocking.

`0.5.0` is the first public release and is now verified on PyPI. Its current API and schemas remain pre-1.0. Phase 9 does not retroactively claim that 0.5 was a stable 1.x API.

## 2. Verified 0.5.0 baseline

- PyPI version: `inferseal==0.5.0`; Requires-Python `>=3.11`; no `Requires-Dist` entries.
- External install from PyPI succeeded in a clean virtual environment; CLI reports `inferseal 0.5.0`, the 13 schema resources shipped in that public release are present, and `pip check` is clean.
- Phase 8 acceptance: 250 tests and 108 subtests; Ruff, strict mypy, Bandit, actionlint, compileall, 13 JSON Schemas, wheel/sdist metadata, Twine, clean install, CLI, PEP 561 and 89 Markdown links passed. The six new schemas and their 1.0 candidate validation belong to Phase 9.
- All three required hosted PR #11 jobs passed. The release workflow `52996464535` completed successfully.
- PyPI Integrity API and `pypi-attestations` verified publish attestations for both files. Publisher identity: GitHub repository `DevSpecOps/inferseal`, workflow `publish.yml`, environment `pypi`.
- Release files and SHA-256 values are recorded in `../PUBLISHING.md`.
- Pre-release Phase 9 local acceptance (before exact-tag validation) on the merged `1.0.0` release-candidate tree: **304 passed, 424 subtests in 77.75s**; focused release-matrix validator tests: 14 passed / 2 subtests. Ruff, strict mypy (39 source files), Bandit, actionlint, compileall, all 19 schemas/6 output fixtures/3 input examples/13 published-schema SHA baselines, 25-required-configuration validator, both SHA-256 lockfile audits, 111 relative Markdown links, package wheel/sdist, distribution metadata, Twine, clean wheel install, 19 packaged schemas, PEP 561 and `pip check` all passed using the hash-locked toolchain. `project-doctor` 8/8 passed. Clean Trivy 0.77.0 scoped scan reported 0 vulnerability/misconfiguration/secret findings but found no dependency manifests or IaC/config targets; this remains a documented scope limitation.

The original six-platform × five-CPython coverage model has been amended: 25 configurations are release-blocking; Apple Silicon remains optional/non-blocking until GitHub explicitly confirms hosted ARM64 runner normalization and the full five-version native ARM64 manual lane passes, as specified in ADR-0020.

## 3. Opening implementation inventory and findings

The Phase 9 security/threat-model refresh is recorded in [`../security/THREAT_MODEL.md`](../security/THREAT_MODEL.md); the current public-product competitive comparison is in [`../competitive/COMPETITIVE_MATRIX.md`](../competitive/COMPETITIVE_MATRIX.md). These are dated engineering reviews, not independent audits or exhaustive product teardowns.

### 3.1 Python API

The current explicit root namespace is `inferseal.__all__`; the aggregate application namespace is `inferseal.public_api.__all__`. The latter exports the implemented discovery, contract, golden test, benchmark, comparison, gate, receipt and replay-capsule functions/types. The complete list and signatures are now recorded in `API_SPECIFICATION.md`.

**Finding API-01 — outdated proposed facade:** the previous API specification contained a sample `InferSeal.from_config()` client and `client.inspect()/client.run()` methods. No such class or methods exist in the package. This was an illustrative proposal, not an implementation. The specification has been reconciled to the actual published 0.5.0 baseline and the stable 1.0.0 exports; the facade is not part of the published 1.x API unless separately designed and implemented.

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

**Finding CLI-01 — compatibility snapshot implemented:** `tests/test_public_contract.py` locks the current leaf command tree, discover/inspect parser identity, option names, output format choices/defaults and repeatable-option behavior. It smoke-checks root help content and verifies the version flag; integration tests cover human/JSON rendering, JSON error envelopes and representative exit-code mappings. It does not byte-snapshot every line of root and leaf help text. The 1.0 freeze therefore promises command names, options, defaults, aliases, format and exit-code semantics—not exact whitespace or argparse help formatting. The 25-configuration hosted gate passed on the merged candidate tree.

### 3.3 Schemas and persisted data

The published 1.0.0 package includes 19 Draft 2020-12 schema resources: the 13 files shipped in `0.5.0` plus six result-envelope schemas added in Phase 9. The full file/ID inventory is in `SCHEMA_COMPATIBILITY.md`. Each schema is meta-validated; six output fixtures and target/policy/JSONL input examples are validated against their schemas. The `0.5.0` release itself remains unchanged at 13 resources.

**Finding SCHEMA-01 — strict v1 compatibility:** because v1 object schemas commonly use `additionalProperties: false`, adding a new field to an existing v1 format may cause an older strict consumer to reject a newer producer's document. The safe default for 1.x is to freeze existing v1 resource semantics and field sets. A genuinely incompatible or forward-incompatible format change receives a new `v2` schema identifier and explicit read/write compatibility behavior.

**Finding SCHEMA-02 — migration policy:** the schema catalogue now classifies all 19 resources as external/configuration inputs, persisted contract/evidence, reports/command results or archive manifest. There is no automatic migration framework and none is promised for 1.0. Readers accept only explicitly supported version identifiers and fail closed on unknown majors; no best-effort downgrade or implicit transformation is performed. Existing 13 v1 schema resources remain content-identical to the published 0.5.0 wheel. Valid/invalid inputs, output fixtures, unknown-v2 rejection and tamper cases are exercised by the current regression suite. A future v2 format must ship its own readers/writers, compatibility matrix and migration guide before release.

### 3.4 Runtime and support metadata

The mandatory major gate includes CPython 3.11–3.15 across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64: 25 platform/interpreter combinations. macOS Apple Silicon ARM64 is exercised separately through a manual, non-blocking lane.

**Finding RUNTIME-01 — unbounded published metadata:** PyPI 0.5.0 metadata states `>=3.11`, while the tested support contract is CPython 3.11–3.15. That historic public metadata admits future Python minors not in the current matrix. The Phase 9 source branch set `>=3.11,<3.16` and added CPython-only classifiers for 1.0.0. The final Pre-RC lifecycle review reconfirmed this bound, the exact-tag mandatory matrix passed, and the published package enforces the tested CPython 3.11–3.15 range. The already-published 0.5.0 metadata cannot be retroactively changed.

CPython 3.11–3.13 were security-fix-only as of the final 2027-01-01 Pre-RC review; 3.14 and 3.15 were in bugfix phase. Reconfirm support status and runner inventory before future major releases because lifecycle states and runner availability can change.

### 3.5 Security/side-effect guarantees

Published 1.0.0 guarantees with regression coverage:

- Discovery uses GET requests only.
- Inference POST is opt-in and explicit, sequential and never automatically retried.
- Offline receipt/capsule verification makes no endpoint request.
- Remote non-loopback endpoints require HTTPS and certificate validation; cleartext HTTP is limited to loopback and cannot carry credentials.
- Credentials are referenced through environment variable names and diagnostics must not leak their values.
- Network timeouts, request/response sizes and replay archive parsing remain bounded.
- The runtime dependency list remains empty; no model artifact is deserialized or executed.
- Receipt/capsule hashes are content-integrity controls, not signatures or producer identity.

## 4. Owner-ratified 1.x compatibility policy

The owner ratified the following public compatibility decisions on 2027-01-01. They were implemented, tested on the exact `v1.0.0` tag and are effective for the published `1.x` line:

| Surface | Frozen 1.x rule |
|---|---|
| Python imports | Freeze the approved `inferseal.__all__` and `inferseal.public_api.__all__`; new exports may be added, existing names remain available. |
| Function signatures | Do not remove/reorder existing parameters or change their meaning. New optional parameters are keyword-only and have backward-compatible defaults. |
| Data classes/enums | Do not remove or rename public fields/members or change their meaning/value. New fields require safe defaults and explicit compatibility tests. Dataclass attribute assignment is frozen; `GateReport` and `ReplayCapsule` expose defensively copied root mapping proxies; nested values are not deeply immutable. Six mapping/open-value dataclasses are explicitly unhashable. |
| Exceptions | `InferSealError` is the catch-all public base; `HttpStatusError` and `UnsupportedCapabilityError` are the only specialized error exports in the published public lists. Other subtypes remain internal. |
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
6. Cross-platform suite: complete tests on the 25 mandatory OS/architecture × CPython 3.11–3.15 configurations; Apple Silicon remains an optional manual lane under ADR-0020 until explicit GitHub capacity/scheduling normalization confirmation and successful full five-version native ARM64 validation.
7. Clean install: wheel/sdist metadata, exact `Requires-Python`, zero runtime dependencies, PEP 561 marker, every schema resource, CLI smoke and `pip check`.

## 6. Release gate for `1.0.0`

- Complete API/CLI/schema compatibility freeze and migration notes.
- Before the 1.0.0 RC, the protocol, schema, CPython lifecycle, GitHub runner/action, dependency/security advisory and PyPI Trusted Publisher forward-compatibility review was refreshed; the result is in `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md` section 14. Repeat this review immediately before every future major release.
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
| P9.2 — Approve public export and exception surface | OWNER RATIFIED 2027-01-01; FROZEN FOR 1.x | Root `inferseal.__all__` (16 names), aggregate `inferseal.public_api.__all__` (53 names), 22 complete function signature snapshots and explicit error inheritance/export tests; exact list is in `API_SPECIFICATION.md`. |
| P9.3 — Data model mutability and return types | OWNER RATIFIED 2027-01-01; FROZEN FOR 1.x | 23 dataclass constructor/field-order/type/equality/frozen/hashability snapshots; six open-mapping types explicitly unhashable; GateReport mappings and ReplayCapsule manifest are defensive root-level read-only proxies (nested values are not deep-frozen); JSON-returning functions return detached documents validated by schemas. |
| P9.4 — CLI and error compatibility snapshots | OWNER RATIFIED 2027-01-01; FROZEN FOR 1.x | 12 leaf command paths (including `inspect` alias), option names/defaults, human/json choice/default, repeatable options, root help markers/version and representative JSON error/exit-code behavior tested. Exact argparse help formatting is intentionally not frozen. |
| P9.5 — Schema v1 freeze/migration contract | OWNER RATIFIED 2027-01-01; FROZEN FOR 1.x | 19 Draft 2020-12 resources, six output fixtures, three input examples, registry, strict unknown-field/unknown-v2 rejection tests and all 13 original 0.5.0 canonical schema digests are covered. No automatic migration framework is promised; unsupported schema majors fail closed. |
| P9.6 — Python metadata and platform contract | OWNER RATIFIED 2027-01-01; FROZEN FOR 1.x | `>=3.11,<3.16`, CPython-only classifiers, exact CPython 3.11–3.15 support; 25 mandatory combinations passed in run `53063261846`; Apple Silicon is optional. Lifecycle rechecked 2027-01-01; 3.16 remains pre-release/development and the 3.11 EOL watch item is recorded. |
| P9.7 — Security/protocol/standards and competitive review | FINAL PRE-RC REVIEW COMPLETE 2027-01-01 | `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md` section 14 records current Python, JSON Schema, KServe, runner/action, GHSA and hash-locked dependency evidence. No current pin update or source/schema change is required; CPython 3.11 EOL, the JSON Schema WG draft and Apple Silicon capacity remain watch items. Owner-accepted residual risks remain visible in the Threat Model. |
| P9.8 — Full major-release matrix and exact-tag gate | RELEASED 2027-01-01; EXACT-TAG GATE COMPLETE | Pre-publication exact-tag CI run `53068056626`: 25/25 required configurations + 3/3 baseline jobs PASS (28 SUCCESS, optional Apple Silicon SKIPPED). Publisher run `53068863454`: 27/27 jobs SUCCESS, including the repeated 25-config matrix, build/security/package checks and OIDC upload. GitHub Release `v1.0.0` and PyPI `inferseal==1.0.0` are live; wheel/sdist SHA-256 and both PEP 740 attestations are verified (see `../PUBLISHING.md`). |

**Phase 9 implementation, public-contract freeze and 1.0.0 release:** COMPLETE. The six stable 1.x contract decisions were ratified by the owner; the final Pre-RC compatibility/advisory review is complete; the exact `v1.0.0` tag passed the full publisher gate (27/27 SUCCESS, including all 25 mandatory platform/interpreter jobs); PyPI OIDC publication succeeded; both published files and attestations were independently verified. The GitHub Release and PyPI package are public. Apple Silicon remains temporarily optional/non-blocking under ADR-0020; documented threat-model residual risks remain visible and accepted for the current release scope.


## 8. Owner ratification record — approved 2027-01-01

The owner explicitly approved all six decisions below on 2027-01-01. This approval freezes the candidate compatibility promise for the `1.x` line. The public guarantee takes effect when the first `1.0.x` release is published. This approval is separate from the owner's acceptance of the documented threat-model residual risks and the temporary Apple Silicon infrastructure exception.

1. **Python import and exception surface.** Freeze 16 names in `inferseal.__all__` and 53 names in `inferseal.public_api.__all__`; retain 22 application-function signatures and return annotations. `InferSealError` is the catch-all public exception; `HttpStatusError` and `UnsupportedCapabilityError` are the only specialized exception exports. Other concrete exception subclasses remain internal. No `InferSeal.from_config()` client facade is promised.
2. **Data-class and return-value semantics.** Keep all 23 exported dataclasses frozen at attribute level. `GateReport` mapping fields and `ReplayCapsule.manifest` receive defensive root-level copies and read-only mapping proxies, but nested mappings/lists are not recursively frozen; callers must treat nested values as read-only. Six mapping/open-value dataclasses are explicitly unhashable. `build_contract_draft`, `export_capsule` and `verify_gate_receipt` return detached mutable JSON dictionaries rather than wrapper dataclasses.
3. **CLI contract.** Freeze the 12 leaf command paths and `inspect` as an alias of `discover`; both use the same options, including `--contract-out`. Every leaf defaults to human output and accepts `--format json`. Preserve exit codes 0–5 and the `inferseal.cli-error.v1` JSON error envelope. Promise command/options/default/alias semantics, not byte-identical argparse help whitespace or layout.
4. **JSON/JSONL contract.** Freeze all 19 Draft 2020-12 schema IDs and v1 field semantics. The original 13 resources shipped in 0.5.0 remain content-identical; six result schemas become packaged resources in 1.0. Do not promise an automatic migration framework. Readers fail closed on unknown schema majors; future breaking/forward-incompatible formats require explicit v2 identifiers, readers/writers and migration guidance.
5. **Runtime and behavioral guarantees.** Freeze CPython 3.11–3.15 (`Requires-Python >=3.11,<3.16`), zero runtime dependencies, KServe V2 HTTP/JSON REST scope, GET-only discovery, explicit sequential POST with no automatic retries, offline receipt/capsule verification, verified TLS for remote targets, bounded parsing/network phases, and no model artifact execution.
6. **Platform gate.** Keep the five mandatory OS/architecture pairs across CPython 3.11–3.15 (25 configurations). Per the already accepted temporary ADR-0020 policy, Apple Silicon remains an opt-in manual, non-blocking lane until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization and our full five-version native ARM64 validation passes; no isolated run or runner-label availability is sufficient.

**Ratification and release record:** the owner approved all six points on 2027-01-01. P9.2–P9.6 and the API/CLI/schema specifications record `FROZEN FOR 1.x`; this contract became effective with the published `1.0.0` release on 2027-01-01. The final pre-RC review is documented in `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`, section 14; the release and exact-tag publisher result are recorded in section 15. The exact `v1.0.0` tag passed publisher run `53068863454` (27/27 SUCCESS), followed by successful PyPI publication and independent wheel/sdist and PEP 740 verification. The Apple Silicon exception remains active until the explicit GitHub confirmation and full native ARM validation requirements in ADR-0020 are fulfilled; after that, changing the mandatory gate requires a separate reviewed policy PR.


## 9. Phase 10 additive 1.x development — N-way Runtime Parity Matrix

- Status: implementation and full local acceptance complete on the 1.x development line; hosted PR validation is pending. This section does not alter the published `v1.0.0` contract or artifacts.
- Additive Python surface on main: `compare_capsule_matrix` plus `ParityTargetReport`, `ParityCaseComparison`, `ParityPairReport` and `ParityMatrixReport` (58 aggregate exports versus the 53 shipped in 1.0.0).
- Additive CLI command: `inferseal parity` with `--capsule`, repeatable `--target NAME=PATH`, `--report` and `--format`. It is not part of the published 1.0.0 wheel.
- Additive data resource: `inferseal.parity-matrix-report.v1` (20th schema in the development source tree; 1.0.0 still ships the original 19). The original 19 schema resources and all 1.0.0 command/API behavior remain unchanged.
- Core invariants: fully verify capsule offline; discover and capsule-contract-preflight every endpoint, validate every input/expected-output tensor, then re-fetch and verify every eligible endpoint contract fingerprint before any POST; this is a best-effort freshness check, not an atomic deployment lock; 2–8 endpoints; one POST per endpoint/case in deterministic order; derive all unordered pair comparisons from a single set of responses; left-anchored relative tolerance; sequential/no-retry/no-concurrency; no raw tensor values or credentials in reports; max 2,000 requests and 10,000 pair-case records.
- Local acceptance: 314 passed / 449 subtests; 20 strict schemas / 7 output fixtures; strict quality/security; both hash-locked audits report no known vulnerabilities; development wheel clean-installed with 58 aggregate exports, 20 schemas and zero runtime dependencies. Hosted PR checks remain pending. It is not eligible for PyPI publication merely by merging; release timing follows the existing fifth-patch / major-release policy.
