# InferSeal Master Product Roadmap

- Document ID: IG-MASTER-ROADMAP-001
- Version: 1.0.0
- Status: Owner-directed master plan
- Planning baseline: 2027-01-01

## 1. How to read this roadmap

This is the product-level source of truth for horizons, strategic intent and commitment status under [ADR-0026](../adr/ADR-0026-product-roadmap-governance.md). It does not replace the detailed delivery plans. Use:

- [Roadmap to 2.0.0](../specifications/ROADMAP_TO_2.0.0.md) for Phases 16–22 and engineering exit gates.
- [Functional requirements](../requirements/FUNCTIONAL_REQUIREMENTS.md), [non-functional requirements](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md), [security requirements](../requirements/SECURITY_REQUIREMENTS.md) and [compatibility requirements](../requirements/COMPATIBILITY_REQUIREMENTS.md) for testable obligations.
- [Roadmap governance](ROADMAP_GOVERNANCE.md) for requirement lifecycle and scope control.
- [Release policy](RELEASE_POLICY.md) for stable-release eligibility and required gates.

A roadmap entry is not a promise merely because it has a version number. Only `Committed` entries with an accepted scope, owner decision, dependencies and acceptance tests are release commitments.

## 2. Product north star

InferSeal is a local-first verification and evidence product for deployed ML inference systems. Its job is to make the verification scope, observations, decisions and limits inspectable and repeatable. Its value is trust earned through explicit evidence, not the number of supported features or the presence of a dashboard.

## 3. Current baseline

| Item | Confirmed baseline |
|---|---|
| Published package | `inferseal==1.0.0`; tag `v1.0.0` and published artifacts are immutable. |
| Python | Published 1.0.0 metadata: CPython `>=3.11,<3.16`. Re-evaluate the exact future range at each major RC freeze. |
| Runtime dependencies | Zero mandatory runtime dependencies in 1.0.0. |
| Frozen 1.x contracts | Public Python API/signatures, CLI defaults/options/exit codes, dataclass behavior and existing v1 schema semantics are owner-ratified. |
| Release matrix | 25 mandatory OS/CPU/CPython configurations for major releases under ADR-0020; Apple Silicon remains a separate optional/non-blocking lane until re-entry criteria are met. |
| Current development | Phase 11 and Phase 12 are merged. Phase 12 PR #20 (`02c2ffc`) passed hosted run `53142746096`; Phase 13–15 remain on the cumulative 1.5.0 plan. |

The published package remains 1.0.0 until the designated cumulative 1.5.0 milestone is complete and separately authorized. Intermediate 1.1.0–1.4.0 labels are engineering checkpoints, not public releases.

## 4. Three strategic horizons

### Horizon A — InferSeal 2.0.0: trusted, self-contained product

**Intent:** deliver a product the owner can install, run, test, understand and trust from clean artifacts.

**Core scope:** architecture/compatibility closure; common transport domain and conformance; explicit REST JSON, REST Binary and gRPC capabilities; declarative plan validation/explanation/execution; bounded deterministic counterexample minimization; detached signatures and explicit offline trust policy; migration support; independently implemented server interoperability; three consecutive clean-artifact dogfood runs; full then-supported release matrix.

**Delivery sequence:**

| Phase | Milestone | Gate |
|---|---|---|
| 11–15 | Cumulative 1.5.0 feature line | gRPC, signatures, integrated interoperability and full 1.5.0 release hardening. |
| 16 | Architecture & Compatibility Closure | Owner-approved API/CLI/schema/migration/platform/security decisions before feature implementation. |
| 17 | Unified Transport Core & Conformance | Same domain semantics and independent-server conformance across supported transports. |
| 18 | Declarative Verification Plans | Offline validation/explanation; deterministic, bounded execution and report. |
| 19 | Deterministic Counterexample Minimizer | Predicate-preserving reductions with complete bounded trace. |
| 20 | Evidence Trust Policy v2 | Offline signer/trust policy; distinct trusted signer threshold; independent interoperability. |
| 21 | Interoperability Lab & Dogfooding | Three consecutive successful end-to-end runs from clean installed artifacts. |
| 22 | Pre-RC, RC and Release | Forward-compatibility/security review, migration closure, exact candidate matrix and separate publication authorization. |

**2.0 exit condition:** every MUST requirement targeted to 2.0 is `Verified`; all MUST security and compatibility gates pass; no unapproved high-risk deviations remain. Detailed criteria are in the linked phase roadmap.

### Horizon B — 2.x: operational maturity and controlled expansion

**Intent:** improve daily usability, diagnostics, integrations, evidence lifecycle and performance without weakening the 2.0 trust model.

| Candidate release | Candidate focus | Graduation conditions |
|---|---|---|
| 2.1 | Operator experience: clearer plan/report inspection, CI-friendly outputs, support diagnostics and migration ergonomics. | User workflow evidence, stable API/schema contract, no telemetry dependency, clean-install/compatibility tests. |
| 2.2 | Evidence lifecycle: local artifact indexing, retention/verification workflows, trust-policy operations and key-rotation/revocation inputs. | Offline-first design, data-retention/privacy review, rollback protection and trust lifecycle threat model. |
| 2.3 | Verification depth and efficiency: improved regression analysis, reusable diagnostic/counterexample workflows and measured performance optimizations. | Reproducible performance baselines, deterministic accounting, budget-bound tests and no semantic regressions. |
| 2.4 | Protocol/integration ecosystem: additional reviewed adapters and possibly a constrained adapter SDK. | Shared conformance, independent implementation, explicit compatibility ABI, security review and opt-in dependency isolation. |

These are planning envelopes, not commitments to exact release contents or dates. Candidates can be combined, split, postponed or rejected through the governance process. No candidate can silently introduce arbitrary plugins, hidden network activity, unbounded concurrency or mandatory hosted services.

### Horizon C — 3.x and beyond: research and strategic options

**Intent:** investigate whether some users need workflows that cross process, cluster or organizational boundaries.

Research areas (not commitments):

- distributed verification workers and fleet-level orchestration;
- Kubernetes-native operator/controller integration;
- centralized evidence index or transparency service with offline-verifiable artifacts;
- managed collaboration, role/identity policy and evidence retention;
- broader protocols, modalities or specialized serving environments;
- externally developed adapter ecosystems.

Before any option graduates, it requires product discovery, a separately approved product boundary, architecture RFC, threat model, data residency/retention analysis, ownership and operating model, upgrade/rollback design, compatibility contracts, funding/cost analysis and a non-hosted fallback story where appropriate. No 3.x feature is implied by this roadmap.

## 5. Cross-cutting quality objectives

Every horizon remains accountable for:

- fail-closed PASS/FAIL/ERROR/NOT_RUN semantics and complete coverage;
- deterministic, bounded operations with explicit request/byte/time ceilings;
- local-first operation, offline inspection and evidence verification;
- zero mandatory base runtime dependencies unless a specific owner-approved ADR proves necessity;
- strict input, archive, schema and trust-policy validation;
- redaction of credentials and raw payloads;
- versioned artifacts, explicit migration and immutable released contracts;
- clear user diagnostics and complete operator documentation;
- pinned, independently validated packaging and supply-chain evidence;
- measurable platform and performance claims.

## 6. Roadmap health indicators

Track progress by acceptance evidence, not issue counts:

1. Percentage of target MUST requirements with approved acceptance methods.
2. Percentage of accepted requirements linked to tests, docs and release gates.
3. Number of mandatory release configurations passing on the exact candidate.
4. Clean-install and end-to-end dogfood pass count (2.0 requires three consecutive runs).
5. Open critical/high security findings and explicit residual-risk dispositions.
6. Compatibility corpus pass rate and number of migration ambiguities.
7. Evidence verification success across independent implementations.
8. Performance baseline coverage and unexplained regressions.

A metric without a defined evidence source is not a release KPI.

## 7. Replanning triggers

Reassess the roadmap when protocol standards change, Python/platform support reaches lifecycle boundaries, a new security advisory affects the stack, optional dependency requirements change, a major user workflow cannot be completed, or an architectural assumption fails in the interoperability lab. Record the discovery, impact, decision and roadmap delta; do not silently change the target.
