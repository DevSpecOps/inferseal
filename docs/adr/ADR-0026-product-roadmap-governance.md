# ADR-0026: InferSeal Product Vision, Multi-Horizon Roadmap and Requirements Governance

- Status: ACCEPTED FOR PRODUCT PLANNING
- Decision date: 2027-01-01

## Context

The existing roadmap defines the engineering sequence toward InferSeal 1.5.0 and 2.0.0, but a phase list alone does not give the owner and users a sufficiently long view of the product's functional direction, non-functional obligations, security/compatibility contracts, architecture evolution, or distinction between committed work and future research.

InferSeal's purpose is to become a product that its owner and users can independently install, run, test, understand and trust. That requires measurable requirements, traceability to evidence, and governance that prevents product scope from changing implicitly under delivery pressure.

## Decision

1. Define InferSeal as a local-first product for engineering trust in deployed ML inference systems. Its primary value is explicit verification scope and independently inspectable evidence, not feature count.
2. Maintain three distinct planning horizons: (a) 2.0.0 as the committed product target, with exact contracts closed in Phase 16; (b) 2.x as a planned but non-binding candidate portfolio; and (c) 3.x+ as research only, without release or compatibility promises.
3. Keep the detailed [Roadmap to 2.0.0](../specifications/ROADMAP_TO_2.0.0.md) as the engineering delivery plan. The new [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md) governs product horizons and links requirements, architecture and release policy; it does not duplicate phase exit gates.
4. Establish separate next-generation functional, non-functional, security and compatibility requirement catalogues with stable `FR-2xx`, `NFR-2xx`, `SEC-2xx` and `COMP-2xx` identifiers. The existing 1.x requirement IDs and frozen contracts remain unchanged.
5. Require every accepted requirement to include priority, target horizon/release, status, rationale, dependencies, architecture references, measurable acceptance criteria, verification method, test/evidence links and documentation.
6. Adopt the controlled requirement lifecycle: Idea → Discovery → RFC → Accepted → Planned → Implementing → Verified → Released, with explicit Deferred and Rejected terminal/holding states. IDs are never silently reused.
7. Require scope/priority/acceptance changes to update the requirement catalogue, traceability, roadmap, architecture/threat model where relevant, decision record, tests and user documentation in one reviewed change set.
8. Keep local-first/offline operation, explicit bounded network activity, fail-closed outcomes, data minimization, no arbitrary code execution and no hidden telemetry as product principles. Any exception requires an explicit owner-approved decision and evidence.
9. Treat 2.x features as release candidates until accepted through RFC/ADR; treat 3.x+ ideas as research until they pass product discovery, architecture, threat-model, operational and funding/ownership review.
10. Preserve all published 1.x contracts and the release policy established by the existing accepted ADRs. This decision does not change package metadata, runtime dependencies, release cadence or any public API/schema contract.

## Consequences

- Product goals and release engineering plans are separated but traceable.
- 2.0 has an explicit target product definition and a pre-implementation architecture gate.
- 2.x can evolve without pretending that every candidate is guaranteed.
- 3.x+ opportunities are visible without creating accidental commitments.
- Requirements can be audited from product intent through architecture, implementation, tests, documentation and release evidence.
- A roadmap change becomes an explicit product decision, not an informal edit to a markdown phase list.

## Boundaries

This ADR does not approve the exact 2.0 Python API, CLI commands, dataclass signatures, schemas, migration behavior, support matrix or optional dependency list. Those decisions remain in Phase 16 and require separate ADR/RFC approval where appropriate. It does not authorize a hosted control plane, telemetry, arbitrary plugin framework, Kubernetes operator or distributed fleet system.
