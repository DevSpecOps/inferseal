# InferSeal 0.5.0 Pre-RC Architecture, Protocol and Supply-Chain Review (Historical Snapshot)

- Review date: 2026-12-31
- Scope: first public release candidate `0.5.0`
- Branch: `feature/phase-8-first-public-release`
- Status: HISTORICAL REVIEW COMPLETE — 0.5.0 was subsequently published through OIDC; this document records the pre-publication snapshot and is superseded for 1.0.0 by `PHASE9_FORWARD_COMPATIBILITY_REVIEW.md`
- Review posture: current sources checked; no blanket claim of complete platform matrix or external security audit

## Executive findings

No blocking upstream protocol/schema change was found for the current MVP boundary. The Open Inference Protocol V2 REST profile still describes server liveness/readiness/metadata, model readiness/metadata and inference endpoints; model-version path segments remain optional and an omitted version delegates selection to server policy. JSON Schema 2020-12 remains the current specification. CPython 3.11–3.15 remain supported, but their lifecycle phases differ. All six explicitly configured runner labels remain listed by GitHub.

A material supply-chain update was identified: newer immutable releases exist for `actions/checkout`, `actions/setup-python`, `actions/upload-artifact` and `actions/download-artifact`. The workflows are updated to those exact reviewed release commits. The PyPI publisher action was already pinned to the current reviewed `v1.14.3` commit, which includes upstream security tightening and dependency hash-checking.

At the time of this pre-publication review, the PyPI `inferseal` JSON API returned HTTP 404 and the Trusted Publisher was pending. This was resolved after review: `0.5.0` was successfully published through GitHub OIDC, the project now exists on PyPI, and both publisher attestations were independently verified. See `PUBLISHING.md` for the post-publication proof.

## 1. Open Inference Protocol V2 / KServe REST

Reviewed current upstream protocol prose and OpenAPI profile:

- REST routes remain `/v2`, `/v2/health/live`, `/v2/health/ready`, `/v2/models/{model_name}[/versions/{model_version}]`, `/ready`, and `/infer` with the documented HTTP methods.
- Model version path segments remain optional. Without a selected version, version resolution is delegated to the serving implementation. InferSeal documentation correctly recommends pinning `model_version` for repeatable release verification.
- Explicit tensor values remain represented in JSON arrays; the upstream document permits natural nested arrays or flattened one-dimensional values. FP16/BF16 still lack a portable explicit JSON number representation and remain unsupported by the MVP payload profile.
- The current KServe site and historical prose have differing readiness JSON field spellings; the implementation's narrow `ready` / historical `live` acceptance and HTTP-status-first semantics remain documented. Empty health bodies remain supported for status-only implementations.
- No inference POST is made by discovery. Explicit golden testing/replay uses sequential POST requests with no automatic retry.

Finding: no breaking route or required-field change was identified for the implemented JSON REST subset. No code change to the protocol adapter is required by this review. The current support boundary remains HTTP/JSON only; gRPC, binary tensor transport and server-specific extensions remain out of scope.

Sources:

- https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md
- https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_rest.yaml
- https://github.com/kserve/website/blob/main/docs/concepts/architecture/data-plane/v2-protocol/v2-protocol.md

## 2. CPython lifecycle and support

The Python Developer's Guide reports the following lifecycle states as of this review:

| CPython | Status | Published end-of-life target |
|---|---|---|
| 3.11 | security-fix-only | 2027-10 |
| 3.12 | security-fix-only | 2028-10 |
| 3.13 | security-fix-only | 2029-10 |
| 3.14 | bugfix | 2030-10 |
| 3.15 | bugfix | 2031-10 |

The 3.11–3.15 range in `SUPPORT_CONTRACT.md` and the 30-job major matrix was consistent with the lifecycle at review time. The published `0.5.0` package intentionally retains `Requires-Python >=3.11`; Phase 9 now adds an upper bound to the `1.0.0` candidate (`>=3.11,<3.16`) so the metadata matches the tested interpreter set. The final bound and lifecycle were subsequently reconfirmed in the Phase 9 Pre-RC review (section 14), and the exact `v1.0.0` release matrix passed before publication (section 15).

Source: https://devguide.python.org/versions/

## 3. GitHub-hosted runner inventory and action runtimes

The current GitHub-hosted runner reference lists all six configured labels: `ubuntu-24.04`, `ubuntu-24.04-arm`, `windows-2025`, `windows-11-arm`, `macos-26-intel` and `macos-26`. Explicit versioned labels are retained instead of moving `*-latest` aliases. The full matrix remains 6 OS/architecture pairs × 5 CPython versions = 30 required jobs; Phase 7/8 single-platform checks do not claim those jobs have passed.

The current `setup-python` documentation requires runner version 2.327.1 or later for its Node 24-based action runtime. GitHub-hosted runners satisfy the hosted-action baseline used by current CI; the workflow already exercised the previous Node 24-based setup-python major successfully. Newer immutable releases selected for this review:

| Action | Reviewed release | Immutable commit SHA |
|---|---|---|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| `actions/upload-artifact` | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| `actions/download-artifact` | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |
| `pypa/gh-action-pypi-publish` | v1.14.3 | `7245906fb61fa33a13554f9d5fb856fe61758086` |

The first four actions were upgraded from their previous pinned majors. The PyPA publishing action was already at v1.14.3; its upstream release notes describe a fix for GHSA-5xjx-3w67-w9x9 and hash-checking of its action-runtime dependency tree. All action references remain immutable commit SHAs, not floating tags.

Sources:

- https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- https://github.com/actions/checkout/releases
- https://github.com/actions/setup-python/releases
- https://github.com/actions/upload-artifact/releases
- https://github.com/actions/download-artifact/releases
- https://github.com/pypa/gh-action-pypi-publish/releases

## 4. JSON Schema

The official JSON Schema specification page still identifies Draft 2020-12 as the current specification and latest meta-schema. InferSeal's schemas use the 2020-12 dialect. No draft migration is indicated. At the 0.5.0 release, 13 schemas were packaged and validated. Phase 9 adds six result-envelope schemas in the 1.0 candidate while retaining SHA-256 baselines for the original 13; see `SCHEMA_COMPATIBILITY.md`.

Source: https://json-schema.org/specification

## 5. PyPI Trusted Publishing / OIDC

The current PyPI documentation continues to recommend the PyPA publishing action, a GitHub environment such as `pypi`, and job-scoped `id-token: write`. The workflow follows this model: the publish job alone receives OIDC permission, downloads only the previously built distributions, and does not check out source or rebuild artifacts. No PyPI API token is stored in repository secrets.

PyPI explicitly warns that a pending publisher does not reserve a project name. The package JSON API returned 404 during this review, and the known publisher configuration is still the exact owner/repository/workflow/environment tuple: `DevSpecOps` / `inferseal` / `publish.yml` / `pypi`. Publication must stop on any OIDC subject/environment mismatch; do not switch to a long-lived API token as a workaround.

Sources:

- https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
- https://docs.pypi.org/trusted-publishers/using-a-publisher/

## 6. Dependency, security and build boundary

- Runtime remains Python Standard Library only; `dependencies = []` is a release invariant.
- Build backend and quality/test front-end tools are pinned to exact versions in project/workflow metadata. No unreviewed `pip --upgrade` path is used in CI or publication.
- Bandit, Trivy filesystem scan, Ruff, strict mypy, actionlint, compileall and the package build/clean-install checks remain mandatory local/release evidence. Trivy's earlier run reported no secret findings; it found no language dependency manifests or IaC/config targets to scan. That limitation is not represented as a dependency vulnerability audit or external penetration test.
- SHA-256 receipts and capsules provide integrity checks, not signatures or producer identity authentication. This boundary is unchanged.

## 7. Required release-channel behavior

The validator and release workflow must enforce these exact rules:

1. `v0.5.0` -> `first-public`; run the complete single-platform regression, static/security, build, metadata, Twine and clean-install gate. The 30-job matrix is skipped by policy.
2. Any other `0.x` tag -> rejected, including fifth-patch-looking tags.
3. `vX.0.0`, X >= 1 -> `major`; only publish after all 30 exact-tag matrix legs succeed.
4. From `1.x` onward, `vX.Y.Z` with Z > 0 and divisible by five -> `patch-milestone`; complete single-platform gate; full matrix skipped by policy.
5. All other stable versions and prereleases -> rejected.

Regression tests must prove the exact accepted/rejected tag table and the GitHub output channel. The workflow publish condition must fail closed if the build fails or the expected matrix result does not match the channel.

## 8. Review conclusion

No protocol, Python lifecycle, JSON Schema or PyPI OIDC issue blocked preparing `0.5.0`. The first-public channel, regression tests and current immutable CI action pins were implemented. The full local gate passed (250 tests, 108 subtests), hosted PR #11 baseline checks passed, and the release was successfully published through OIDC. This review still does not certify the 30-job matrix, third-party multi-server interoperability or an external security audit; those remain separate `1.0.0` gates.

## 9. Post-publication verification — 2026-12-31

- GitHub Release `v0.5.0` was published from merge commit `d64c9b8839495787180a5712b3d6cb879ab5cea2`.
- Publish workflow run `52996464535` completed successfully.
- PyPI JSON reports `inferseal==0.5.0`, `Requires-Python >=3.11`, no `Requires-Dist` entries, and both wheel and source distribution.
- PyPI Integrity API provenance for each file identifies the trusted publisher as GitHub repository `DevSpecOps/inferseal`, workflow `publish.yml`, environment `pypi`; both attestations have transparency log entries.
- `pypi-attestations verify pypi --repository https://github.com/DevSpecOps/inferseal` returned `OK` for the wheel and sdist.
- Fresh external pip install from `https://pypi.org/simple` succeeded; CLI version, 13 packaged schemas, zero runtime dependencies and `pip check` were verified.
- Artifact SHA-256 values are recorded in `docs/PUBLISHING.md`.
