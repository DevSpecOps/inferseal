# ADR-0014: Unified InferSeal Product and Package Identity

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

Previous candidates InferGate, Inferno and InferGuard were found to have package or brand collisions, including direct ML inference overlap. A distinctive and consistent identity is required across product, distribution, import namespace, CLI and repository.

## Decision

Adopt the product brand **InferSeal** with one consistent technical identity:

- PyPI distribution: `inferseal`.
- Python import package: `inferseal`.
- Console command: `inferseal`.
- GitHub repository: `DevSpecOps/inferseal`.
- Report schema namespace: `inferseal.*` (for example `inferseal.report.v1`).
- Replay capsule extension: `.iscapsule`.
- Source root: `src/inferseal/`.

Brand line: **Seal every inference. Trust every release.**

Local preflight on 2026-12-31 returned HTTP 404 for PyPI `inferseal`, and GitHub repository lookup plus global exact-name repository search found no `inferseal` repository. These are point-in-time checks, not reservations. Availability must be rechecked immediately before creating the repository and before publishing to PyPI.

## Consequences

- All current product documentation, examples, schema identifiers and package paths use the unified InferSeal identity.
- Historical notes about rejected candidates remain in the engineering work log/checkpoint history and do not define current naming.
- The GitHub repository has not yet been created, and no PyPI project has been registered.
