# ADR-0015: Tiered Release Cadence and Validation Gates

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Publishing only major versions would delay useful improvements and user feedback. At the same time, a complete OS/CPU/interpreter matrix is expensive and should remain a deliberate compatibility boundary rather than a prerequisite for every maintenance delivery.

## Decision

InferSeal supports a narrow first-public exception and two continuing stable PyPI release channels:

1. **First public release:** only the exact stable tag `v0.5.0` is eligible. It requires the complete test suite on Linux x86_64 / CPython 3.11, static quality and security checks, wheel/sdist build, metadata validation, Twine and clean wheel installation. It does not require the full cross-platform matrix. No other `0.x` tag is eligible.
2. **Fifth-patch milestones:** from `1.x` onward, publish stable tags `vX.Y.Z` when `X >= 1`, `Z > 0` and `Z` is divisible by five (`vX.Y.5`, `vX.Y.10`, `vX.Y.15`, ...). These releases require the same complete single-platform gate. They do not require the full cross-platform matrix. Apple Silicon may be tested optionally and non-blockingly.
3. **Major releases:** publish stable tags `vX.0.0` for `X >= 1` only after the 25 mandatory OS/CPU/CPython configurations pass: Linux x86_64 and ARM64, Windows x86_64 and ARM64, and macOS Intel x86_64, across CPython 3.11–3.15. Under the temporary owner-approved infrastructure exception dated 2027-01-01, Apple Silicon ARM64 is tested only through an optional manual non-blocking lane until GitHub explicitly confirms that hosted macOS ARM64 runner capacity/scheduling has normalized and the full five-version native ARM64 manual lane passes, as specified by ADR-0020.

All other tags and prereleases are rejected. The release validator enforces the exact first-public exception and the two continuing patterns, and checks that the tag, `pyproject.toml` version and package `__version__` agree.

Every PR runs the single-platform full regression suite, static/security checks and packaging validation. A PR labelled `major-release` additionally runs the 25 mandatory matrix configurations. The publish workflow repeats these same 25 configurations against the exact tag for major releases; any failed or unavailable mandatory configuration blocks publication. Apple Silicon ARM64 is excluded from blocking CI and PyPI dependencies under the temporary 2027-01-01 owner-approved exception. A manually dispatched optional lane still tests CPython 3.11–3.15 sequentially on one native M1 runner and exposes its actual PASS/FAIL outcome. Its absence, queue delay or failure does not block merge or publication because the lane is not run automatically on PRs and is not part of the publish dependency graph. Keep this exception until the explicit GitHub confirmation and native five-version validation criteria in ADR-0020 are fulfilled; a runner label or isolated successful job is not sufficient. The first-public and fifth-patch channels remain validated on one Linux x86_64 / CPython 3.11 runner.

## Consequences

- Users receive meaningful stable updates throughout development instead of waiting only for major versions.
- Major releases retain a strict compatibility guarantee across every declared OS/CPU/interpreter combination.
- A fifth-patch milestone is not a waiver of all quality checks: test, static, security and packaging gates remain required.
- The release publisher fails closed for ineligible tags and for any failed mandatory check.
- This decision is specific to InferSeal and does not automatically change release policies for other projects.
