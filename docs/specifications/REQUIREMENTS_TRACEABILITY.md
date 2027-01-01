# InferSeal Requirements Traceability Matrix

- Document ID: IG-TRACE-001
- Version: 0.1.0-draft
- Status: DRAFT

This matrix connects requirements to implementation areas and the tests required to accept them. Phase 11 profile entries below map to the implemented source and test modules; the remaining roadmap capabilities are still future work.

| Requirement IDs | Implementation area | Required test evidence |
|---|---|---|
| FR-001–FR-009 | `transport/http_client.py`, `configuration/target.py`, `application/discovery.py`, `evidence/input_fingerprints.py` | URL/config validation, TLS, redirects, limits, secret redaction, request recording and safe input fingerprints |
| FR-010–FR-015 | `protocols/kserve_v2_rest.py`, `application/discovery.py` | KServe V2 health/metadata contract fixtures, invalid response/error classification |
| FR-016–FR-021 | `domain/model_signature.py`, `application/contract_lock.py`, `evidence/canonical_json.py` | Fingerprint golden files, dynamic dimensions, semantic diff and read-only tests |
| FR-022–FR-032 | `configuration/suite_loader.py`, `domain/test_cases.py`, `domain/tensors.py`, `application/golden_testing.py` | Bounded JSONL reading, schema, tensor shape/count/datatype, tolerance boundaries, suite order, no retry |
| FR-033–FR-038 | `application/comparison.py`, `application/benchmarking.py` | Baseline/candidate integration, tensor diff atlas, bounded details, deterministic statistics, no causal wording |
| FR-039–FR-044 | `application/benchmarking.py` | Warm-up, monotonic clock, known-sample percentile tests, budget limits, sequential behavior |
| FR-045–FR-050 | `domain/policy.py`, `application/gate.py`, `cli.py` | Policy validation, truth table, no vacuous PASS, stable CLI exit codes |
| FR-051–FR-056 | `application/gate.py`, `evidence/receipt_verifier.py`, `evidence/report_writer.py` | JSON schema, coverage arithmetic, hash consistency, offline verification, privacy checks |
| FR-057–FR-061 | `evidence/capsule.py`, `application/replay.py` | Deterministic four-member ZIP, canonical manifest/self-hash, round trip, traversal/absolute/duplicate/symlink/oversize/unsupported-version/hash rejection, offline verify, contract-gated replay |
| FR-062–FR-065 | `cli.py`, `public_api.py`, `schemas/cli-error.v1.schema.json` | CLI command and alias tests, human/JSON parity, stable machine error envelope, typed API and CI suitability |
| FR-066, FR-071–FR-077 | `application/parity.py`, `cli.py`, `public_api.py`, `schemas/parity-matrix-report.v1.schema.json` | Verified capsule preflight, zero-POST-on-any-preflight-failure, exactly one POST per endpoint/case, deterministic all-pairs rows, left-anchored tolerance, work bounds, error isolation, response metadata validation, best-effort discovery-to-inference metadata freshness (not an atomic lock), payload/credential redaction; `tests/test_parity_matrix.py` |
| FR-067, FR-078–FR-084 | `domain/verification_profile.py`, `configuration/profile_loader.py`, `application/profile_selection.py`, `application/profiled_execution.py`, `application/profiled_runs.py`, `application/golden_testing.py`, `application/comparison.py`, `application/parity.py`, `application/gate.py`, `cli.py`, `public_api.py`, `schemas/verification-profile.v1.schema.json`, `schemas/profiled-execution-report.v1.schema.json` | Strict input and output schemas; selector union/exclusion/order, complete omission reasons and canonical fingerprint; case/request/endpoint multiplicity bounds; explicit coverage and gate-only coverage floor; deadline expiry/in-flight operation/NOT_RUN semantics; profile execution for test/compare/parity/gate; `tests/test_profiles.py`, `tests/test_profiled_runs.py`, `tests/test_cli_profiles.py`, `tests/test_public_contract.py`, `tests/test_schema_resources.py` |
| FR-068 | Phase 13 future module | Optional KServe V2 gRPC transport remains planned, not implemented in Phase 11. |
| FR-069 | Phase 12 future module | KServe V2 REST binary tensor transport remains planned, not implemented in Phase 11. |
| FR-070 | Phase 14 future module | Detached DSSE/in-toto evidence signatures remain planned, not implemented in Phase 11. |

## Non-functional traceability

| Requirement IDs | Validation |
|---|---|
| NFR-001–NFR-006 | Wheel metadata has zero Requires-Dist; clean install; CLI smoke; build/sdist validation |
| NFR-010–NFR-014 | Configured 25-configuration mandatory OS/CPU/Python major-release gate plus a separate manually dispatched, non-blocking Apple Silicon lane for five CPython minors; mandatory matrix results are marked PASS only after all 25 hosted configurations complete successfully. |
| NFR-020–NFR-031 | Security tests, redaction tests, network/redirect tests, archive tests, no-telemetry inspection |
| NFR-040–NFR-046 | Deterministic domain tests, outcome truth table, schema compatibility and percentile tests |
| NFR-050–NFR-055 | File/line/case/tensor/request/response/capsule/benchmark boundary tests; line-by-line suite loader and bounded aggregate tests |
| NFR-060–NFR-065 | `inspect` onboarding alias, human default output, explicit JSON mode/error schema, non-interactive tests, complete skip/coverage output |
| NFR-070–NFR-075 | Ruff, strict mypy, pytest, Bandit, packaging and schema regression suite |
| NFR-080–NFR-082 | No-color and CI-output tests; diagnostic redaction/usability review |
