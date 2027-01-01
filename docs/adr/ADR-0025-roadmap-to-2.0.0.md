# ADR-0025: Cumulative Engineering Roadmap to InferSeal 2.0.0

- Status: Accepted for execution planning
- Date: 2027-01-01
- Decision owners: InferSeal project owner
- Related: ADR-0015, ADR-0018, ADR-0019, ADR-0020, ADR-0022, ADR-0023, ADR-0024

## Context

InferSeal 1.0.0 established an owner-ratified public API/CLI/schema contract. The 1.x development line is now accumulating Verification Profiles, KServe REST binary tensors, gRPC and detached evidence signatures toward one cumulative 1.5.0 milestone. The owner requested a quality-first roadmap from the current stage to a complete 2.0.0 product and explicitly required hands-on self-testing during the 2.0 cycle.

A major release must not be a version-number-only bump or an unreviewed rewrite. It must add a coherent capability layer while preserving auditable evidence, bounded execution, fail-closed semantics and a clear migration path from the frozen 1.x line.

## Decision

1. Finish Phases 12–15 and ship the cumulative 1.5.0 milestone only after its full integration and release gates.
2. Execute seven large post-1.5.0 milestones: Phase 16 Architecture & Compatibility Closure; Phase 17 Unified Transport Core & Conformance; Phase 18 Declarative Verification Plans; Phase 19 Deterministic Counterexample Minimizer; Phase 20 Evidence Trust Policy v2; Phase 21 Interoperability Lab & Internal Dogfooding; Phase 22 2.0 Pre-RC Closure, RC and Release.
3. Do not begin major-feature implementation until Phase 16 closes all breaking API, CLI, schema, runtime-support and migration decisions.
4. Keep the 1.x contracts and v1 persisted formats immutable. Give breaking behavior explicit v2 identifiers and explicit migration guidance; do not promise automatic migration.
5. Preserve zero mandatory runtime dependencies, sequential bounded network operations, no hidden inference retries, and no arbitrary remote plugin/code execution.
6. Treat Phase 21 as a mandatory gate: three independent successful end-to-end self-test runs from built clean-install artifacts against pinned, independently implemented local inference servers. Editable-source tests and mocks alone do not satisfy this gate.
7. Phase 22 must repeat a forward-compatibility/security review, freeze the 2.0 public contracts, pass the complete then-supported platform/interpreter matrix and verify exact candidate artifacts and attestations. PyPI upload remains separately authorized.

## Consequences

- The 2.0 scope is substantial and intentionally spans architecture, workflows, diagnostics, evidence trust and real-server validation.
- Some features may be deferred if their security or interoperability contract is not sufficiently specified; the release date does not override acceptance gates.
- The Python interpreter and platform matrix must be re-evaluated at RC time rather than frozen prematurely. As of this ADR date, CPython 3.11 is scheduled to reach end of security support in October 2027 and CPython 3.16 is still in alpha.
- BF16 is explicitly assigned to the gRPC raw-tensor contract in Phase 17; Phase 12 REST support remains limited to the currently documented REST binary profile and does not infer a REST BF16 guarantee from the gRPC proto.
- The detailed phase deliverables and exit evidence are maintained in `docs/specifications/ROADMAP_TO_2.0.0.md`.
