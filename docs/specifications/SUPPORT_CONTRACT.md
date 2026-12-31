# InferSeal Runtime and Platform Support Contract

- Document ID: IG-SUPPORT-001
- Version: 0.1.0
- Status: 0.5.0 PUBLISHED; 1.0.0 CANDIDATE SUPPORT CONTRACT
- Reviewed: 2026-12-31

## Supported runtime

InferSeal targets CPython 3.11 and newer stable CPython versions that have passed the project's compatibility gate. The release support set declared for the published `0.5.0` is CPython 3.11, 3.12, 3.13, 3.14 and 3.15.

This statement does not promise compatibility with PyPy, alternative Python implementations, preview/nightly builds, or future CPython versions that have not completed compatibility review. Python 3.10 and older are outside support. The published `0.5.0` metadata uses `>=3.11`. For the `1.0.0` candidate branch, the package metadata is now bounded to the exact tested CPython minor set (`>=3.11,<3.16`). A newly supported CPython minor may be added only after lifecycle review and a complete matrix pass for that minor.

Python lifecycle matters for maintenance priority: CPython 3.11, 3.12 and 3.13 are in security-fix-only phases as of this review, while 3.14 and 3.15 are in bugfix phases. Their current published end dates are 2027-10, 2028-10, 2029-10, 2030-10 and 2031-10 respectively. Reconfirm the official lifecycle before each major release because upstream dates and support states may change.

Official lifecycle: <https://devguide.python.org/versions/>.

## Supported operating-system and architecture combinations

The major-release matrix declares six combinations:

| Platform | Architecture | GitHub-hosted runner label | Python versions |
|---|---|---|---|
| Linux Ubuntu 24.04 | x86_64 | `ubuntu-24.04` | 3.11–3.15 |
| Linux Ubuntu 24.04 | ARM64 | `ubuntu-24.04-arm` | 3.11–3.15 |
| Windows Server 2025 | x86_64 | `windows-2025` | 3.11–3.15 |
| Windows 11 | ARM64 | `windows-11-arm` | 3.11–3.15 |
| macOS 26 | Intel x86_64 | `macos-26-intel` | 3.11–3.15 |
| macOS 26 | Apple Silicon ARM64 | `macos-26` | 3.11–3.15 |

This is 30 OS/architecture/interpreter configurations in the major-release gate: 25 parallel matrix jobs plus one serial native Apple Silicon job that tests all five supported Python minors. The matrix is declarative CI coverage; it must not be described as having passed until the corresponding workflow run has actually completed successfully.

GitHub-hosted runner label availability is checked against the official runner documentation before a major release. Public runner inventory and hardware are service-managed and can change. If a runner is unavailable, record the leg as unavailable/infrastructure-blocked and keep the release gate closed; never convert an unavailable leg into PASS or silently remove it.

Official runner inventory: <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>.

## Reproducible CI toolchain

The hosted workflows pin the first-party test/quality/build front-end tools to the versions exercised for this review: pytest 9.2.0, Ruff 0.17.8, mypy 2.5.0, Bandit 1.9.4, build 1.6.1, Twine 7.0.0, `jsonschema==4.26.0`, `pip-audit==2.10.1`, and the isolated setuptools backend 84.2.1. These are development/build tools, not runtime dependencies of the installed package. Upgrade them only in a dedicated compatibility/maintenance change with full local gates and PR CI green; do not allow an unreviewed `--upgrade` to change gate behavior between release runs.

## What runs on each release channel

- Every pull request runs the full regression suite on Linux x86_64 / CPython 3.11, plus static quality/security and distribution/clean-install checks.
- Fifth-patch milestones from `1.x` onward (`X.Y.5`, `X.Y.10`, ...) use the same mandatory single-platform full regression, quality/security and packaging gates. Apple Silicon may be manually dispatched as additional evidence but is optional/non-blocking for this release channel.
- Major releases (`X.0.0`) require every declared OS/architecture/interpreter matrix leg, including macOS Apple Silicon ARM64, against the exact release candidate/tag before publication.
- The first public release `0.5.0` was published through the narrowly scoped Phase 8 exception; no other `0.x` tag is eligible. From `1.x` onward, fifth-patch milestones use the single-platform gate and major releases require all 30 mandatory platform/interpreter configurations.

## Runtime and protocol boundaries

The runtime depends only on the Python Standard Library. It does not require Docker, Kubernetes, GPUs, an ML framework, a specific inference server implementation, or an external InferSeal service. The initial data-plane adapter is KServe / Open Inference Protocol V2 REST over JSON. gRPC, binary tensor extensions, 32-bit platforms and non-CPython runtimes are not part of this support contract.

HTTPS with certificate and hostname verification is required for non-loopback targets. Cleartext HTTP is restricted to literal loopback targets and cannot carry credentials. Inference POST requests are explicit, sequential in MVP and never automatically retried.

## Version pinning and model selection

A target that omits `model_version` delegates version selection to the serving implementation's default behavior. For reproducible release verification, operators SHOULD pin a model version in the target where the server exposes versioned models, freeze a contract lock, and retain the generated report/receipt. An unversioned target does not guarantee that the server will select the same model revision on a later run.

## Release review checklist

Before a major release, reconfirm:

1. CPython lifecycle status and the supported Python list.
2. All six runner labels and their availability.
3. All 30 major matrix legs completed successfully on the exact candidate/tag.
4. No unsupported interpreter/platform is implied by package metadata or docs.
5. Any infrastructure failure is distinguished from a code/test failure and blocks publication until resolved.

This document describes tested intent and release policy. It is not a vendor SLA for GitHub-hosted runner availability.
