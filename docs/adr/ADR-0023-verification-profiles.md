# ADR-0023: Deterministic Verification Profiles and Honest Coverage

- Status: ACCEPTED FOR PHASE 11 IMPLEMENTATION
- Decision date: 2027-01-01

## Context

InferSeal supports explicit golden suites and sequential bounded execution. Operators need a small smoke subset and a broader standard subset for faster feedback while retaining an honest account of which cases were selected, omitted or not run. The existing suite-v1 format already carries case `labels`; changing that schema or mutating existing result schemas would break the compatibility freeze.

## Decision

1. Introduce a standalone `inferseal.verification-profile.v1` JSON format and strict loader. Do not change `suite.v1`, target v1, policy v1, capsule v1 or existing report/receipt v1 schemas.
2. Provide built-ins `smoke`, `standard` and `deep` with explicit label semantics and limits. User-defined selectors combine include-case-ID OR include-label; exclusions take precedence. Selection is deterministic, follows the original suite order and uses no random sampling.
3. Record every source case exactly once as selected or omitted. Every omitted case has a stable reason code. Empty selection is an error, never a fallback to all cases or another profile.
4. Enforce hard bounds of 10,000 selected cases and 2,000 selected-case inference attempts. Apply a request multiplier of 1 for test, 2 for compare, target count for parity, and 1 plus 2 per required gate suite/comparison operation. Discovery GETs and benchmark samples retain their separate existing limits.
5. Enforce `minimum_coverage` before test/compare/parity inference. For gate mode, require a distinct explicit `minimum_gate_coverage` greater than zero; enforce the greater of both coverage values before network work. Keep the original profile document and its hash unchanged in the report.
6. Define profile duration as best-effort at case and required-check boundaries, not as a hard process kill. An in-progress discovery/preflight or network request completes under existing endpoint timeouts. Do not start further cases/checks after expiry; record unstarted selected cases as NOT_RUN and force top-level ERROR for any overrun or unstarted case.
7. Introduce a separate `inferseal.profiled-execution-report.v1` envelope. It records selected/omitted coverage, profile fingerprint, request budget, actual requests, per-operation progress and the legacy report/receipt nested unchanged. Raw tensor values, credentials and arbitrary response bodies are excluded.
8. Reuse existing application paths rather than changing the public legacy function signatures. Add `--profile` to `test`, `compare`, `parity` and `gate`; without that option, the published command behavior remains unchanged. Additive Python entry points are recorded in the API specification.
9. Gate mode may not use profiles to skip policy checks, weaken thresholds or produce PASS when a required operation did not complete. An explicit coverage floor is mandatory for gate profiles.
10. The default installation remains dependency-free. No new runtime dependency, release tag, version bump or PyPI upload is introduced by this phase.

## Consequences

- Partial-suite execution is transparent and reproducible, but a profile run is not described as full-suite coverage.
- Existing suite-v1 files and frozen public API/report contracts remain compatible.
- The profile report is a distinct schema and can evolve independently from the legacy check report.
- `minimum_gate_coverage` is deliberately separate from ordinary profile coverage so a smoke run does not inherit an unexpected gate floor.
- The duration limit is not a hard kill. Operators must continue to configure finite endpoint timeouts.
- Phase 11 is part of the cumulative 1.5.0 feature line; no 1.1.0 package release is created.
