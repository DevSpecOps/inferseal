# ADR-0018: Bound the CPython Support Range to Tested Minors

- Status: ACCEPTED; APPLIED IN PUBLISHED 1.0.0
- Decision date: 2026-12-31
- Supersedes: the unbounded future-minor interpretation of ADR-0001 for future releases; it does not rewrite published 0.5.0 metadata.

## Context

The published `0.5.0` package advertises `Requires-Python >=3.11`, while the support contract and configured major-release matrix cover CPython 3.11–3.15. An unbounded lower-only specifier admits future stable Python minors that have not passed this project's compatibility gate. InferSeal supports CPython only, not PyPy or other implementations.

## Decision

For the published `1.0.0` release, the package metadata is:

```toml
requires-python = ">=3.11,<3.16"
```

Add the Trove classifiers `Programming Language :: Python :: 3 :: Only` and `Programming Language :: Python :: Implementation :: CPython`. Keep the CPython release matrix at 3.11, 3.12, 3.13, 3.14 and 3.15 across the five mandatory OS/architecture pairs (25 release-blocking configurations). Apple Silicon ARM64 remains an optional manual verification lane covering the same five Python minors sequentially; it is non-blocking under the temporary test-infrastructure exception approved on 2027-01-01.

A future CPython minor may be added only after a forward-compatibility review, update to the support contract and classifiers, and successful tests on every declared platform/architecture for that minor. Do not remove the upper bound or imply support based on a successful build on one runner.

## Consequences

- `0.5.0` remains unchanged and continues to declare `>=3.11`; this is historical published metadata.
- The published `1.0.0` distribution rejects CPython 3.16+ until that version is explicitly supported.
- The release metadata validator enforces the exact bound and regression tests reject an unbounded `>=3.11` value.
- All 25 mandatory platform/interpreter configurations and the exact-tag publish gate remain mandatory. Apple Silicon is temporarily optional/non-blocking; this ADR does not claim that an optional ARM run has passed.
