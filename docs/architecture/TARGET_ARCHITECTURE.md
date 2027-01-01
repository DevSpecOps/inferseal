# InferSeal Target Architecture (2.0 Direction)

- Document ID: IG-ARCH-TARGET-001
- Version: 1.0.0
- Status: Target architecture for Phase 16 review; not yet an implementation specification

## 1. Architecture objective

The 2.0 architecture shall make one verification domain available through multiple explicit transports and through repeatable declarative workflows, while keeping evidence generation and trust decisions independent of protocol implementation.

## 2. Logical planes

```text
CLI / Python API
       |
Use-case orchestration (inspect, verify, compare, plan, minimize, evidence)
       |
Policy + budget scheduler + coverage ledger
       |
Domain contracts / tensors / outcomes / verification semantics
       |                         \
Transport capability boundary      Evidence boundary
 | REST JSON                       | reports / receipts
 | REST Binary                     | capsules / signatures
 | gRPC                            | trust policy / verifier
```

This is a logical model, not a mandated package tree. Phase 16 must validate the exact module boundaries, dependency direction and public surface against current 1.x code before implementation.

## 3. Dependency direction

- CLI and Python API depend on application use cases, not protocol wire implementations.
- Application orchestration depends on domain contracts and declared ports.
- Transport adapters translate protocol messages to/from domain requests and responses; they do not decide policy PASS/FAIL or comparison tolerance.
- Evidence serializers consume typed domain/application results; evidence trust verification does not perform inference.
- Plan parsing/validation is offline and produces a bounded execution description. The scheduler interprets only known operation types.
- Optional dependencies sit behind explicit feature boundaries; base imports must not transitively import optional protocol or cryptographic packages.

## 4. Core architecture components

| Component | Responsibility | Must not do |
|---|---|---|
| Public API / CLI | Validate arguments, invoke use cases, render stable output | Contain transport wire parsing or policy shortcuts |
| Plan model and validator | Parse versioned declarative steps, references and dependencies | Execute expressions, code, shell or plugin callbacks |
| Plan scheduler | Deterministic step order, budgets, cancellation and coverage | Exceed declared bounds or hide unstarted work |
| Domain model | Tensor metadata, contracts, comparisons, outcomes and capability values | Depend on HTTP, gRPC or third-party ML frameworks |
| Transport adapters | Protocol discovery, inference framing, deadline/TLS/error mapping | Define business correctness or retry inference silently |
| Policy engine | Apply explicit policy to completed/NOT_RUN check records | Convert missing work into PASS |
| Evidence writer | Serialize versioned reports, receipts, capsules and signatures | Leak secrets/raw tensors by default or overwrite existing artifacts silently |
| Evidence verifier | Validate schema, digest, signature and trust policy | Fetch trust material implicitly or treat hash integrity as signer identity |
| Diagnostics | Stable safe errors with source check/step references | Echo credentials, private keys or arbitrary response bodies |

## 5. Transport capability contract

Each adapter reports supported protocol revision, operations, datatypes and encodings, tensor limits, TLS/auth capabilities, deadline behavior, message-size limits and unsupported extensions. A capability mismatch is explicit. No adapter silently falls back from binary to JSON or from gRPC to REST.

Equivalent capabilities must produce equivalent domain outcomes. Transport-specific metadata may remain visible in reports but may not alter the policy's meaning.

## 6. Plan execution model

A validated plan resolves to a deterministic directed acyclic execution description containing known operation IDs, stable input references, dependency edges and explicit budgets. Cycle detection and all static validation occur before network activity. `validate` and `explain` are offline. `run` must show or record a conservative request upper bound and every executed, skipped, blocked and not-run step.

## 7. Evidence model

Evidence has distinct layers: observation/report, content digest, detached signature, signer identity and trust-policy decision. Each layer makes a separate claim. Hash verification is not signature verification; signature verification is not signer trust; signer trust is not proof of model correctness or runtime integrity.

## 8. Security and operational invariants

No hidden network access; no user-code execution; no automatic inference retries; sequential bounded execution unless separately approved; explicit target credentials; offline evidence verification; strict parser/archive limits; explicit optional extras; stable fail-closed outcomes; no telemetry by default.

## 9. Architecture decisions still open

Phase 16 must decide the exact port interfaces, whether 2.0 is a new API namespace or a compatibility layer, public model immutability, cancellation semantics, report/capsule relationships, plan execution atomicity, signature scope, trust-store format, Python floor and optional dependency governance. This document does not predetermine those exact signatures or schema properties.
