# Publishing InferSeal to PyPI

InferSeal uses PyPI Trusted Publishing (GitHub Actions OIDC). No PyPI API token is stored in GitHub Secrets.

## Trusted Publisher configuration

The pending publisher configured on PyPI must match these values exactly:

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
| Major release | `vX.0.0` where X >= 1 | Full mandatory OS/CPU/Python matrix, plus static quality/security and packaging gates. Apple Silicon is mandatory. |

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
| macOS | Apple Silicon ARM64 | `macos-26` |

Each platform/architecture combination is tested on CPython 3.11, 3.12, 3.13, 3.14 and 3.15 (30 matrix jobs). Infrastructure allocation failures, missing interpreters or unavailable runners are not passes; unresolved matrix legs block a major publication.

The runner labels are pinned to explicit OS/architecture variants rather than `*-latest` aliases. Review GitHub's current [hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) before a major release because runner availability and labels can change.

## Release procedure

1. Complete implementation and review the release notes, public API/schema changes, upstream protocol compatibility, security findings and migration notes.
2. For a fifth-patch milestone, confirm the patch number is a positive multiple of five. For a major release, use `X.0.0` and add the `major-release` label to its PR.
3. Ensure `[project].version` in `pyproject.toml` exactly matches the planned tag without its leading `v`.
4. Ensure `[project].name = "inferseal"`, `requires-python = ">=3.11"`, and `dependencies = []`.
5. Confirm the appropriate release-channel gates have passed. Do not waive failures in required jobs. Apple Silicon is optional and non-blocking for the first-public and fifth-patch channels; it is mandatory for major releases.
6. Create and publish a non-prerelease GitHub Release with the eligible tag. The publish workflow rejects tags outside the two supported patterns.
7. Review the `Publish to PyPI` Actions run. Its OIDC publish job starts only after the Linux build/quality/package gate and, for major releases, the entire mandatory matrix have succeeded.
8. Verify the uploaded files and metadata on PyPI after publication.

Do not create a release tag merely to test Trusted Publishing. The `0.5.0` candidate is publishable only as the exact first-public channel and only after its release PR is merged and all local/hosted gates pass. No other `0.x` tag is eligible. Major release `1.0.0` remains subject to full cross-platform closure.

## GitHub Environment

The GitHub Environment named exactly `pypi` is created in the repository. Its deployment branch policy is restricted to tags matching `v*`; branch deployments are not allowed. The publish workflow is also limited to published, non-prerelease GitHub Releases and to the exact first-public, fifth-patch or major tag patterns above.
