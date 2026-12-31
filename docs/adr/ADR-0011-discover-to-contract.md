# ADR-0011: Discover-to-Contract Bootstrap

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Initial setup of a model contract often requires copying metadata by hand. This is friction and a source of transcription errors.

## Decision

Provide a `discover` command that reads KServe V2 metadata and writes draft target/contract files. It does not send inference requests by default and does not invent expected outputs, thresholds or business intent. Generated files require human review and explicit freeze/approval.

## Consequences

- No implicit network probes beyond documented metadata/health GETs during `discover` and `contract freeze`.
- Draft status is visible in generated files. A draft is not silently promoted to an approved lock.
- `contract freeze` is a separate explicit operator action, performs discovery first and creates an immutable first-write lock. It refuses to overwrite an existing lock; any future replacement workflow must be separately explicit and reviewable.
- `contract diff` is read-only and compares a newly discovered signature with the supplied lock.
- A discovered signature is not equivalent to a validated golden test suite. Golden inference runs require an explicit JSONL suite and send one inference POST per case with no automatic retry.
