# InferSeal JSON/JSONL Schema Compatibility Catalogue

- Document ID: IG-SCHEMA-COMPAT-001
- Review / owner-ratification date: 2027-01-01
- Baseline public release: `0.5.0` (13 packaged schema resources)
- Published 1.0.0 registry: 19 packaged schema resources
- Dialect: JSON Schema Draft 2020-12
- Status: FROZEN FOR 1.x — OWNER RATIFIED AND EFFECTIVE IN PUBLISHED 1.0.0

## 1. Purpose and compatibility rule

This catalogue is the authoritative inventory of versioned JSON/JSONL contracts emitted, accepted or embedded by InferSeal. Schema version (`v1`) is independent of package version. The 1.0.0 release adds six schema resources for result envelopes that were already emitted with `schema_version` fields but did not previously have packaged schema documents. The published `0.5.0` wheel remains unchanged and contains its original 13 schemas. Cross-platform verification is content-based with canonical LF normalization; line-ending conversion is not treated as a schema change. Their SHA-256 baseline is stored in `tests/fixtures/schema_baselines/inferseal-0.5.0-schemas.json`; a regression test compares every original schema using canonical LF text bytes against that released wheel. `.gitattributes` fixes JSON/JSONL checkout line endings to LF, and the test normalizes CRLF to LF so Windows checkout conversion cannot create a false schema drift. The published 1.0.0 package cannot silently alter one of the original 13 v1 schemas.

The owner-approved 1.x compatibility policy is:

1. Every existing `*.v1.schema.json` `$id` and its field semantics are frozen throughout the `1.x` package line.
2. Do not silently add required fields, rename fields, change enum values, reinterpret numbers/units, or change whether values are nullable.
3. Because object documents generally use `additionalProperties: false`, an incompatible extension or representation change uses a new schema ID ending in `v2`, with explicit reader/writer coexistence and migration guidance.
4. Readers must reject unknown `schema_version` values and malformed documents. Do not guess a schema version.
5. JSONL suite versioning is line-oriented: the first line is the header variant, every subsequent non-empty line is a test-case variant. The loader owns stream ordering, uniqueness, byte/line caps, UTF-8 and BOM/CRLF handling in addition to validating each record.
6. Schema validation does not replace semantic validation in configuration loaders or evidence verifiers. Security invariants, cross-field conditions, hashes and side-effect rules remain enforced by code.

## 2. Schema registry

| Resource file | `$id` / `schema_version` | Role | 0.5.0 public wheel |
|---|---|---|---|
| `target.v1.schema.json` | `inferseal.target.v1` | User-supplied endpoint and transport configuration | Yes |
| `policy.v1.schema.json` | `inferseal.policy.v1` | User-supplied gate policy | Yes |
| `suite.v1.schema.json` | `inferseal.suite.v1` | Header and per-case JSONL records | Yes |
| `contract-draft.v1.schema.json` | `inferseal.contract-draft.v1` | Candidate contract draft emitted by discovery | Yes |
| `contract-lock.v1.schema.json` | `inferseal.contract-lock.v1` | Approved, fingerprinted model input/output contract | Yes |
| `contract-diff.v1.schema.json` | `inferseal.contract-diff.v1` | Contract drift comparison result | Phase 9 |
| `contract-freeze-result.v1.schema.json` | `inferseal.contract-freeze-result.v1` | `contract freeze` CLI result | Phase 9 |
| `discovery.v1.schema.json` | `inferseal.discovery.v1` | Read-only endpoint discovery report | Yes |
| `golden-test-report.v1.schema.json` | `inferseal.golden-test-report.v1` | Sequential golden-suite report | Phase 9 |
| `benchmark-report.v1.schema.json` | `inferseal.benchmark-report.v1` | Sequential latency benchmark report | Yes |
| `comparison-report.v1.schema.json` | `inferseal.comparison-report.v1` | Baseline/candidate differential report | Yes |
| `gate-command-result.v1.schema.json` | `inferseal.gate-command-result.v1` | Compact CLI result referencing a persisted receipt | Phase 9 |
| `gate-receipt.v1.schema.json` | `inferseal.gate-receipt.v1` | Proof-carrying execution and required-check coverage record | Yes |
| `receipt-verification.v1.schema.json` | `inferseal.receipt-verification.v1` | Offline receipt verification result | Phase 9 |
| `capsule-manifest.v1.schema.json` | `inferseal.capsule.v1` | Embedded replay-capsule archive manifest | Yes |
| `capsule-export-result.v1.schema.json` | `inferseal.capsule-export-result.v1` | Capsule export command result | Phase 9 |
| `capsule-verification.v1.schema.json` | `inferseal.capsule-verification.v1` | Offline capsule verification result | Yes |
| `capsule-replay-report.v1.schema.json` | `inferseal.capsule-replay-report.v1` | Explicit-target replay report | Yes |
| `cli-error.v1.schema.json` | `inferseal.cli-error.v1` | Machine-readable CLI error on stderr | Yes |
| `parity-matrix-report.v1.schema.json` | `inferseal.parity-matrix-report.v1` | N-way runtime parity matrix report | No — Phase 10 main development only |

The six Phase 9 additions document outputs whose `schema_version` values already existed in `0.5.0` source code. Their addition to the `1.0.0` package made those formats externally discoverable and machine-validatable; it did not change their version identifiers or reinterpret their meaning. The Phase 10 main branch adds a twentieth, new `inferseal.parity-matrix-report.v1` resource. This resource is additive development scope and is **not** contained in the published PyPI 1.0.0 wheel; it is intended for a future eligible 1.x release. The original 19 resources remain unchanged.

## 3. Nested schema identifiers and algorithm profiles

Some nested objects have versioned identifiers but intentionally do not have standalone resource files because they are only valid inside a parent envelope. Examples include `inferseal.target-fingerprint.v1` within gate receipt/replay report and `inferseal.policy.v1` within gate receipt. The canonicalization profile `inferseal.canonical-json.v1` is an algorithm/version identifier, not a document schema. The `inferseal.capsule.v1` manifest is the resource `capsule-manifest.v1.schema.json`.

If a nested document needs an independent consumer or separate lifecycle, promote it to a standalone resource with a documented stable `$id`; do not assume a nested ID is automatically a packaged schema.

## 4. Input and output classification

**External/configuration inputs:** target config, policy and JSONL suite. These are parsed with strict loaders and checked against their supported schema version.

**Persisted contract/evidence artifacts:** contract draft, contract lock and gate receipt. The receipt includes input fingerprints, check coverage, semantics and a self-hash; its hash establishes content integrity, not the identity of the producer.

**Reports and command results:** discovery, contract diff/freeze result, golden test, benchmark, comparison, gate command result, receipt verification, capsule export/verification/replay, and CLI error. Each is a versioned result document and must match its packaged schema.

**Archive manifest:** capsule manifest is stored inside the fixed four-member archive profile. Archive verification additionally checks member names/order, sizes, digests, canonical manifest hash and all embedded configuration documents. The schema alone does not establish archive integrity.

## 5. JSONL contract details

The suite file contains one JSON object per line. The first non-empty line must be the exact `inferseal.suite.v1` header. Later lines must be test-case objects with unique non-empty `case_id`; each case requires at least one input tensor. Tensor payloads use the supported KServe JSON datatype set and shape/data consistency validation. The parser reads bounded binary lines and validates strict UTF-8; it does not load an unbounded whole file into memory.

A schema validator should validate every line against the correct header/case branch, while the application loader enforces ordering and global uniqueness. `validate_schemas.py` validates the checked-in sample JSONL records; full loader regression tests remain mandatory.

## 6. Schema evolution and migration

- Additive optional fields are not automatically backward compatible because old strict schemas reject unknown properties. Treat a new field as a compatibility event and explicitly decide whether to create a new schema version.
- Changes to required sets, field types, enum values, units, defaults that alter behavior, nested structure or canonicalization semantics require a new version.
- A new `v2` format must include its schema resource, valid/invalid fixtures, reader behavior, compatibility matrix, CLI/API exposure and migration guide before release.
- During a migration window, readers may accept both v1 and v2 if the semantics can be preserved; writers should use the explicitly selected version and must not silently downgrade or discard unknown data.
- Never mutate the meaning of v1 in-place, even if an updated implementation can still parse old example files.

## 7. Automated validation and release gates

The 1.0.0 release gate used `scripts/validate_schemas.py` with the development-only, exact top-level version `jsonschema==4.26.0`. It checks every packaged schema against the Draft 2020-12 meta-schema and validates six representative output fixtures. Integration tests additionally validate real application serialization for discovery/contract draft/lock/diff/freeze, golden testing, benchmark, comparison, gate receipt/command result, offline receipt verification, capsule manifest/export/verification and replay report. The 19-file registry, exact `$id` values and versioned schema IDs in application source are checked in unit tests. The 13 files from the actual published 0.5.0 wheel are additionally locked by SHA-256 baseline; nested `target-fingerprint.v1`/`target-fingerprint.v2` and canonicalization algorithm IDs are explicitly classified as non-standalone schema IDs. No JSON Schema package is installed as an InferSeal runtime dependency.

Negative compatibility tests mutate valid v1 fixtures to an unknown v2 schema identifier and add an undeclared root property; the strict Draft 2020-12 schemas reject both without fallback or silent field loss. Configuration loaders independently reject target/policy/JSONL/contract-lock v2 identifiers, the receipt verifier rejects an unknown receipt schema major, and capsule verification rejects an unknown capsule manifest schema major. The reader policy is therefore fail-closed for unsupported schema versions.

For the published 1.0.0 release, the following verification was required and completed:

- Validate all 19 schemas against the Draft 2020-12 meta-schema.
- Validate every checked-in JSON result fixture against its complete schema.
- Validate target/policy examples and every JSONL suite line against the corresponding schema; separately run the application loaders.
- Build wheel and sdist and verify the full 19-resource registry is present in the clean-installed wheel.
- Preserve the original 13 schemas from 0.5.0 unless a versioned migration explicitly justifies a change.
- Run all Python API/CLI/schema compatibility tests on the 25-configuration mandatory platform/interpreter gate at the `1.0.0` boundary. Apple Silicon may be exercised through the optional manual lane but does not block release under the temporary infrastructure policy.

## 8. Frozen contract and maintenance

The 19 schema IDs and field definitions shipped in the published 1.0.0 wheel are the stable baseline and remain unchanged. The Phase 10 parity report schema is a new additive development resource on `main`; once released, its own v1 ID and field semantics will be frozen for the remaining 1.x line. The owner ratified this policy on 2027-01-01; it became publicly effective with the published `1.0.0` release. All packaged schemas, fixtures and the 25-configuration major-release gate passed before publication. Future breaking or forward-incompatible formats require explicit v2 schema IDs, readers/writers and migration guidance; no automatic migration framework is promised. Apple Silicon remains optional/non-blocking under ADR-0020.


## Phase 11 development-only schemas

The published PyPI 1.0.0 artifact remains frozen with its original 19 schema resources. The Phase 10 main development line adds `inferseal.parity-matrix-report.v1` (20 resources). Phase 11 adds two more resources without modifying any earlier schema: `inferseal.verification-profile.v1` is a new input document, and `inferseal.profiled-execution-report.v1` is a new outer result envelope that embeds the original legacy report unchanged. The current development inventory therefore contains 22 resources. These new documents are not present in the immutable 1.0.0 wheel and do not imply an in-place migration of suite, policy, target, capsule or existing report formats.


## Phase 12 development-only schemas

The immutable 1.0.0 wheel retains its original 19 schema resources. The current development line contains 25 additive resources after Phases 10–12. Phase 12 adds `inferseal.target.v2`, `inferseal.suite.v2` and `inferseal.capsule.v2`; no v1 schema is modified. `target.v2` is required for binary wire transport, `suite.v2` stores FP16 and canonical base64 BYTES values, and `capsule.v2` binds binary-capable suite content. JSON-compatible cases continue to use target/suite/capsule v1. These additions are not backported into the published 1.0.0 artefact.
