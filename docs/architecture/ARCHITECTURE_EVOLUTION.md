# InferSeal Architecture Evolution

- Document ID: IG-ARCH-EVOLUTION-001
- Version: 1.0.0
- Status: Directional design; changes require phase RFC/ADR

## 1. Baseline: 1.x

The 1.x implementation is a local CLI/library with explicit target configuration, KServe V2 REST operations, contracts, golden suites, comparison, parity, policy gates, reports/receipts and replay capsules. Phase 12 adds REST binary support through versioned target/suite/capsule formats. Phase 13 adds the optional KServe V2 gRPC transport; Phase 14 adds detached signatures and Phase 15 completes 1.5.0 integration. Existing public Python exports/signatures, CLI semantics and `*.v1` schemas are frozen for 1.x.

## 2. 2.0 transition

2.0 is an intentional major architecture evolution, not a license for a broad rewrite. Phase 16 closes every breaking decision first. The target direction is:

- one domain verification model across transport adapters;
- strict declarative plan and budget model;
- reducer subsystem with deterministic trace and predicate preservation;
- separate evidence creation and evidence trust verification;
- explicit migration adapters for retained 1.x artifacts;
- clean base package and isolated optional features.

Where existing 1.x components already satisfy the target contract, reuse them behind reviewed interfaces. Replace only components whose current contract cannot meet an accepted requirement.

## 3. 2.x evolution

Prefer additive operation/report improvements and backward-compatible plan/evidence features. Any schema or API evolution must be versioned and tested against the compatibility corpus. Additional adapters implement the same conformance suite. Performance improvements must retain budget counters, deterministic reporting and explicit concurrency semantics.

Potential modular boundaries include CI output adapters, local evidence indexing/retention, support diagnostics and reviewed protocol adapters. These remain candidates until each RFC is accepted.

## 4. 3.x+ topology options

Distributed/fleet execution, Kubernetes controllers, remote evidence services or extension ecosystems would change deployment, identity, authorization, failure and trust boundaries. Treat them as architecture research rather than incremental features. They require a separate threat model, operational ownership, consistency model, upgrade strategy and offline/local fallback plan.

## 5. Evolution gates

Before a new subsystem or integration is accepted, demonstrate: the user problem; why current boundaries are insufficient; alternatives; trust boundary changes; data lifecycle; compatibility impact; failure semantics; operating cost; measurable acceptance; and a rollback/deprecation strategy.
