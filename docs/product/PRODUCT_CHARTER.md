# InferSeal Product Charter

- Document ID: IG-PRODUCT-CHARTER-001
- Version: 1.0.0
- Status: Owner-directed charter; 2.0 detailed architecture closure pending Phase 16
- Planning baseline: 2027-01-01

## 1. Purpose

This charter defines the product objective, scope boundaries, quality bar and governance model for InferSeal beyond the initial 1.0.0 release. It complements rather than replaces the frozen 1.x API, CLI and schema contracts.

## 2. Product identity

InferSeal is an installable Python CLI and library for verification of deployed ML inference endpoints and the evidence produced by that verification. The primary product is the local executable and its reproducible outputs, not a hosted service.

## 3. 2.0.0 product objective

The 2.0.0 target is a coherent product that an owner or user can:

- install from a built wheel or source distribution in a clean environment;
- configure without executing user-supplied code;
- inspect and verify against supported REST JSON, REST Binary and gRPC endpoints;
- compose operations in a strict declarative verification plan;
- run within visible request, byte, time and resource budgets;
- reduce a failing case while preserving the original failure predicate;
- sign and verify evidence using explicit trust configuration and established formats;
- reproduce the workflow against pinned, independently implemented local inference servers;
- verify the resulting evidence offline from a separate clean environment.

The 2.0 engineering work is described in [Roadmap to 2.0.0](../specifications/ROADMAP_TO_2.0.0.md). The master product roadmap defines the product horizons; the engineering roadmap owns phase sequencing and its detailed exit gates.

## 4. Scope classification

| Class | Meaning | Governance |
|---|---|---|
| 2.0 target requirement | Required for the 2.0 product definition unless explicitly removed by a recorded owner decision before implementation. | Phase 16 closes the contract and acceptance evidence; scope changes require a decision record and roadmap impact. |
| 2.x planned capability | A credible evolution candidate after the 2.0 foundation. | Not a release promise; RFC, risk assessment, dependencies and measurable DoD required. |
| 3.x+ research option | A possible change in product topology or operating model. | Discovery only; no implementation commitment, API promise or schedule. |
| Explicit non-goal | A capability intentionally outside the product boundary. | Requires a new product-level decision to reconsider. |

## 5. Product quality bar

Every release must preserve explicit outcome semantics, bounded work, safe data handling, clear diagnostics, compatible artifacts, documented platform support and independently repeatable installation. The stronger the claim (for example, interoperability or evidence authenticity), the stronger and more independent the required evidence must be.

## 6. 2.0 Definition of Product Done

2.0 is product-ready only when all of the following hold:

1. A clean user can install the exact candidate wheel and sdist and run documented CLI/API smoke workflows without source-tree imports.
2. The declared runtime support matrix passes on the exact candidate.
3. All supported transports share domain-level verification and policy semantics and pass adapter conformance tests.
4. Declarative plans validate and explain offline; plan execution is deterministic, bounded and fail-closed.
5. Minimization is deterministic, bounded and proves preservation of the specified failure predicate for every accepted reduction.
6. Evidence signatures and trust policies are independently interoperable and verifiable offline; unsupported trust claims are not emitted.
7. Three consecutive full end-to-end dogfood runs pass from clean installed artifacts against pinned, independently implemented inference servers. Any failed run resets the consecutive-success counter after the fix.
8. Threat model, migration guide, support contract, user documentation, schema catalogue and release notes are complete.
9. All mandatory local and hosted release checks pass; no critical/high security issue is left unresolved without an explicit owner-approved disposition.
10. Publication is separately authorized and only declared complete after the exact published artifacts and attestations are verified.

## 7. Operating constraints

- Local-first and offline-capable for validation, plan inspection and evidence verification.
- No telemetry or account dependency by default.
- No implicit model traffic, hidden retries, unbounded concurrency or background execution.
- No user-controlled shell commands, Python expressions, dynamic plugin imports or arbitrary code in plans.
- No mandatory numerical/ML framework dependency.
- Optional dependencies are isolated behind explicit extras and feature selection; the base installation remains as small as practical and retains zero mandatory runtime dependencies unless Phase 16 approves a justified exception.

## 8. Change control

A release requirement cannot be removed by editing a roadmap row alone. Changes require an owner-visible rationale, affected requirement IDs, compatibility/security impact, updated tests and an ADR or RFC where architecture or public contracts change. The change must be reflected in the master roadmap and traceability matrix in the same change set.

## 9. Authority of documents

The compatibility contracts and accepted ADRs are authoritative for shipped behavior. The requirements catalogue defines intended acceptance criteria. The master roadmap defines horizons and commitment status. The phase roadmaps define delivery sequence. Where documents disagree, stop and reconcile them; do not infer permission to change a shipped contract.
