# ADR-0007: Framework-Independent, Non-Executing Verification

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

InferSeal must work against deployed endpoints regardless of how the model was trained, packaged or served. Loading arbitrary model artifacts would add dependencies and create a large security boundary.

## Decision

InferSeal interacts with the model only through supported serving protocols. It MUST NOT import target model packages, deserialize model artifacts, execute uploaded/user Python code or dynamically load plugins in MVP.

## Consequences

- Model framework/platform metadata is informational only.
- The product validates observed API behavior and supplied expectations, not model internals.
- Artifact inspection or offline framework-specific evaluation is outside MVP.
