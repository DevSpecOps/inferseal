# ADR-0010: Contract Lock and Drift Sentinel

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

A serving endpoint may remain healthy while a model is replaced with a different signature: tensor names, datatypes, ranks or fixed dimensions can change.

## Decision

Provide an explicit, reviewable contract lock based on canonical model input/output metadata. Compare current endpoint metadata against the approved lock and classify observed signature changes. Inspection and gate commands never update the lock implicitly.

## Consequences

- Contract locks use the versioned document ID `inferseal.contract-lock.v1` and canonicalization ID `inferseal.canonical-json.v1`.
- The SHA-256 fingerprint includes the model identity and ordered-by-name input/output tensor signature. Sorting tensors by name makes harmless metadata ordering changes fingerprint-stable; tensor names, datatype, rank and dimensions remain significant.
- A lock is created only by the explicit `contract freeze` command. The first implementation uses exclusive create and refuses to overwrite an existing lock. `contract diff`, discovery, tests and gates are read-only.
- Diff classifications are deliberately conservative:
  - unchanged signature: compatible;
  - fixed dimension to dynamic `-1`: compatible (widens accepted shape);
  - output addition: additive;
  - input addition, input/output removal, datatype change, rank change, fixed-dimension change or dynamic-to-fixed narrowing: breaking;
  - model name/version/platform change: unclassified until an operator reviews the identity transition.
- A result containing a breaking change is `FAIL`; an unclassified change is `ERROR`; compatible/additive changes are `PASS`. Breaking takes precedence over unclassified and additive changes.
- This lock is an interface fingerprint, not a semantic/accuracy guarantee, cryptographic signature or proof of model provenance.
- Contract lock parsing is strict, bounded, UTF-8 JSON with duplicate-key and non-finite-number rejection. The content hash is verified before a lock is returned.
