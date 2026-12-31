# ADR-0014: Unified InferSeal Product and Package Identity

- Status: ACCEPTED AND IMPLEMENTED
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

The repository `DevSpecOps/inferseal` was created and the first PyPI release `inferseal==0.5.0` was successfully published on 2026-12-31. The PyPI project is now created and its Trusted Publisher is verified against the repository, `publish.yml` workflow and `pypi` environment. The earlier HTTP 404 and name-availability checks below are historical pre-creation observations only.

## Consequences

- All current product documentation, examples, schema identifiers and package paths use the unified InferSeal identity.
- Historical notes about rejected candidates remain in the engineering work log/checkpoint history and do not define current naming.
- The GitHub repository and PyPI project now exist. The first public release and Trusted Publisher verification are recorded in `docs/PUBLISHING.md`.
