# InferSeal Requirements Traceability Matrix

- Document ID: IG-TRACE-001
- Version: 0.1.0-draft
- Status: DRAFT

This matrix connects requirements to implementation areas and the tests required to accept them. Test file paths are proposed targets and may be refined as implementation is created.

| Requirement IDs | Implementation area | Required test evidence |
|---|---|---|
| FR-001–FR-009 | `transport/`, `configuration/`, `application/discovery.py` | URL/config validation, TLS, redirects, limits, secrets/redaction, discovery request recording |
| FR-010–FR-015 | `protocols/kserve_v2_rest.py`, `application/inspection.py` | KServe V2 health/metadata contract fixtures, invalid response/error classification |
| FR-016–FR-021 | `domain/model_signature.py`, `application/contract_lock.py`, `evidence/canonical_json.py` | Fingerprint golden files, dynamic dimensions, semantic diff and read-only tests |
| FR-022–FR-032 | `domain/test_cases.py`, `domain/tensors.py`, `application/golden_testing.py` | JSONL schema, tensor shape/count/datatype, tolerance boundaries, suite order, no retry |
| FR-033–FR-038 | `domain/comparison.py`, `application/endpoint_comparison.py` | Baseline/candidate integration, tensor diff atlas, bounded details, no causal wording |
| FR-039–FR-044 | `application/benchmarking.py` | Warm-up, monotonic clock, known-sample percentile tests, budget limits, sequential behavior |
| FR-045–FR-050 | `domain/policy.py`, `application/gate.py`, `cli.py` | Policy validation, truth table, no vacuous PASS, stable CLI exit codes |
| FR-051–FR-056 | `evidence/report.py`, `evidence/receipt.py` | JSON schema, coverage arithmetic, hash consistency, offline verification, privacy checks |
| FR-057–FR-061 | `evidence/capsule.py`, `application/replay.py` | Deterministic four-member ZIP, canonical manifest/self-hash, round trip, traversal/absolute/duplicate/symlink/oversize/unsupported-version/hash rejection, offline verify, contract-gated replay |
| FR-062–FR-065 | `cli.py`, `public_api.py` | CLI command suite, API contract tests, CLI/API result parity |
| FR-066–FR-070 | Future modules | Added only after a separate scope decision and ADR |

## Non-functional traceability

| Requirement IDs | Validation |
|---|---|
| NFR-001–NFR-006 | Wheel metadata has zero Requires-Dist; clean install; CLI smoke; build/sdist validation |
| NFR-010–NFR-014 | Full OS/CPU/Python compatibility matrix; platform-specific path tests |
| NFR-020–NFR-031 | Security tests, redaction tests, network/redirect tests, archive tests, no-telemetry inspection |
| NFR-040–NFR-046 | Deterministic domain tests, outcome truth table, schema compatibility and percentile tests |
| NFR-050–NFR-055 | Boundary tests and memory/resource measurements under bounded fixture sizes |
| NFR-060–NFR-065 | CLI onboarding smoke tests, non-interactive tests, complete skip/coverage output |
| NFR-070–NFR-075 | Ruff, strict mypy, pytest, Bandit, packaging and schema regression suite |
| NFR-080–NFR-082 | No-color and CI-output tests; diagnostic redaction/usability review |
