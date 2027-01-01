# InferSeal 3.x+ Roadmap — Research Portfolio

- Document ID: IG-ROADMAP-3X-001
- Version: 1.0.0
- Status: Research only; no delivery commitment

## Purpose

This document records strategic options that may be worth investigating after the 2.x product foundation matures. It is not a promise, funded plan, architecture decision or authorization to begin implementation.

## Research tracks

### R3-A — Distributed and fleet verification

Explore whether a single local operator workflow is insufficient for verifying large fleets or multiple execution environments. Questions include identity of workers, scheduling fairness, partial failure, consistent policy, replayability, network partitions, budget aggregation, duplicate requests and evidence reconciliation.

Graduation requires a precise threat/consistency model, an offline or disconnected workflow, deterministic aggregate evidence, operator ownership and proof that distributed execution is actually needed.

### R3-B — Kubernetes-native integration

Explore a read-only Kubernetes integration or optional controller for deployment lifecycle gates. Questions include RBAC, API access, secret handling, cluster scope, admission behavior, failure policy, version skew and blast radius.

Graduation requires a clear separation between verifier and deployment controller responsibilities, least-privilege RBAC, dry-run behavior, lifecycle/rollback contracts and tests against supported cluster versions. A controller is not assumed to be part of the core CLI.

### R3-C — Evidence transparency and collaboration

Explore a centralized evidence catalog, transparency log or collaborative trust service while preserving local artifact verification. Questions include tenant isolation, signing identity, key compromise, trust-root bootstrapping, trusted timestamps, availability, retention, privacy, residency and vendor dependency.

Graduation requires an explicit online trust model, independent verifier, auditable service operation, cost/ownership model and a clear statement of which claims remain verifiable offline.

### R3-D — External adapter ecosystem

Explore third-party adapter development without loading arbitrary untrusted code into the core process. Consider subprocess isolation, signed packages, capability declarations, ABI compatibility and supply-chain verification.

Graduation requires an enforceable isolation boundary, stable extension contract, revocation/upgrade model and a way to prevent an extension from changing evidence or policy semantics.

### R3-E — New inference modalities and protocols

Explore modalities and serving protocols beyond current KServe V2 tensor endpoints. Each proposal must establish a useful user scenario, upstream standard maturity, conformance oracle, data sensitivity, bounds, and semantic equivalence with existing results where claimed.

## Explicit non-commitments

No planned date, release number, public API, service SLA, hosted product, Kubernetes operator, SaaS control plane, distributed worker fleet, transparency service, telemetry or plugin ecosystem is promised by this document.

## Research-to-roadmap gate

A research track may graduate only through a product discovery note, comparative options analysis, owner-approved RFC, architecture and threat model, privacy/legal/operational review as applicable, functional/NFR requirements, compatibility/migration plan and a funded release scope. Until that process finishes, these items remain `Research` and must not appear as 2.x release commitments.
