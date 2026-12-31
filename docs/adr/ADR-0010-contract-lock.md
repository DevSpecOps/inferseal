# ADR-0010: Contract Lock and Drift Sentinel

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

A serving endpoint may remain healthy while a model is replaced with a different signature: tensor names, datatypes, ranks or fixed dimensions can change.

## Decision

Provide an explicit, reviewable contract lock based on canonical model input/output metadata. Compare current endpoint metadata against the approved lock and classify observed signature changes. Inspection and gate commands never update the lock implicitly.

## Consequences

- Contract canonicalization and fingerprint versions must be explicit.
- Dynamic dimensions must be handled distinctly from fixed dimensions.
- Semantic compatibility rules require table-driven tests and conservative defaults.
