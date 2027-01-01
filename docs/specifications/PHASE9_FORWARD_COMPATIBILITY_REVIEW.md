# InferSeal Phase 9 — Forward-Compatibility and Protocol Review

- Review date: 2027-01-01 (final Pre-RC refresh)
- Scope: final forward-compatibility, protocol, platform, CI/action and security-advisory review for the merged `1.0.0` release candidate (completed before the exact-tag publication recorded in section 15)
- Branch: `main` (`0eef4818ddf2b3bb25dc6adb26983f74221a2a9` candidate code; `3e8691aae5ab4e9e305ea8ad6d1ead030fd44887` owner-ratified documentation)
- Status: FINAL PRE-RC REVIEW COMPLETE; OWNER CONTRACT/RISK RATIFICATIONS RECORDED; 1.0.0 RELEASED 2027-01-01; EXACT-TAG PUBLISHER GATE 27/27 SUCCESS; PYPI ARTIFACTS AND PEP 740 ATTESTATIONS VERIFIED (SECTION 15)
- Baseline release: `0.5.0` (published)

## 1. Executive outcome

No blocking upstream protocol, JSON Schema, CPython lifecycle or currently pinned GitHub Action/dependency advisory was identified for the merged 1.0.0 release candidate in the final 2027-01-01 Pre-RC refresh. The tested CPython range `>=3.11,<3.16` matched the stable CPython 3.11–3.15 support set; 3.16 remained in alpha development. JSON Schema Draft 2020-12 remained the current published specification. The KServe/Open Inference Protocol V2 REST profile retained the implemented health, metadata and inference route families, with model-version path segments optional. The exact-tag mandatory major gate later passed 25/25 required configurations plus three baseline jobs, and the separate publisher workflow repeated all 25 configurations before OIDC upload (section 15). Three published action advisories were matched during the final scan, but every selected action pin was at or beyond its patched version. Fresh hash-mode audits of both locked Python tool sets reported no known vulnerabilities. The stable 1.0.0 release is now published; its file hashes and provenance attestations are independently verified in section 15.

One infrastructure lifecycle change is material: GitHub Actions no longer provides the Node 20 runtime as of 2026-09-23. The workflow's four JavaScript actions are already on currently released Node 24 versions, pinned by full immutable commit SHA. `actions/checkout`, `actions/setup-python`, `actions/upload-artifact` and `actions/download-artifact` action descriptors were inspected directly and each declares `runs.using: node24`. The PyPA publishing action remains pinned to v1.14.3 and is a composite/Docker action, not an inline Node action.

The repository has no runtime dependencies. Trivy 0.77.0 was run after excluding Git/build/sandbox-log directories: it returned no vulnerability, misconfiguration or secret results, but also found no language-specific dependency manifests and no IaC/config files. This is a scope limitation, not an external audit, dependency-lock audit or full IaC assessment.
The original Phase 9 build backend pin `setuptools==79.0.1` was caught by `pip-audit` with three advisories on 2026-12-31. It was replaced by `setuptools==84.2.1`; PyPI and GitHub release records confirm that 84.2.1 was published 2026-10-20. The universal dev/test lockfiles were regenerated with SHA-256 hashes, installed into clean virtual environments using `--require-hashes`, and audited in full dependency-resolution hash mode. The 73-package dev lock and 39-package matrix test lock both report no known vulnerabilities. Build commands use `--no-isolation` after the locked dev environment is installed, so the verified build backend is used directly.

## 2. CPython support lifecycle

The official Python Developer's Guide currently lists:

| CPython | Status on 2027-01-01 | Scheduled end of life |
|---|---|---|
| 3.11 | security-fix-only | 2027-10 |
| 3.12 | security-fix-only | 2028-10 |
| 3.13 | security-fix-only | 2029-10 |
| 3.14 | bugfix | 2030-10 |
| 3.15 | bugfix | 2031-10 |
| 3.16 | development branch (`main`), not a stable supported release yet | 2032-10 (scheduled) |

The 1.0 candidate uses `requires-python = ">=3.11,<3.16"` and the CPython-only Trove classifiers. This matches the explicitly tested minor set 3.11–3.15 and prevents the package index from implying support for an untested 3.16 release. CPython 3.11 is within its final security-only year at this review; retaining it is intentional for the current declared matrix, but its lifecycle must be reconsidered before its scheduled 2027-10 EOL and during 1.x maintenance. The published 0.5.0 metadata remains historically `>=3.11` and cannot be changed retroactively.

Source: https://devguide.python.org/versions/

## 3. GitHub-hosted runner inventory

The official GitHub-hosted runner reference currently lists the six labels used by the major matrix:

| Matrix pair | Exact runner label | Listed by GitHub on review date |
|---|---|---|
| Linux x86_64 | `ubuntu-24.04` | Yes |
| Linux ARM64 | `ubuntu-24.04-arm` | Yes |
| Windows x86_64 | `windows-2025` | Yes |
| Windows ARM64 | `windows-11-arm` | Yes |
| macOS Intel x86_64 | `macos-26-intel` | Yes |
| macOS Apple Silicon ARM64 | `macos-26` | Yes |

This section records the initial 2026-12-31 matrix inventory snapshot. The owner-approved policy effective 2027-01-01 requires five platforms × five CPython versions = 25 configurations for major release; Apple Silicon ARM64 is a separate manual, non-blocking lane pending normalization of test-machine infrastructure. The CI and publish workflows enforce the amended policy; see ADR-0020.

GitHub runner inventory: https://docs.github.com/en/actions/reference/runners/github-hosted-runners

## 4. GitHub Actions runtime and immutable action pins

GitHub announced that Node 20 was no longer available in Actions runners from 2026-09-23. The current workflow pins these release commits:

| Action | Release | Immutable commit SHA | Action runtime inspected |
|---|---|---|---|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` | Node 24 |
| `actions/setup-python` | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | Node 24 |
| `actions/upload-artifact` | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` | Node 24 |
| `actions/download-artifact` | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` | Node 24 |
| `pypa/gh-action-pypi-publish` | v1.14.3 | `7245906fb61fa33a13554f9d5fb856fe61758086` | Composite/Docker action |

The five selected versions were the latest stable releases returned by the corresponding GitHub Releases APIs on 2026-12-31. Their tag-to-commit mappings were checked using the GitHub API; workflow references remain full commit SHAs, not mutable version tags. The first four `action.yml` descriptors were inspected and declare `node24`. Node 24 action runtimes require Actions Runner 2.327.1 or later for self-hosted runners. This repository uses GitHub-hosted runners, whose image/runtime maintenance is managed by GitHub. If self-hosted runners are introduced later, their runner version and OS must be validated before adoption.

GitHub Node 20 migration: https://github.blog/changelog/2026-09-23-node-20-is-no-longer-available-in-github-actions/

Action release references:

- https://github.com/actions/checkout/releases/tag/v7.0.1
- https://github.com/actions/setup-python/releases/tag/v7.1.0
- https://github.com/actions/upload-artifact/releases/tag/v7.0.2
- https://github.com/actions/download-artifact/releases/tag/v8.0.2
- https://github.com/pypa/gh-action-pypi-publish/releases/tag/v1.14.3

## 5. Open Inference Protocol V2 / KServe REST

The current KServe documentation still describes the V2 protocol as a standardized health, metadata and inference interface. The implemented HTTP/REST route families remain:

- `GET /v2` server metadata
- `GET /v2/health/live` and `GET /v2/health/ready`
- `GET /v2/models/{model_name}[/versions/{model_version}]` model metadata
- `GET /v2/models/{model_name}[/versions/{model_version}]/ready` model readiness
- `POST /v2/models/{model_name}[/versions/{model_version}]/infer` inference

The version segment remains optional in the protocol prose. When omitted, the serving implementation may select a version according to its own policy or return an error. InferSeal's documented recommendation to pin `model_version` for repeatable release verification remains appropriate. The protocol also supports a gRPC interface, but InferSeal's current explicit scope remains HTTP/JSON REST only. No breaking route removal or newly required field was identified for this subset in the current prose/OpenAPI profile.

Sources:

- https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/
- https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md
- https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_rest.yaml

## 6. JSON Schema

The official JSON Schema specification page still identifies 2020-12 as the current specification and latest meta-schema. The Phase 9 candidate uses this dialect consistently for all 19 packaged resources. The repository validates all 19 meta-schemas, six output fixtures, two JSON input examples and the header/case records in one JSONL input example; real integration tests also validate application-generated reports, receipts, capsule manifests and CLI errors. `jsonschema==4.26.0` is a development/test-only tool and is not included in package runtime requirements.

Sources:

- https://json-schema.org/specification
- https://json-schema.org/overview/what-is-jsonschema

## 7. PyPI Trusted Publishing and PEP 740

The first public release `0.5.0` has successfully exercised the configured GitHub OIDC publisher. The pending publisher was converted into the active publisher on first use; the project now exists on PyPI. The current identity is repository `DevSpecOps/inferseal`, workflow `publish.yml`, environment `pypi`. Both release files carry PyPI publish attestations; the Integrity API identifies the publisher and transparency log, and `pypi-attestations verify pypi --repository https://github.com/DevSpecOps/inferseal` verified both files.

Important scope boundary: a PyPI publish attestation proves that a particular Trusted Publisher identity uploaded a specific digest. It does **not** by itself prove the source tree is safe, provide complete build provenance, attest every build step, or certify model correctness. No SLSA build provenance is claimed for the 0.5.0 release because the verified evidence here is the PyPI publish attestation.

The 1.0 publisher workflow continues to use job-scoped OIDC `id-token: write`, builds and validates artifacts in the unprivileged build job, and publishes only already-built artifacts in a separate `pypi` environment job. There is no PyPI API-token fallback.

Sources:

- https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
- https://docs.pypi.org/api/integrity/
- https://docs.pypi.org/attestations/consuming-attestations/
- https://docs.pypi.org/using-pypi/package-security/provenance/

## 8. Dependency/security scan boundary

InferSeal runtime dependencies remain empty. On 2026-12-31, Trivy 0.77.0 ran with vulnerability, misconfiguration and secret scanners after excluding `.git`, `.mycodex`, build and distribution directories. It exited successfully and produced zero result entries; the scanner logged zero language-specific dependency files and zero IaC/config files. The absence of Trivy-recognized dependency manifests is consistent with the zero-runtime-dependency invariant, but Trivy therefore does not provide a dependency vulnerability inventory from these files. The separate pip-compatible requirements locks are covered by `pip-audit`; no IaC misconfiguration inventory is available from this repository. This is not an external security audit, SAST completeness claim, penetration test or supply-chain certification.

The GitHub Actions release tags and their official release notes were checked at their selected versions. Their latest-release dates and commit SHAs are recorded above. A fresh advisory/deprecation scan remains a mandatory step immediately before RC freeze; this initial review must not be reused as a substitute for that final point-in-time check.

## 9. Findings and actions

| ID | Finding | Action | Status |
|---|---|---|---|
| P9-FC-01 | CPython 3.16 is not yet a stable release and is outside the tested matrix. | Keep 1.0 candidate bound `>=3.11,<3.16`; recheck at RC. | Implemented |
| P9-FC-02 | CPython 3.11 approaches end-of-life in 2027-10. | Keep it in the current matrix, schedule a lifecycle review before 1.0 RC and in future 1.x maintenance. | Accepted with review |
| P9-FC-03 | GitHub Actions no longer supplies Node 20 runtime. | Move four JavaScript actions to latest Node24 releases and pin commit SHAs. | Implemented |
| P9-FC-04 | All six declared GitHub-hosted runner labels remain listed by GitHub. | Five platforms (25 configurations) are mandatory; Apple Silicon remains a manual, non-blocking lane under ADR-0020. | Inventory confirmed; release policy amended 2027-01-01 |
| P9-FC-05 | KServe V2 route and optional model-version semantics remain applicable to the implemented REST subset. | No adapter change; retain version-pinning guidance and HTTP-only scope. | Confirmed |
| P9-FC-06 | JSON Schema 2020-12 remains current. | Keep 19 resources on this dialect and validate all against meta-schema. | Confirmed |
| P9-FC-07 | PyPI publish attestations verify upload identity but do not claim SLSA source-build provenance. | Document the assurance boundary; use OIDC-only publishing and verify both artifacts at every release. | Implemented |
| P9-FC-08 | No runtime dependency manifests or IaC files exist for Trivy to inventory. | Record the scan limitation; retain Bandit/Ruff/mypy/actionlint and add dependency manifests only if dependencies are introduced. | Accepted with scope limitation |
| P9-FC-09 | `setuptools==79.0.1` had three advisories in the original candidate build lock. | Upgrade to `84.2.1`; hash-lock both tool sets, audit all package graphs, and build with `--no-isolation`. | Implemented; audit clean |
| P9-FC-10 | Platform/Python combinations may select different test dependencies through environment markers. | Include `pip-audit` in the test lock and run it in every CI and exact-tag major configuration. | Implemented; mandatory 25-config run passed in `53063261846`; exact-tag replay remains pending |
| P9-FC-11 | Public action advisories affect older PyPI-publish and download-artifact releases. | Keep immutable pins at `pypa/gh-action-pypi-publish` v1.14.3 and `actions/download-artifact` v8.0.2; review advisory ranges before every major release. | Current pins are beyond patched floors; no update required on 2027-01-01 |
| P9-FC-12 | GitHub documents macOS high-demand start delays and a finite standard macOS concurrency ceiling. | Preserve ADR-0020's manual/non-blocking Apple Silicon policy until explicit GitHub normalization confirmation and full native five-version evidence. | Reconfirmed 2027-01-01; no qualifying normalization confirmation found |
| P9-FC-13 | JSON Schema WG Internet-Draft `draft-ietf-jsonschema-json-schema-04` is active but not an adoptable published standard. | Keep v1 on Draft 2020-12; recheck the draft's disposition before any schema-major transition. | Watch item only; no v1 change required |

## 10. Mandatory re-review before 1.0.0 RC

Immediately before RC freeze, re-run this review against current official sources and update every date/version above. In particular:

1. Confirm CPython lifecycle status, the next stable Python version and the exact `Requires-Python` bound/classifiers.
2. Reconfirm all six runner labels and any beta/deprecation/service retirement notices.
3. Query latest immutable action release SHAs and advisories for every action used by CI/publish; verify action runtime (Node version) and runner minimums.
4. Review the current KServe Open Inference Protocol REST text and OpenAPI YAML for changed routes, methods, field requirements, datatypes or version-selection rules.
5. Reconfirm JSON Schema dialect and schema-validator behavior; compare all 19 schemas with current field semantics.
6. Review PyPI Trusted Publisher/OIDC and PEP 740 requirements; verify the active publisher identity and independently verify both release files after publication.
7. Refresh vulnerability/advisory sources for all pinned development/build tools and the GitHub Actions supply chain.
8. Record findings, severity, code/docs fixes, regression tests and unresolved risks; any critical/high blocker must be closed or explicitly approved before freeze.

**At the 2026-12-31 opening-review snapshot, this was not the final RC review and the hosted major gate had not yet passed. The 2027-01-01 recheck and subsequent hosted PASS are recorded in section 11. Owner risk acceptance was completed on 2027-01-01 (sections 11–12); the exact-tag release gate remains outstanding.**


## 11. Pre-RC recheck — 2027-01-01

Review execution date: 2027-01-01 (Europe/Riga). This section is a fresh point-in-time recheck, not a claim that the release is approved or published.

### 11.1 CPython lifecycle and metadata

- The official Python Developer's Guide lists CPython 3.11–3.15 as supported; 3.16 remains the development branch (`main`), not a stable supported interpreter.
- CPython 3.11 is in security-fix-only support and is scheduled to reach end of life in 2027-10. The candidate's tested support set remains 3.11–3.15 and `Requires-Python >=3.11,<3.16`; no metadata change is justified for this candidate. The owner should schedule a 3.11 support decision before its upstream EOL and avoid implying support for 3.16 until the full matrix passes.
- The 3.16 schedule lists alpha 1–3 as actual events through 2026-12-15; alpha 4 is expected 2027-01-12. The candidate does not opt into an alpha/nightly runtime.

Sources: https://devguide.python.org/versions/ and https://peps.python.org/pep-0826/.

### 11.2 JSON Schema standards status

- The official JSON Schema specification page continues to identify 2020-12 as the current specification and latest meta-schema. All 19 packaged InferSeal schemas remain on that dialect; no migration is warranted.
- A new work item was found: `draft-ietf-jsonschema-json-schema-04`, an active JSON Schema Working Group Internet-Draft last updated 2026-10-13, with intended RFC status Proposed Standard and an expiry date of 2027-04-17. It is not yet a published RFC or the current JSON Schema meta-schema. This is a forward-compatibility watch item only; do not silently migrate the frozen v1 resource IDs or validator behavior to an in-progress draft.
- Recheck this draft's disposition and any successor before a future schema-major decision or the next major release.

Sources: https://json-schema.org/specification and https://datatracker.ietf.org/doc/draft-ietf-jsonschema-json-schema/.

### 11.3 KServe / Open Inference Protocol V2 REST

The current KServe V2 documentation still describes the same implemented HTTP/REST route families: server metadata, server liveness/readiness, model metadata, model readiness and inference. Model-version path segments remain optional. No incompatible route/method change or newly required field was identified for InferSeal's documented HTTP/JSON subset. gRPC, binary tensor transport and server-specific extensions remain outside the support contract.

Source: https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/.

### 11.4 GitHub Actions runners, action runtimes and immutable pins

- The current major-release workflow run `53037621584` completed successfully for all 25 parallel platform/interpreter jobs, the single native Apple Silicon job that sequentially exercised CPython 3.11–3.15, and all three baseline jobs. This supplies execution evidence for the 30 logical configurations; the separate optional Apple Silicon check was skipped by design and is not required.
- The five configured action releases were checked against the upstream latest-release APIs on 2027-01-01. The currently latest stable releases still match the exact immutable pins in CI and publish workflows: `actions/checkout` v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`), `actions/setup-python` v7.1.0 (`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`), `actions/upload-artifact` v7.0.2 (`cf430e030ddbb5b0abf93d22962f4752f3646cd9`), `actions/download-artifact` v8.0.2 (`9000827ccba6bdab643e8b6fd33ac0654aef8333`) and `pypa/gh-action-pypi-publish` v1.14.3 (`7245906fb61fa33a13554f9d5fb856fe61758086`). The workflow's four JavaScript actions use Node 24; setup-python documents runner minimum v2.327.1. GitHub-hosted runners manage that runtime.
- Security advisory GHSA-5xjx-3w67-w9x9 affects `pypa/gh-action-pypi-publish` versions up to 1.14.2 and is fixed in 1.14.3. The exact current pin is therefore patched. The older GHSA-vxmw-7h4f-hqxh affected versions below 1.13.0 and is also outside the selected version.
- The repository's Dependabot alerts API reports alerts are disabled. Therefore no claim is made that Dependabot reports zero findings; upstream action releases/advisories were checked directly instead.

Sources:

- https://github.com/actions/checkout/releases
- https://github.com/actions/setup-python/releases
- https://github.com/actions/upload-artifact/releases
- https://github.com/actions/download-artifact/releases
- https://github.com/pypa/gh-action-pypi-publish/releases
- https://github.com/advisories/GHSA-5xjx-3w67-w9x9
- https://github.com/advisories/GHSA-vxmw-7h4f-hqxh
- https://github.com/marketplace/actions/setup-python

### 11.5 Dependency and security-tool review

- Fresh hash-mode audits of `requirements-dev.lock` (73 locked package entries) and `requirements-test.lock` (39 locked package entries) both completed with `No known vulnerabilities found` using pip-audit 2.10.1.
- The latest hosted PR run's static/security job passed; its exact steps included Ruff lint/format, strict mypy, Bandit and both hash-locked pip-audit graphs. Each mandatory platform/interpreter configuration ran its test-lock audit before the full pytest suite; the earlier hosted run also ran the optional Apple Silicon lane successfully.
- Trivy's earlier scoped scan still has the recorded limitation: it found no language dependency manifests and no IaC/config targets. This does not constitute a full dependency or infrastructure inventory. No independent penetration test or external security audit has been performed.
- The PyPI OIDC publisher configuration and publish attestations remain as previously documented. The v1.14.3 action pin includes the upstream security fix and dependency hash-checking; no token fallback is permitted.

### 11.6 CI and merge-control observations

- At the opening-review snapshot, PR #12 was still open at commit `d5a83273e93eaf16db340def20580e8e8a4dc27e`. Its then-current status rollup had 29 successful jobs and one skipped optional job; it was subsequently merged as recorded in section 13.
- The repository currently has no branch rulesets or classic branch protection. The green checks are real execution evidence, but GitHub does not enforce them as a repository-level merge rule. Manual release discipline remains necessary; adding a required-check ruleset is a separate repository-administration hardening action and has not been applied in this review.

### 11.7 Recheck conclusion

No new blocking Python lifecycle, JSON Schema publication-status, KServe REST, GitHub-hosted runner, action-pin or locked-dependency finding required a code or schema change for the 1.0.0 release candidate at this pre-release review snapshot. The IETF JSON Schema draft and CPython 3.11's 2027-10 EOL are explicit watch items. The current supported Python range, v1 schema dialect, KServe HTTP/JSON scope and immutable action pins remain unchanged.

This paragraph records the state at the opening-review snapshot, before PR #12 merge and before the owner ratified the six public-contract decisions. The later owner confirmation, merged PR, hosted evidence and exact GitHub runner-normalization condition are recorded in section 13. This review is not an external audit and does not replace the exact-tag `v1.0.0` publication workflow.


## 12. Owner policy amendment — 2027-01-01

- The owner accepted the residual risks in `docs/security/THREAT_MODEL.md` as justified for the current 1.0.0 scope and operating constraints. The register remains published; acceptance is not risk elimination or an external audit.
- Apple Silicon ARM64 must not be a mandatory merge or release gate while test-machine infrastructure remains unstable. The major-release blocking matrix is five platform/architecture pairs × five CPython versions = 25 required configurations.
- The optional Apple Silicon lane remains available via manual `workflow_dispatch`, runs CPython 3.11–3.15 sequentially with hash-locked dependency audit and full pytest, and reports genuine PASS/FAIL outcomes without suppressing errors. It is not run automatically on PRs and is not included in the publish workflow's dependencies.
- Keep the temporary exception until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization and the full five-version native ARM64 manual lane passes. A deliberate reviewed ADR/workflow/validator/test/support-contract PR and fresh hosted evidence are required before reinstatement as mandatory.
- The workflow implementation and validator changes are part of PR #12 after commit `9d40ec8`; fresh hosted validation on the amended policy is still required.


## 13. Owner-ratified contract and GitHub runner re-entry policy — 2027-01-01

- PR #12 was merged to `main` at `0eef4818ddf2b3bb25dc6adb26983f74221a2a9`. The tested PR head tree matches the merged main tree. Hosted run `53063261846` passed all 25 required platform/interpreter configurations and all three baseline jobs; the optional Apple Silicon lane was skipped by policy.
- The owner explicitly ratified the six public-contract decisions in `V1_COMPATIBILITY_AND_FREEZE_PLAN.md` on 2027-01-01. API, CLI and schema specifications state `FROZEN FOR 1.x`; the guarantee became effective with the first published `1.0.0` release.
- The owner separately accepted the documented Threat Model residual risks. This is not an independent security audit or a claim that the risks were eliminated.
- Apple Silicon ARM64 remains a manually dispatched, non-blocking lane. Its exception does not expire by date, runner-label availability or an isolated successful job.
- Re-entry condition: require an explicit GitHub Status incident/update resolving the relevant Actions hosted macOS/ARM64 machine capacity/scheduling issue, or a written GitHub Support response explicitly confirming resolution. A generic docs page or macOS runner GA announcement is insufficient. After GitHub confirmation, run CPython 3.11–3.15 sequentially on native `macos-26`, with each version passing the locked dependency audit and full pytest suite; record run URLs, queue/start times, actual runner/architecture and per-version outcomes. Only then propose restoring Apple Silicon as required through a separate reviewed owner-approved policy PR. No automatic reactivation.
- GitHub documents `macos-26` as the standard native ARM64 label and announced general availability on 2026-02-26, while also noting that high demand can delay macOS job startup. This establishes runner/image availability, not normalization of the scheduling/capacity condition experienced by InferSeal.
  - https://blog.github.com/changelog/2026-02-26-macos-26-is-now-generally-available-for-github-hosted-runners/
  - https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- At the time this owner-ratification snapshot was recorded, no `v1.0.0` tag, GitHub Release or PyPI publication had been created. The subsequent exact-tag gate and publication are recorded in section 15.


## 14. Final Pre-RC refresh — 2027-01-01

This section supersedes earlier provisional status statements. It records a fresh check against official sources and the merged `main` candidate on 2027-01-01 (Europe/Riga). Historical sections above preserve the opening review and the sequence of policy/owner decisions. This is a readiness review, not a release authorization.

### 14.1 CPython lifecycle and candidate metadata

- The Python Developer's Guide currently lists CPython 3.11, 3.12 and 3.13 in security-fix-only support, and 3.14 and 3.15 in bugfix support. CPython 3.11 is scheduled to reach end of life in 2027-10; 3.12 in 2028-10; 3.13 in 2029-10; 3.14 in 2030-10; and 3.15 in 2031-10.
- Python 3.16 remains the development branch. PEP 826 records alpha 1–3 as actual releases, with alpha 4 scheduled for 2027-01-12 and final release scheduled for 2027-10-05. It is not a stable interpreter on this review date.
- `pyproject.toml` still declares `Requires-Python >=3.11,<3.16`, CPython-only classifiers for 3.11–3.15, and no runtime dependencies. The declared range exactly matches the tested candidate matrix; widening to 3.16 is not justified. No metadata or runtime change is required.
- Watch item: the owner should review the 3.11 support floor before its 2027-10 EOL, and future release automation must not add 3.16 based on alpha availability alone.

Sources: <https://devguide.python.org/versions/>; <https://peps.python.org/pep-0826/>.

### 14.2 JSON Schema dialect and draft watch

- The JSON Schema project continues to identify 2020-12 as the current specification and latest meta-schema. The candidate's 19 packaged resources remain on Draft 2020-12, and the 13 schemas published in 0.5.0 remain content-identical.
- IETF `draft-ietf-jsonschema-json-schema-04` remains an active JSON Schema Working Group Internet-Draft, not a published RFC. Its text explicitly describes itself as a draft not yet ready for implementers to adopt in place of widely implemented JSON Schema versions; it expires 2027-04-17.
- Decision: preserve the owner-ratified v1 schema IDs, field semantics and validator behavior. Do not migrate the 1.x schema contract to an in-progress draft. Recheck the draft's publication/disposition and any successor before a future schema-major decision.

Sources: <https://json-schema.org/specification>; <https://datatracker.ietf.org/doc/draft-ietf-jsonschema-json-schema/>.

### 14.3 KServe / Open Inference Protocol V2 REST

- The current KServe V2 guide still lists the six core HTTP/REST operation families: server metadata, server liveness, server readiness, model metadata, model readiness and inference. Model-version path segments remain optional. Inference remains an explicit `POST`; the metadata and health operations remain `GET`.
- The Open Inference Protocol repository's current `main` revision was checked through the GitHub API and resolves to `d49cc23f89d709d87b210ef9449e273ae243984e` (committer date 2025-05-12). The current KServe guide still presents the same route patterns. No route removal or newly required field affecting InferSeal's documented HTTP/JSON profile was identified.
- The protocol guide identifies an extension mechanism as part of the wider V2 protocol. InferSeal remains a constrained client/verification profile, not a claim that it implements every optional server extension, gRPC or binary tensor transport. Extension identifiers are treated only as descriptive, untrusted metadata; no extension is executed or dynamically loaded.
- Existing documented compatibility rules remain: HTTP status is authoritative for health probes; supported empty health bodies remain accepted; server-readiness JSON recognizes the documented `ready` and historical `live` spellings and rejects disagreement; model-version pinning remains recommended for repeatability. No source/schema change is required.

Sources: <https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/>; <https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md>; <https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_rest.yaml>.

### 14.4 GitHub-hosted runners and GitHub Actions pins

The current GitHub-hosted runner reference continues to list the required labels used by the 25-configuration major gate: `ubuntu-24.04`, `ubuntu-24.04-arm`, `windows-2025`, `windows-11-arm` and `macos-26-intel`. It lists `macos-26` as the standard native ARM64 label. The macOS 26 runner image is available; availability is not proof that the capacity/scheduling condition observed by this project has normalized.

GitHub's runner documentation says macOS jobs can take longer to start during high demand. Its current Actions limits page lists a maximum of five concurrent standard macOS jobs for Free, Pro and Team plans (50 for Enterprise), shared across standard and larger hosted macOS runners. This is a documented platform limit, not a finding about the root cause of any particular historical queue delay. No official GitHub Status/Support statement explicitly confirming normalization of the relevant hosted ARM64 capacity/scheduling issue was found in this review. Therefore the owner-approved ADR-0020 exception remains active: 25 required configurations; Apple Silicon manual/non-blocking; explicit GitHub confirmation + full five-version native ARM64 pass + a separate reviewed owner-approved policy PR before re-entry.

The GitHub REST `releases/latest` API was checked for every action in the workflows. The exact pins below still match the latest stable releases returned on 2027-01-01, and their tag-to-commit mappings are immutable full SHAs in the workflows:

| Action | Current latest release and pinned version | Immutable SHA prefix | Runtime / type |
|---|---|---|---|
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5` | Node 24 |
| `actions/setup-python` | `v7.1.0` | `6d4fd22b2046` | Node 24 |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddb` | Node 24 |
| `actions/download-artifact` | `v8.0.2` | `9000827ccba6` | Node 24 |
| `pypa/gh-action-pypi-publish` | `v1.14.3` | `7245906fb61f` | Composite/Docker action |

The four JavaScript action descriptors were fetched at their pinned release tags and each declares `runs.using: node24`. `setup-python` documents minimum Actions Runner version 2.327.1; this repository uses GitHub-hosted runners, whose runner runtime is managed by GitHub.

Sources: <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>; <https://docs.github.com/en/actions/reference/limits>; <https://github.com/actions/checkout/releases>; <https://github.com/actions/setup-python/releases>; <https://github.com/actions/upload-artifact/releases>; <https://github.com/actions/download-artifact/releases>; <https://github.com/pypa/gh-action-pypi-publish/releases>; <https://github.com/marketplace/actions/setup-python>.

### 14.5 GitHub Actions advisory review

The GitHub Advisory Database was queried for the five pinned action packages. Three matching advisories were returned; all current pins are beyond the published patched versions:

| Advisory | Severity | Affected range | Patched floor | Repository pin | Disposition |
|---|---|---|---|---|---|
| GHSA-5xjx-3w67-w9x9 | Critical | `pypa/gh-action-pypi-publish <=1.14.2` | `1.14.3` | `1.14.3` | Fixed by current pin |
| GHSA-vxmw-7h4f-hqxh | Low | `pypa/gh-action-pypi-publish <1.13.0` | `1.13.0` | `1.14.3` | Fixed by current pin |
| GHSA-cxww-7g56-2vh6 | High | `actions/download-artifact >=4.0.0,<4.1.3` | `4.1.3` | `8.0.2` | Fixed by current pin |

No matching advisory was returned for the selected `actions/checkout`, `actions/setup-python` or `actions/upload-artifact` packages. The current publisher action release notes explicitly call out the critical CA-trust-store fix and hash-checking of its runtime dependency tree. No action pin change is indicated by this advisory snapshot. The advisories must be checked again against the exact release workflow immediately before a future publication.

The repository's Dependabot alerts remain disabled; this review does not claim that Dependabot reports zero alerts. The advisory review above was performed directly against the public GitHub Advisory Database.

Sources: <https://github.com/advisories/GHSA-5xjx-3w67-w9x9>; <https://github.com/advisories/GHSA-vxmw-7h4f-hqxh>; <https://github.com/advisories/GHSA-cxww-7g56-2vh6>; <https://github.com/pypa/gh-action-pypi-publish/releases>.

### 14.6 Python build/test toolchain security

- Fresh `pip-audit 2.10.1` runs on 2027-01-01 used both complete hash-locked files and the `--require-hashes` flag: `requirements-dev.lock` and `requirements-test.lock` both returned `No known vulnerabilities found`. These are clean advisory results for the resolved locked packages at scan time, not a guarantee about future advisories.
- The dev lock contains the pinned build backend `setuptools==84.2.1`, `build==1.6.1` and `twine==7.0.0`; test/runtime-related tools remain development-only. Package runtime metadata continues to contain zero `Requires-Dist` entries.
- Trivy's previous scoped repository scan limitation remains: it found no language dependency manifests and no IaC/config targets to inventory. No independent penetration test or external security audit has been performed. These limitations are not represented as a clean external audit.

### 14.7 Trusted Publishing, workflow controls and pre-release candidate evidence

- PyPI's current documentation continues to describe Trusted Publishing as OIDC exchange of short-lived identity tokens and documents PEP 740 attestations. The publisher workflow keeps `id-token: write` scoped only to the `publish` job, uses the `pypi` environment, downloads already built artifacts, and has no long-lived PyPI API-token fallback. The selected `pypa/gh-action-pypi-publish` v1.14.3 release exposes PEP 740 attestations enabled by default.
- The release candidate at this review snapshot was `1.0.0`, CPython `>=3.11,<3.16`, zero runtime dependencies and 19 packaged Draft 2020-12 schema resources. The final package publication and artifact evidence are in section 15.
- PR #12's tested candidate tree is merged at `0eef4818ddf2b3bb25dc6adb26983f74221a2a9`. Hosted run `53063261846` passed 25/25 mandatory platform/interpreter jobs and 3/3 baseline jobs; the Apple Silicon manual lane was skipped under the approved policy.
- PR #13's owner-ratified contract documentation is merged at `3e8691aae5ab4e9e305ea8ad6d1ead030fd44887`. Hosted docs PR run `53065021398` passed all three baseline jobs; the major matrix and manual Apple Silicon job were skipped by design for that docs-only PR.
- Repository administration remains a documented limitation: no repository rulesets were configured when checked, and Dependabot alerts were disabled. Secret scanning was enabled. Passing CI is execution evidence, not proof that GitHub repository rules enforce required checks; the release must continue to follow the manual merge/tag discipline.
- At the final Pre-RC review snapshot, no `v1.0.0` tag or release had yet been created and `publish.yml` had not run. The later exact-tag matrix, OIDC publication and independent PyPI verification are recorded in section 15.

Sources: <https://docs.pypi.org/trusted-publishers/>; <https://docs.pypi.org/attestations/>.

### 14.8 Final Pre-RC disposition

**Pre-RC compatibility and security-advisory review: COMPLETE as of 2027-01-01.** No new code, schema, runtime metadata or action pin change is required by the findings above. The following watch items remain visible: CPython 3.11 EOL in 2027-10; IETF JSON Schema draft disposition/expiry on 2027-04-17; and the temporary GitHub-hosted macOS ARM64 capacity exception under ADR-0020.

**Release readiness at the Pre-RC review snapshot: OPEN.** At that point, the exact-tag workflow and publication had not yet run. The subsequent release completion is recorded in section 15; this historical snapshot does not replace the exact-tag evidence.


## 15. Exact-tag release and PyPI publication confirmation — 2027-01-01

This section records the completed release after the Pre-RC review in section 14. The owner explicitly authorized the release; the annotated tag was not rewritten or moved.

### 15.1 Tag and GitHub Release

- Annotated tag: `v1.0.0`; tag object `951ee8933cbd3bd0a85f70d3f1a3d53a43a671fa`.
- Peeled commit: `a22b15ddc9f68e959acd3220cf26f2d2d884bbc6` (the final `main` release commit).
- Non-prerelease GitHub Release published at `2027-01-01T01:24:49Z`: <https://github.com/DevSpecOps/inferseal/releases/tag/v1.0.0>.

### 15.2 Exact-tag CI and publisher gate

- Pre-publication manual full CI on the exact tag: run `53068056626`, <https://github.com/DevSpecOps/inferseal/actions/runs/53068056626>. Conclusion `success`: 25/25 mandatory major-release matrix configurations and all three baseline jobs passed; rollup 28 SUCCESS / 1 optional Apple Silicon SKIPPED / 0 failures / 0 pending. The optional Apple Silicon lane was not run and is not represented as a pass.
- Tag-triggered publisher workflow: run `53068863454`, <https://github.com/DevSpecOps/inferseal/actions/runs/53068863454>. Conclusion `success`; 27/27 jobs SUCCESS. The run independently completed the build/metadata/static/security/hash-locked audit/schema/package job, all 25 mandatory matrix configurations and the OIDC publish job. No Apple Silicon job is part of the publisher dependency graph.

### 15.3 PyPI artifacts and attestations

- PyPI project/version: <https://pypi.org/project/inferseal/1.0.0/>; `Requires-Python >=3.11,<3.16`; no `Requires-Dist` entries.
- Wheel `inferseal-1.0.0-py3-none-any.whl`: 104282 bytes; SHA-256 `567f6f93934ed5149f3730a03b50cfe2c8fe25494c936f39f3cd774a20542d4e`; uploaded `2027-01-01T01:31:39.680322Z`.
- Sdist `inferseal-1.0.0.tar.gz`: 128856 bytes; SHA-256 `28fe703746dfdcb62126094d1cd44a1df867a3db92113a2c02b20b2e528cc12e`; uploaded `2027-01-01T01:31:40.772547Z`.
- Both files were independently downloaded from PyPI and their hashes matched the PyPI JSON metadata.
- PEP 740 attestations were cryptographically verified using `pypi-attestations==0.0.32`; both `verify pypi --repository https://github.com/DevSpecOps/inferseal pypi:<filename>` operations returned `OK`. The certificate URI SAN identifies the exact `DevSpecOps/inferseal/.github/workflows/publish.yml@refs/tags/v1.0.0` workflow. Each attestation subject digest equals the hash of its published artifact.
- A clean environment installed `inferseal==1.0.0` from the official `https://pypi.org/simple` index. CLI output was `inferseal 1.0.0`; `pip check` passed; `Requires-Dist` was empty; PEP 561 marker and all 19 packaged JSON Schema resources were present.

### 15.4 Release closure

**Phase 9 release exit gate: COMPLETE as of 2027-01-01.** The owner-ratified 1.x contract, final Pre-RC review, exact-tag 25-configuration matrix, publisher build/security/package checks, OIDC PyPI publication, artifact hash verification, PEP 740 provenance verification and clean PyPI installation all passed. The stable 1.0.0 package is publicly available.

The Apple Silicon ARM64 exception remains a separate infrastructure policy and is not changed by this successful x86_64/ARM64 Linux/Windows plus Intel macOS gate. It remains manual/non-blocking until the explicit GitHub confirmation, native five-version run and separate owner-approved policy PR specified in ADR-0020 are completed.
