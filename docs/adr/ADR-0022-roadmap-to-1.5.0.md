# ADR-0022: Cumulative Feature Roadmap and Designated 1.5.0 Milestone

- Status: ACCEPTED FOR EXECUTION — owner-directed on 2027-01-01
- Decision date: 2027-01-01

## Context

After publication of the stable `1.0.0` package and merge of Phase 10, the owner requested that the project proceed continuously through the roadmap to `1.5.0`. The existing roadmap listed post-MVP candidates but did not order them, define compatibility boundaries or explain how a feature-rich minor milestone would interact with the narrow release channels in ADR-0015.

## Decision

1. Execute five ordered milestones: Phase 11 Verification Profiles (`1.1.0` planning checkpoint); Phase 12 KServe V2 REST Binary Tensor Data (`1.2.0`); Phase 13 KServe V2 gRPC (`1.3.0`); Phase 14 Detached Evidence Signatures (`1.4.0`); Phase 15 integrated interoperability and release hardening (`1.5.0`). Their complete design and exit gates are in `docs/specifications/ROADMAP_TO_1.5.0.md`.
2. The `1.1.0` through `1.4.0` numbers are engineering checkpoints only. They are not independent package versions, Git tags, GitHub Releases or PyPI uploads. Keep the published package at `1.0.0` throughout the cumulative development work; prepare one final `1.5.0` candidate only after all five milestones pass.
3. Designate exactly `v1.5.0` as a one-time feature-milestone release candidate. Before creating that tag, update the release metadata validator and publisher workflow to accept only this exact additional tag. Require the complete baseline/static/security/package/provenance checks and all 25 mandatory OS/CPU/CPython combinations. This exception does not authorize other minor tags or alter the fifth-patch cadence. Actual publication still requires a separate final release authorization after candidate validation.
4. Preserve `dependencies = []` for the default installation. A gRPC transport or cryptographic signing feature may introduce an explicit optional extra only after the dependency is justified, pinned, audited, documented and tested; no optional package may be imported by the base install or REST-only path. Update package validators to reject unconditional dependencies while validating the declared extras exactly.
5. Preserve every ratified 1.x public contract and existing v1 schema. New transports/configuration formats must use new versioned schemas with explicit readers/writers; no v1 schema or persisted document is edited in place.
6. Maintain fail-closed behavior, explicit resource budgets, sequential inference execution, no automatic inference retries, redaction and offline-verifiable evidence. A profile that omits cases must report its actual coverage and cannot claim full-suite PASS.
7. Defer the generic HTTP adapter and counterexample shrinker from the 1.5.0 scope unless a separate architecture decision proves they can be implemented without weakening contract validation, deterministic execution, evidence semantics or the zero-dependency default.

## Consequences

- The feature line will be integrated and released as one coherent `1.5.0` milestone rather than several partially integrated minor packages.
- The default core remains dependency-free; users who explicitly need gRPC or signing install only the corresponding optional extra.
- The final 1.5.0 checkpoint has a stronger, explicitly scoped full 25-configuration matrix even though it is not a `X.0.0` major version.
- Existing release channels remain unchanged except for the exact, one-time `v1.5.0` exception; the exception must be implemented and validated before the tag exists.
- The stable `v1.0.0` Git tag and PyPI artefacts remain immutable.
