# ADR-0011: Discover-to-Contract Bootstrap

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

Initial setup of a model contract often requires copying metadata by hand. This is friction and a source of transcription errors.

## Decision

Provide a `discover` command that reads KServe V2 metadata and writes draft target/contract files. It does not send inference requests by default and does not invent expected outputs, thresholds or business intent. Generated files require human review and explicit freeze/approval.

## Consequences

- No implicit network probes beyond documented metadata/health GETs.
- Draft status is visible in generated files.
- A discovered signature is not equivalent to a validated golden test suite.
