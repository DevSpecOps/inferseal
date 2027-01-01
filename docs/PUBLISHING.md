# Publishing InferSeal to PyPI

InferSeal uses PyPI Trusted Publishing (GitHub Actions OIDC). No PyPI API token is stored in GitHub Secrets.

## Trusted Publisher configuration

The publisher identity was exercised successfully during the first upload and now applies to the created PyPI project. Its exact values are:

| Field | Value |
|---|---|
| Owner | `DevSpecOps` |
| Repository | `inferseal` |
| Workflow filename | `publish.yml` |
| GitHub Environment | `pypi` |

The workflow path in the repository is `.github/workflows/publish.yml`; PyPI's workflow field is the filename `publish.yml`.

## Release cadence and eligible tags

InferSeal uses three narrowly defined public release channels:

| Channel | Eligible tag pattern | Required validation |
|---|---|---|
| First public release | Exact tag `v0.5.0` only | Complete test suite on Linux x86_64 / CPython 3.11, static quality and security checks, wheel/sdist build, metadata validation, Twine and clean wheel installation. The full OS/CPU matrix is not required. |
| Fifth-patch milestone | `vX.Y.5`, `vX.Y.10`, `vX.Y.15`, ... with X >= 1 and a positive patch multiple of five | Same complete single-platform regression, quality/security and packaging gate. The full OS/CPU matrix is not required. |
| Major release | `vX.0.0` where X >= 1 | 25 mandatory OS/CPU/Python configurations, plus static quality/security and packaging gates. Apple Silicon is temporarily optional/non-blocking. |

Examples accepted by the publisher include `v0.5.0`, `v1.0.5`, `v1.2.10` and `v2.0.0`. No other `0.x` tag is eligible, including `v0.1.5`, `v0.5.1` and `v0.5.5`. Tags such as `v1.0.1`, `v1.2.0`, `v1.2.4`, `v1.0.5rc1` and other non-milestone versions are rejected. Only stable semantic versions are published.

Intermediate patch milestones are intentional user-facing deliveries, not disposable development tags. This cadence preserves an Agile feedback loop while keeping the complete cross-platform gate at major compatibility boundaries.

## CI tiers

### Every pull request

The standard PR gate runs on Linux x86_64 / CPython 3.11 and includes the complete pytest suite, Ruff lint/format, strict mypy, Bandit, compileall, wheel/sdist build, distribution metadata validation, Twine and clean-install checks. It is not the full cross-platform matrix.

### First public release (`0.5.0`) and subsequent fifth-patch milestones

The first public release is permitted only for the exact tag `v0.5.0`. The release workflow repeats the complete pytest suite on Linux x86_64 / CPython 3.11, runs static/security checks and verifies the built artifacts before publishing. It does not run the full OS/CPU/Python matrix. The exception is not a blanket permission for other `0.x` versions.

After the first public release, fifth-patch milestones use `X >= 1` and a positive patch multiple of five. They use the same complete single-platform gate and do not run the full OS/CPU/Python matrix.

Apple Silicon testing is optional for this channel. To request it, manually dispatch `.github/workflows/ci.yml` against the milestone tag with `run_apple_silicon_optional=true` and `run_full_gate=false`. The Apple Silicon job is informational/non-blocking and does not delay or prevent a milestone publication.

### Major releases (`X.0.0`)

The `major-release` label on the release PR triggers the full matrix. The publish workflow repeats the matrix against the exact release tag and will not publish unless every combination passes:

| Platform | Architecture | GitHub-hosted runner |
|---|---|---|
| Linux | x86_64 | `ubuntu-24.04` |
| Linux | ARM64 | `ubuntu-24.04-arm` |
| Windows | x86_64 | `windows-2025` |
| Windows | ARM64 | `windows-11-arm` |
| macOS | Intel x86_64 | `macos-26-intel` |

The five mandatory platform/architecture combinations are tested on CPython 3.11, 3.12, 3.13, 3.14 and 3.15 (25 release-blocking configurations). Apple Silicon ARM64 (`macos-26`) remains a separate manually dispatched best-effort lane that tests all five Python versions sequentially on one native M1 runner. Under the current owner-approved exception, this lane is non-blocking for merge and PyPI publication: it may be unavailable, queued or fail without blocking the release. Its status must still be reported honestly as PASS, FAIL, CANCELLED, QUEUED or NOT RUN; it must never be represented as a successful mandatory configuration. The owner-approved temporary exception dated 2027-01-01 remains active until GitHub explicitly confirms that hosted macOS ARM64 runner capacity/scheduling has normalized and all five Python versions pass in a manual native ARM64 run. A runner label or isolated successful job is not sufficient. See ADR-0020 for accepted confirmation sources and evidence requirements.

The mandatory runner labels are pinned to explicit OS/architecture variants rather than `*-latest` aliases. Apple Silicon uses `macos-26` only when the optional lane is manually dispatched. Review GitHub's current [hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) before a major release because runner availability and labels can change.

## Release procedure

1. Complete implementation and review the release notes, public API/schema changes, upstream protocol compatibility, security findings and migration notes. For a major release, refresh the forward-compatibility/advisory evidence immediately before tagging; preserve any accepted residual risks explicitly.
2. For a fifth-patch milestone, confirm the patch number is a positive multiple of five. For a major release, use `X.0.0` and add the `major-release` label to its implementation PR.
3. Ensure `[project].version` in `pyproject.toml` exactly matches the planned tag without its leading `v`.
4. Ensure `[project].name = "inferseal"`, `dependencies = []`, and that `requires-python` exactly matches the tested release support range. For `1.0.0` this is `>=3.11,<3.16`; recheck the supported interpreter list before each major release.
5. Confirm the appropriate release-channel gates have passed. Do not waive failures in required jobs. Apple Silicon is optional and non-blocking for every release channel under the temporary infrastructure exception; no publish job may depend on its result.
6. Create and publish a non-prerelease GitHub Release with the eligible tag. The `published` event triggers `publish.yml`; the tag-scoped workflow repeats metadata, dependency, static/security and packaging checks and, for a major release, runs all 25 mandatory configurations. The OIDC publish job is gated on successful results.
7. Review the exact-tag `Publish to PyPI` Actions run. Its OIDC publish job starts only after the Linux build/quality/package gate and, for major releases, all 25 mandatory parallel matrix jobs have succeeded. It must not depend on Apple Silicon.
8. Verify the uploaded files, metadata and PEP 740 attestations on PyPI after publication; independently install the published version in a clean environment.

Do not create a release tag merely to test Trusted Publishing. The exact `v0.5.0` first-public release is complete and immutable. No other `0.x` tag is eligible. Future major release `1.0.0` remains subject to the 25-configuration mandatory cross-platform gate; Apple Silicon is temporarily non-blocking under the owner-approved infrastructure exception.

## First public release record — 2026-12-31

The first public release completed successfully through the exact `v0.5.0` tag and GitHub Release.

- GitHub Release: https://github.com/DevSpecOps/inferseal/releases/tag/v0.5.0
- Merge/tag commit: `d64c9b8839495787180a5712b3d6cb879ab5cea2`
- Publish workflow: https://github.com/DevSpecOps/inferseal/actions/runs/52996464535 (all applicable jobs successful)
- PyPI package: https://pypi.org/project/inferseal/0.5.0/
- Wheel: `inferseal-0.5.0-py3-none-any.whl`, SHA-256 `90f8442963482a20978704c11ceb92400c57aea6159a7a0a0128654d86ae3a9e`
- Source distribution: `inferseal-0.5.0.tar.gz`, SHA-256 `17d5aaef6231c3d104aecbed503d679e61758b88a3e100fb77c5c8977c8212fb`
- PyPI Integrity API identifies publisher `GitHub`, repository `DevSpecOps/inferseal`, workflow `publish.yml`, environment `pypi`; one transparency entry is present for each distribution.
- The PyPI publish attestation for both files was cryptographically verified using `pypi-attestations verify pypi --repository https://github.com/DevSpecOps/inferseal`.
- A fresh virtual environment installed `inferseal==0.5.0` from PyPI; CLI version, 13 packaged schemas, zero runtime dependencies and `pip check` were verified.

PyPI's [Integrity API](https://docs.pypi.org/api/integrity/) exposes per-file provenance. See also the official [attestation consumption guide](https://docs.pypi.org/attestations/consuming-attestations/).

## GitHub Environment

The GitHub Environment named exactly `pypi` is created in the repository. Its deployment branch policy is restricted to tags matching `v*`; branch deployments are not allowed. This was rechecked through the GitHub Environments API on 2027-01-01. The publish workflow is also limited to published, non-prerelease GitHub Releases and to the exact first-public, fifth-patch or major tag patterns above.
