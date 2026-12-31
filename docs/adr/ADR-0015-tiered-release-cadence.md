# ADR-0015: Tiered Release Cadence and Validation Gates

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Publishing only major versions would delay useful improvements and user feedback. At the same time, a complete OS/CPU/interpreter matrix is expensive and should remain a deliberate compatibility boundary rather than a prerequisite for every maintenance delivery.

## Decision

InferSeal supports a narrow first-public exception and two continuing stable PyPI release channels:

1. **First public release:** only the exact stable tag `v0.5.0` is eligible. It requires the complete test suite on Linux x86_64 / CPython 3.11, static quality and security checks, wheel/sdist build, metadata validation, Twine and clean wheel installation. It does not require the full cross-platform matrix. No other `0.x` tag is eligible.
2. **Fifth-patch milestones:** from `1.x` onward, publish stable tags `vX.Y.Z` when `X >= 1`, `Z > 0` and `Z` is divisible by five (`vX.Y.5`, `vX.Y.10`, `vX.Y.15`, ...). These releases require the same complete single-platform gate. They do not require the full cross-platform matrix. Apple Silicon may be tested optionally and non-blockingly.
3. **Major releases:** publish stable tags `vX.0.0` for `X >= 1` only after the full declared OS/CPU/CPython matrix passes. The matrix includes Linux x86_64 and ARM64, Windows x86_64 and ARM64, macOS Intel x86_64 and Apple Silicon ARM64, across CPython 3.11–3.15. Apple Silicon is mandatory.

All other tags and prereleases are rejected. The release validator enforces the exact first-public exception and the two continuing patterns, and checks that the tag, `pyproject.toml` version and package `__version__` agree.

Every PR runs the single-platform full regression suite, static/security checks and packaging validation. A PR labelled `major-release` additionally runs the full matrix. The publish workflow repeats all 30 mandatory configurations against the exact tag for major releases, so an unavailable or failed required configuration blocks publication. The 25 non-Apple-Silicon configurations execute as independent matrix jobs; the five Apple Silicon CPython versions run sequentially on one native M1 runner to avoid five competing runner allocations. This is a scheduling change only: platform/interpreter coverage and fail-closed release policy remain unchanged. The first-public and fifth-patch channels are validated on one Linux x86_64 / CPython 3.11 runner. An optional Apple Silicon check can be dispatched manually and never blocks those channels.

## Consequences

- Users receive meaningful stable updates throughout development instead of waiting only for major versions.
- Major releases retain a strict compatibility guarantee across every declared OS/CPU/interpreter combination.
- A fifth-patch milestone is not a waiver of all quality checks: test, static, security and packaging gates remain required.
- The release publisher fails closed for ineligible tags and for any failed mandatory check.
- This decision is specific to InferSeal and does not automatically change release policies for other projects.
