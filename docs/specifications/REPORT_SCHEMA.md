# InferSeal Report and Evidence Receipt Contract

- Document ID: IG-REPORT-001
- Version: 0.1.0-draft
- Proposed schema ID: `inferseal.report.v1`
- Status: DRAFT

## 1. Purpose

The report is the machine-readable output of an inspection, test, comparison, benchmark or full gate run. A full gate report also acts as an evidence receipt. It is designed to make the verification scope and omissions explicit.

## 2. Top-level fields

| Field | Required | Meaning |
|---|---|---|
| `schema_version` | yes | `inferseal.report.v1` |
| `inferseal_version` | yes | Tool version |
| `run_id` | yes | Per-run opaque identifier; not a user identity |
| `started_at` / `finished_at` | yes | UTC timestamps |
| `outcome` | yes for gate | `PASS`, `FAIL`, `ERROR` |
| `target` | yes | Redacted target and model identity |
| `protocol` | yes | Protocol adapter and server metadata, if obtained |
| `inputs` | yes | Hashes of config, suite, policy and contract lock where present |
| `checks` | yes | Individual check records |
| `coverage` | yes for gate | Required/executed/passed/failed/skipped/not-run counts and check IDs |
| `statistics` | optional | Benchmark aggregate values and sample metadata |
| `comparisons` | optional | Per-case/per-tensor difference summaries |
| `warnings` | yes | Explicit warnings, unsupported capabilities and limitations |
| `integrity` | yes for receipt | Hash algorithm and canonical content hash references |

## 3. Check record

Each check record contains:

- stable `check_id`;
- category;
- state: `PASS`, `FAIL`, `SKIPPED` or `NOT_RUN`;
- `required` boolean;
- safe summary;
- stable diagnostic code where applicable;
- bounded evidence references;
- start/end time where measured;
- optional bounded metrics.

A required check with `SKIPPED`, `NOT_RUN` or an execution error prevents gate PASS. A skipped optional check is still visible and has a reason.

## 4. Coverage invariant

The report must enumerate the expected check set generated from the selected policy and configured capabilities. It must not infer completeness only from the checks that happened to be emitted. The coverage summary must satisfy:

`required_total = required_passed + required_failed + required_skipped + required_not_run`

No duplicate required check IDs are permitted. An empty required check set is invalid for a release gate unless an explicit policy mode authorizes a non-gating inspection; empty policy must not result in a vacuous PASS.

## 5. Integrity model

Input files are hashed from canonical bytes or raw file bytes as explicitly identified in the report. The format must identify which rule was applied. Report canonicalization is versioned. SHA-256 is used for integrity fingerprints. An offline verifier checks format, canonicalization ID, hash values, references and coverage invariants.

These hashes are not a digital signature. They do not prove author identity and do not prevent an actor from modifying an artifact and recomputing its hashes. Detached signing is deferred.

## 6. Privacy rules

Reports must not include authorization header values, environment-variable secret values, raw credentials, or full request/response tensor payloads by default. Target URL user-info must be rejected; sensitive query parameters must be redacted. Detailed tensor differences may include indices and numeric deltas, but raw values should be opt-in and bounded.

## 7. Proposed outcome semantics

- `PASS`: every policy-required check was executed and passed; coverage is complete.
- `FAIL`: verification completed sufficiently to make a decision, and one or more policy requirements were violated.
- `ERROR`: the tool could not produce a trustworthy decision, for example due to transport failure, invalid protocol response, unsupported required capability, malformed evidence or incomplete required execution.

## 8. Schema compatibility

The JSON schema is versioned independently of the Python package. Additive optional fields may be introduced only under documented compatibility rules. Removal/semantic reinterpretation of required fields requires a new major schema version. Unknown major versions are rejected by strict verification commands.
