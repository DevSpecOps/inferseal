# ADR-0015: Tiered Release Cadence and Validation Gates

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Publishing only major versions would delay useful improvements and user feedback. At the same time, a complete OS/CPU/interpreter matrix is expensive and should remain a deliberate compatibility boundary rather than a prerequisite for every maintenance delivery.

## Decision

InferSeal supports two stable PyPI release channels:

1. **Fifth-patch milestones:** publish stable tags `vX.Y.Z` when `Z > 0` and `Z` is divisible by five (`vX.Y.5`, `vX.Y.10`, `vX.Y.15`, ...). These releases require the complete test suite on Linux x86_64 / CPython 3.11, static quality and security checks, wheel/sdist build, metadata validation, Twine and clean wheel installation. They do not require the full cross-platform matrix. Apple Silicon may be tested optionally and non-blockingly.
2. **Major releases:** publish stable tags `vX.0.0` for `X >= 1` only after the full declared OS/CPU/CPython matrix passes. The matrix includes Linux x86_64 and ARM64, Windows x86_64 and ARM64, macOS Intel x86_64 and Apple Silicon ARM64, across CPython 3.11–3.15. Apple Silicon is mandatory.

Other patch/minor tags and prerelease tags are not eligible for PyPI publication. The release validator enforces the two eligible tag patterns and checks that the tag, `pyproject.toml` version and package `__version__` agree.

Every PR runs the single-platform full regression suite, static/security checks and packaging validation. A PR labelled `major-release` additionally runs the full matrix. The publish workflow repeats the mandatory full matrix against the exact tag for major releases, so an unavailable or failed required leg blocks publication. Fifth-patch releases are validated on one Linux x86_64 / CPython 3.11 runner. An optional Apple Silicon check can be dispatched manually and never blocks this release channel.

## Consequences

- Users receive meaningful stable updates throughout development instead of waiting only for major versions.
- Major releases retain a strict compatibility guarantee across every declared OS/CPU/interpreter combination.
- A fifth-patch milestone is not a waiver of all quality checks: test, static, security and packaging gates remain required.
- The release publisher fails closed for ineligible tags and for any failed mandatory check.
- This decision is specific to InferSeal and does not automatically change release policies for other projects.
