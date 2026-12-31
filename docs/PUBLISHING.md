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

## Release workflow

`.github/workflows/publish.yml` runs only after a GitHub Release is published. Prereleases are excluded. It performs two isolated jobs:

1. `build` checks the release tag against `pyproject.toml`, enforces distribution name `inferseal`, Python floor `>=3.11`, and an empty runtime dependency list; builds wheel and sdist; verifies package metadata and runs `twine check`; then uploads the built artifacts.
2. `publish` downloads only the artifacts produced by that workflow run and uses `pypa/gh-action-pypi-publish` with OIDC. Only this job receives `id-token: write` and uses the `pypi` environment.

All GitHub Actions are pinned to immutable commit SHAs. Update pins deliberately and review upstream release notes before changing them.

## Release procedure

1. Complete implementation, tests, cross-platform validation and release review.
2. Ensure `[project].version` in `pyproject.toml` exactly matches the planned tag without its leading `v`.
3. Ensure `[project].name = "inferseal"`, `requires-python = ">=3.11"`, and `dependencies = []`.
4. Create and publish a non-prerelease GitHub Release with a tag such as `v0.1.0`.
5. Review the `Publish to PyPI` Actions run. The build job must pass before the OIDC publish job can start.
6. Verify the uploaded files and metadata on PyPI after publication.

Do not create a release tag merely to test Trusted Publishing. The repository currently has no `pyproject.toml` or package source, so the build job is expected to reject a release until the implementation foundation and package metadata are added.

## GitHub Environment

The GitHub Environment named exactly `pypi` is created in the repository. Its deployment branch policy is restricted to tags matching `v*`; branch deployments are not allowed. The publish workflow is also limited to published, non-prerelease GitHub Releases.
