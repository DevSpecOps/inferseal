# ADR-0003: Zero Runtime Dependencies

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

InferSeal is intended to be a small, reliable default utility for Python developers and MLOps teams. It must not force installation of numerical frameworks or transitive dependency trees.

## Decision

The published package MUST declare an empty runtime dependency list and use only Python Standard Library imports at runtime. Third-party build, lint, test and security tooling is allowed only in development/CI groups.

## Consequences

- HTTP, JSON, CLI, statistics, hashing, archives and typing use standard-library modules.
- JSON/JSONL are preferred over formats requiring non-standard parsers.
- Any proposal to add a runtime dependency requires a new ADR and is presumed rejected unless it preserves the zero-dependency invariant through a separate optional distribution.
