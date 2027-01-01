# InferSeal Runtime and Platform Support Contract

- Document ID: IG-SUPPORT-001
- Version: 0.1.0
- Status: 1.0.0 PUBLISHED; STABLE 1.x SUPPORT CONTRACT
- Reviewed: 2027-01-01

## Supported runtime

InferSeal targets CPython 3.11 and newer stable CPython versions that have passed the project's compatibility gate. The release support set declared for the published `0.5.0` is CPython 3.11, 3.12, 3.13, 3.14 and 3.15.

This statement does not promise compatibility with PyPy, alternative Python implementations, preview/nightly builds, or future CPython versions that have not completed compatibility review. Python 3.10 and older are outside support. The published `0.5.0` metadata uses `>=3.11`; the published `1.0.0` metadata is bounded to the exact tested CPython minor set (`>=3.11,<3.16`). A newly supported CPython minor may be added only after lifecycle review and a complete matrix pass for that minor.

Python lifecycle matters for maintenance priority: CPython 3.11, 3.12 and 3.13 are in security-fix-only phases as of this review, while 3.14 and 3.15 are in bugfix phases. Their current published end dates are 2027-10, 2028-10, 2029-10, 2030-10 and 2031-10 respectively. Reconfirm the official lifecycle before each major release because upstream dates and support states may change.

Official lifecycle: <https://devguide.python.org/versions/>.

## Supported operating-system and architecture combinations

The **mandatory major-release matrix** declares five combinations:

| Platform | Architecture | GitHub-hosted runner label | Python versions | Gate status |
|---|---|---|---|---|
| Linux Ubuntu 24.04 | x86_64 | `ubuntu-24.04` | 3.11–3.15 | Required |
| Linux Ubuntu 24.04 | ARM64 | `ubuntu-24.04-arm` | 3.11–3.15 | Required |
| Windows Server 2025 | x86_64 | `windows-2025` | 3.11–3.15 | Required |
| Windows 11 | ARM64 | `windows-11-arm` | 3.11–3.15 | Required |
| macOS 26 | Intel x86_64 | `macos-26-intel` | 3.11–3.15 | Required |
| macOS 26 | Apple Silicon ARM64 | `macos-26` | 3.11–3.15 | Optional / non-blocking |

The release-blocking gate is 25 OS/architecture/interpreter configurations (five required platforms × five CPython minors). Apple Silicon remains an explicit compatibility target, but under the temporary owner-approved infrastructure exception dated 2027-01-01 it is exercised only through a manually dispatched, non-blocking lane. That lane sequentially installs, audits and tests CPython 3.11–3.15 on one native runner. Its absence, queue delay or failure does not block merge or release and must not be represented as a PASS. Keep this exception until GitHub explicitly confirms that hosted macOS ARM64 runner capacity/scheduling has normalized and the full five-version native ARM64 manual lane passes; see ADR-0020 for accepted confirmation sources and evidence requirements.

GitHub-hosted runner label availability is checked against official runner documentation before a major release. Public runner inventory and hardware are service-managed and can change. Failures or unavailable runners in the five required configurations block the release; optional Apple Silicon infrastructure failures do not.

Official runner inventory: <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>.

## Reproducible CI toolchain

The hosted workflows pin the first-party test/quality/build front-end tools to the versions exercised for this review: pytest 9.2.0, Ruff 0.17.8, mypy 2.5.0, Bandit 1.9.4, build 1.6.1, Twine 7.0.0, `jsonschema==4.26.0`, `pip-audit==2.10.1`, and the isolated setuptools backend 84.2.1. These are development/build tools, not runtime dependencies of the installed package. Upgrade them only in a dedicated compatibility/maintenance change with full local gates and PR CI green; do not allow an unreviewed `--upgrade` to change gate behavior between release runs.

## What runs on each release channel

- Every pull request runs the full regression suite on Linux x86_64 / CPython 3.11, plus static quality/security and distribution/clean-install checks.
- Fifth-patch milestones from `1.x` onward (`X.Y.5`, `X.Y.10`, ...) use the same mandatory single-platform full regression, quality/security and packaging gates. Apple Silicon may be manually dispatched as additional evidence but is optional/non-blocking for this release channel.
- Major releases (`X.0.0`) require the 25 mandatory Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64 configurations against the exact release tag. Apple Silicon is temporarily optional/non-blocking and does not participate in the publish dependency graph.
- The first public release `0.5.0` was published through the narrowly scoped Phase 8 exception; no other `0.x` tag is eligible. From `1.x` onward, fifth-patch milestones use the single-platform gate and major releases require 25 mandatory platform/interpreter configurations.

## Runtime and protocol boundaries

The base runtime has no mandatory third-party dependencies and uses the Python Standard Library only. It does not require Docker, Kubernetes, GPUs, an ML framework, a specific inference server implementation, or an external InferSeal service. The default data-plane adapter is KServe / Open Inference Protocol V2 REST over JSON. REST binary tensor transport is explicitly opt-in. KServe V2 gRPC is available only through the separate `inferseal[grpc]` optional extra; its platform support set is Linux x86_64/ARM64, Windows x86_64 and macOS Intel x86_64 for CPython 3.11–3.15. Windows ARM64 is not supported by this extra while upstream grpcio wheels/build support are unavailable. This optional limitation does not change the base 25-configuration matrix.

HTTPS with certificate and hostname verification is required for non-loopback targets. Cleartext HTTP is restricted to literal loopback targets and cannot carry credentials. Inference POST requests are explicit, sequential in MVP and never automatically retried.

## Version pinning and model selection

A target that omits `model_version` delegates version selection to the serving implementation's default behavior. For reproducible release verification, operators SHOULD pin a model version in the target where the server exposes versioned models, freeze a contract lock, and retain the generated report/receipt. An unversioned target does not guarantee that the server will select the same model revision on a later run.

## Release review checklist

Before a major release, reconfirm:

1. CPython lifecycle status and the supported Python list.
2. All five mandatory runner labels and their availability.
3. All 25 mandatory major matrix configurations completed successfully on the exact published `v1.0.0` tag; the publisher workflow independently repeated this matrix before OIDC upload.
4. No unsupported interpreter/platform is implied by package metadata or docs.
5. Any infrastructure failure in a mandatory configuration is distinguished from a code/test failure and blocks publication. Apple Silicon remains optional until GitHub explicitly confirms that hosted macOS ARM64 runner capacity/scheduling has normalized and the full five-version native ARM64 manual lane passes, as specified by ADR-0020.

This document describes tested intent and release policy. It is not a vendor SLA for GitHub-hosted runner availability.


## Optional detached-signature support (Phase 14)

The optional `inferseal[signing]` extra pins `cryptography==51.0.1`. Its supported hosted matrix is Linux x86_64/ARM64 and Windows x86_64/ARM64 for CPython 3.11–3.15 (20 configurations). macOS ARM64 is checked separately through the manually dispatched five-version lane. macOS Intel x86_64 is excluded from this extra while the pinned cryptography release has no compatible published wheel; this does not remove macOS Intel from the base InferSeal or gRPC support contracts. The signing lock is separate from the base, gRPC and gRPC-tool locks and is audited independently. Local signing implementation, security-focused tests, schema validation and clean-install checks pass; hosted baseline and matrix results remain pending until the Phase 14 PR CI completes.
