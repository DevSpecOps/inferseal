# ADR-0013: Distribution and Import Namespace

- Status: SUPERSEDED
- Decision date: 2026-12-31

## Context

The bare PyPI distribution name `infergate` is already occupied by an unrelated semantic-routing package. Reusing the same Python import package name would also create a namespace collision for users installing both projects.

## Decision

This decision was the proposed fallback for the former **InferGate** brand. It is superseded by ADR-0014; the former proposed names were:

- PyPI distribution: `infergate-verify`.
- Python import package: `infergate_verify`.
- Console command: `infergate-verify`.

A local PyPI JSON API preflight returned HTTP 404 for `infergate-verify` on 2026-12-31. A local GitHub CLI lookup did not find `DevSpecOps/infergate` at that time.

## Consequences

- Source package directory will be `src/infergate_verify/`.
- Imports will use `from infergate_verify import ...`.
- User-facing CLI examples use `infergate-verify`.
- The report schema namespace remains `infergate.report.v1`, as a product-level data contract distinct from the Python module namespace.
- PyPI and GitHub name availability MUST be rechecked immediately before repository creation/first publication. HTTP 404 is a point-in-time preflight, not a reservation.
