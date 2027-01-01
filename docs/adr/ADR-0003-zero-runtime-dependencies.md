# ADR-0003: Dependency-Free Base Runtime

- Status: ACCEPTED
- Decision date: 2026-12-31
- Scope: base distribution and REST-only import path

## Context

InferSeal is intended to be a small, reliable default utility for Python developers and MLOps teams. It must not force installation of numerical frameworks or transitive dependency trees. The published 1.0.0 artifact uses only Python Standard Library imports at runtime and declares no `Requires-Dist` entries.

## Decision

1. `[project].dependencies` MUST remain an empty array. A base installation and any REST-only code path must run using the Python Standard Library without third-party runtime imports.
2. A narrowly scoped optional extra MAY be introduced only when a specific feature genuinely requires a maintained external runtime. Its packages must be pinned, represented in a separate hash-locked dependency file, audited, clean-installed and imported lazily only after the user explicitly selects that feature.
3. No optional package may become a mandatory base dependency by transitive import or default feature activation. New optional support requires a dedicated ADR and platform support statement.
4. Development, test, build and security tools remain development-only and may not enter the base `Requires-Dist` set.

## Consequences

- HTTP/REST, JSON, CLI, statistics, hashing, archives and base typing use standard-library modules.
- Optional transports such as KServe V2 gRPC may use a separate extra; the base and REST-only code must remain unaffected when that extra is absent.
- Package validators distinguish mandatory dependencies from explicitly marked optional-extra requirements and fail closed on any unapproved requirement.
- The default product remains dependency-free-by-default; choosing an optional transport is an explicit user decision.

## Review triggers

Any proposal to add a mandatory runtime dependency requires a new major-release ADR and owner approval. Optional dependency changes require review of the affected support matrix, security lock, build metadata and clean-install tests.
