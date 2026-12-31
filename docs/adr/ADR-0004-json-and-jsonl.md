# ADR-0004: JSON Configuration and JSONL Test Suites

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Configuration and test suites require strict validation while the package has a zero-runtime-dependency invariant.

## Decision

Use versioned JSON documents for target configuration, policy, model contract and report interchange. Use UTF-8 JSON Lines for golden test cases.

## Consequences

- Standard-library parsers are sufficient.
- Each document carries an explicit schema version.
- Strict unknown-key/type validation is required.
- JSON schemas may be published as files without requiring a runtime schema-validation package; equivalent validators are implemented and tested internally.
- YAML and TOML parsing are not part of MVP.
