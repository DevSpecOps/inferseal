# ADR-0013: Proof-Carrying Gate Receipt and Offline Verification

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

A CI or release gate must be reproducible and auditable without implying that one test run proves universal model correctness. A summary with only a PASS bit is insufficient: each policy-required check must have a disposition and the artifact/config inputs must be fingerprinted. Verification of the receipt must work offline.

## Decision

- Policy documents are strict, versioned JSON. They enumerate required check IDs, numerical tolerances, a minimum benchmark sample count, and explicit `unsupported_check_behavior` / `skipped_check_behavior` values (`ERROR` or `FAIL`). Both behaviors default to `ERROR`.
- The gate executes required checks in declared policy order and emits a coverage ledger with one row per required check: PASS, FAIL, ERROR, SKIPPED or NOT_RUN. SKIPPED/NOT_RUN rows always carry a reason. No incomplete coverage can result in PASS.
- The gate has exactly three outcomes: PASS, FAIL or ERROR. ERROR takes precedence when a required result cannot be trusted; policy-defined skipped behavior is applied only after ERROR/NOT_RUN checks are excluded; completed verification failures are FAIL.
- A receipt uses the versioned schema `inferseal.gate-receipt.v1` and includes safe target identity, observed server metadata where collected, InferSeal version, UTC start/completion times, effective policy and run parameters, per-check results, the coverage ledger and aggregate counts.
- Input fingerprints use `inferseal.canonical-json.v1` and SHA-256. The target fingerprint is computed from an explicit redacted projection: credentials and auth environment variable names/values are excluded; only whether authentication/custom CA configuration was present is recorded. Suite values and secrets are never copied into the receipt; only the suite digest is stored.
- The receipt includes a SHA-256 self-integrity digest over its canonical contents excluding the digest field itself. This is a content-integrity checksum, not a digital signature, identity proof or external timestamp authority.
- `verify` performs strict bounded UTF-8/JSON parsing, schema-shape and semantic consistency checks, verifies the receipt self-hash, and can recompute fingerprints when the original policy/target/suite/contract/baseline files are supplied. It performs no network access and never contacts a model endpoint.
- The receipt statement must say it attests only to recorded execution, coverage and input/report integrity. It must not claim universal model correctness, accuracy, safety, provenance or fitness for purpose.

## Consequences

- Missing required inputs and explicit skips remain visible as SKIPPED rather than being silently omitted.
- Unsupported future check IDs fail closed according to the policy behavior.
- SHA-256 detects accidental or post-generation content changes when the digest is trusted; without a digital signature it does not authenticate the producer. Signing and external audit sinks remain future work.
- Offline verification of the self-hash is always available. To prove that an original input file still matches the receipt, the corresponding file must be supplied to `verify`.
- Receipts do not contain raw golden tensor payload values or credential material.
