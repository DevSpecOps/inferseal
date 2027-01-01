# InferSeal Roadmap Governance

- Document ID: IG-ROADMAP-GOVERNANCE-001
- Version: 1.0.0
- Status: Owner-directed governance policy

## 1. Requirement lifecycle

Use the following controlled lifecycle:

`Idea → Discovery → RFC → Accepted → Planned → Implementing → Verified → Released`

Alternative terminal or holding states are `Deferred` and `Rejected`. Keep the requirement ID and decision history when moving to either state; never delete or reuse an ID to make an open obligation disappear.

- **Idea:** a suggestion with no commitment.
- **Discovery:** user problem, options and risks are being examined.
- **RFC:** scope, contracts, architecture, threats and acceptance tests are written for review.
- **Accepted:** owner approves the requirement direction and its constraints.
- **Planned:** a release/phase is assigned and dependencies are satisfied or explicitly tracked.
- **Implementing:** code and documentation are in an active reviewed change.
- **Verified:** every acceptance test passed against the exact reviewed candidate and evidence is linked.
- **Released:** the capability exists in a verified published artifact; the release itself has passed its release gate.
- **Deferred:** intentionally postponed with a reason, impact and review trigger.
- **Rejected:** not part of the product with an explicit rationale.

## 2. Required fields for every requirement

Each requirement must have a stable ID, concise statement, rationale/user outcome, priority, target horizon/release, lifecycle status, dependencies, architecture references, acceptance criteria, verification method, test/evidence location, documentation link, security/privacy impact, compatibility impact and owner decision reference.

A requirement without a test method cannot be `Accepted`. A requirement cannot be `Verified` because a test was planned or because related code exists. Verification evidence must identify the exact branch/commit or release artifact.

## 3. Horizon governance

### 2.0.0 — committed target

The 2.0 charter defines the product destination. Phase 16 is the mandatory architecture and compatibility gate before implementation of major features. Once Phase 16 accepts individual requirements, they become the release baseline. Removing or relaxing a MUST requirement later requires explicit owner approval, documented reason, impact analysis and updated acceptance evidence. The release date moves instead of silently lowering the bar.

### 2.x — planned portfolio

2.x entries are candidates, not promises. Every release scope is selected through RFC/ADR review and must include a measurable Definition of Done. The roadmap can evolve openly; changes are logged and linked to affected requirement IDs.

### 3.x+ — research only

3.x+ items cannot be treated as committed roadmap work, used as public compatibility promises or implemented as assumed architecture. A research item graduates only after the full discovery-to-accepted process and explicit scope approval.

## 4. Change control

Any change to product scope, requirement priority, target release or acceptance criterion must update, in one reviewed change set:

1. the requirement catalogue and status;
2. the traceability matrix;
3. the master roadmap and affected phase/release roadmap;
4. the architecture or threat model when relevant;
5. ADR/RFC decision record;
6. tests and user/operator docs.

A documentation-only status update must link the exact code/CI/evidence that supports it.

## 5. Definition of Done for every release

- Requirements are either verified or explicitly deferred/rejected with owner-visible rationale.
- API/CLI/schema compatibility and migration obligations are tested.
- Functional, security, privacy, portability, reliability and performance claims have acceptance evidence.
- Clean installed artifacts are exercised; optional extras are tested separately.
- Full required platform/interpreter matrix is green.
- Supply-chain, dependency and provenance checks are recorded, including known scanner blind spots.
- User docs, examples, migration notes, support contract and release notes are aligned with the actual artifact.
- Residual risks and known limitations are explicit.

## 6. Forward-compatibility review triggers

Before each major RC, and when material upstream changes occur, review Python lifecycle; OS/CPU runner availability; KServe/OIP REST and gRPC revisions; schema and serialization standards; DSSE/in-toto; crypto algorithms and key lifecycle; GitHub Actions runtime/deprecations; optional dependency advisories; platform/filesystem changes; and relevant vulnerability disclosures. Record sources, publication dates, affected requirements, fixes or explicit accepted risk.

## 7. Roadmap status vocabulary

`Committed` means owner-approved release scope with acceptance tests; `Planned` means candidate sequencing not yet an exact release promise; `Research` means discovery only; `Deferred` and `Rejected` retain rationale. Avoid ambiguous labels such as “almost done” or “ready” without a state and evidence link.

## 8. Review cadence

Review roadmap health at each completed phase, before every release-scope freeze, at every major compatibility review, and whenever a re-planning trigger is met. Preserve an append-only worklog/checkpoint for implementation state; update the versioned roadmap only when a decision or evidenced status changes.
