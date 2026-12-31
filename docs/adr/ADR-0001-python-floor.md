# ADR-0001: Python Runtime Floor

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

The project must remain portable and maintainable while avoiding a compatibility burden on Python branches that have reached end of life.

## Decision

Set `requires-python = ">=3.11"`. CI must test Python 3.11 and every newer stable CPython version declared supported for a release. Newly released stable versions are added after a compatibility review.

## Consequences

- Python 3.11 is the minimum supported runtime.
- Standard-library features may be used when available on 3.11.
- Compatibility code for Python 3.9/3.10 is not required.
- Zero runtime dependencies remains independent of the Python floor.
