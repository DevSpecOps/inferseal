# ADR-0001: Python Runtime Floor

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

The project must remain portable and maintainable while avoiding a compatibility burden on Python branches that have reached end of life.

## Decision

Set the minimum supported interpreter to CPython 3.11. The upper bound in `Requires-Python` must match the release's explicitly tested supported minors; CI must test every declared minor across the full platform matrix. The published 0.5.0 uses `>=3.11`; the published 1.0.0 uses `>=3.11,<3.16` for CPython 3.11–3.15, with the full mandatory 25-configuration release matrix passing on the exact tag. Future stable minors are added only after compatibility review and a complete matrix pass.

## Consequences

- Python 3.11 is the minimum supported runtime.
- Standard-library features may be used when available on 3.11.
- Compatibility code for Python 3.9/3.10 is not required.
- Zero runtime dependencies remains independent of the Python floor.
