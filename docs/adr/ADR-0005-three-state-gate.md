# ADR-0005: Three-State Gate and Fail-Closed Evaluation

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

A two-state PASS/FAIL model can hide the difference between a completed check that failed and a check that could not be completed.

## Decision

The gate outcome is exactly `PASS`, `FAIL` or `ERROR`.

- PASS: all policy-required checks executed and passed.
- FAIL: verification completed sufficiently to establish that one or more policy conditions were violated.
- ERROR: a trustworthy decision could not be produced, including required checks not executed or unsupported mandatory capabilities.

A required check marked skipped/not-run/error MUST prevent PASS. An empty policy MUST NOT create a vacuous PASS.

## Consequences

- Coverage accounting is mandatory.
- Exit codes distinguish failed verification from execution/verification errors.
- CLI and Python API must share the same outcome semantics.
