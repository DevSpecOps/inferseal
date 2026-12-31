# ADR-0008: Coverage Ledger and Proof-Carrying Gate Receipt

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

A bare PASS/FAIL does not show which checks ran, which were skipped, or which exact policy/suite/contract was used. This weakens CI evidence and post-incident diagnosis.

## Decision

Every full gate run emits a versioned evidence receipt with a required-check coverage ledger, safe target/protocol metadata, run parameters, and hashes of the policy, suite and contract inputs. An offline command verifies schema, hashes and coverage invariants.

The receipt is an execution record, not proof of universal model correctness. SHA-256 integrity hashes are not a digital signature and do not authenticate the operator or endpoint.

## Consequences

- Coverage accounting is part of gate correctness, not a cosmetic report field.
- Offline verification does not need to contact the model endpoint.
- Signing and external attestation require a separate future ADR.
