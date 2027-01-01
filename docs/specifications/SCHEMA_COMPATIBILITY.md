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
| `target.v1.schema.json` | `inferseal.target.v1` | User-supplied REST JSON endpoint configuration | Yes |
| `target.v2.schema.json` | `inferseal.target.v2` | Explicit KServe REST binary target | No — Phase 12 |
| `target.v3.schema.json` | `inferseal.target.v3` | Explicit KServe V2 gRPC target | No — Phase 13 |
| `signature-trust.v1.schema.json` | `inferseal.signature-trust.v1` | Offline Ed25519 trust policy with unique keys, artifact scope and threshold | No — Phase 14 |
| `dsse-envelope.v1.schema.json` | `inferseal.dsse-envelope.v1` | Strict detached DSSE envelope v1 | No — Phase 14 |
| `in-toto-statement.v1.schema.json` | `inferseal.in-toto-statement.v1` | in-toto Statement v1 with InferSeal evidence predicate | No — Phase 14 |
| `signature-operation-report.v1.schema.json` | `inferseal.signature-operation-report.v1` | Safe sign/verify operation metadata | No — Phase 14 |
| `policy.v1.schema.json` | `inferseal.policy.v1` | User-supplied gate policy | Yes |
| `suite.v1.schema.json` | `inferseal.suite.v1` | Header and per-case JSONL records | Yes |
| `contract-draft.v1.schema.json` | `inferseal.contract-draft.v1` | Candidate contract draft emitted by discovery | Yes |
| `contract-lock.v1.schema.json` | `inferseal.contract-lock.v1` | Approved, fingerprinted model input/output contract | Yes |
| `contract-diff.v1.schema.json` | `inferseal.contract-diff.v1` | Contract drift comparison result | Phase 9 |
| `contract-freeze-result.v1.schema.json` | `inferseal.contract-freeze-result.v1` | `contract freeze` CLI result | Phase 9 |
| `discovery.v1.schema.json` | `inferseal.discovery.v1` | Read-only REST JSON discovery report | Yes |
| `discovery.v2.schema.json` | `inferseal.discovery.v2` | gRPC-native discovery report with gRPC status evidence | No — Phase 13 |
| `golden-test-report.v1.schema.json` | `inferseal.golden-test-report.v1` | Sequential REST JSON golden-suite report | Phase 9 |
| `golden-test-report.v2.schema.json` | `inferseal.golden-test-report.v2` | gRPC golden-suite report | No — Phase 13 |
| `benchmark-report.v1.schema.json` | `inferseal.benchmark-report.v1` | Sequential REST JSON latency benchmark report | Yes |
| `benchmark-report.v2.schema.json` | `inferseal.benchmark-report.v2` | gRPC latency benchmark report | No — Phase 13 |
| `comparison-report.v1.schema.json` | `inferseal.comparison-report.v1` | REST JSON baseline/candidate differential report | Yes |
| `comparison-report.v2.schema.json` | `inferseal.comparison-report.v2` | Mixed REST/gRPC transport-aware differential report | No — Phase 13 |
| `gate-command-result.v1.schema.json` | `inferseal.gate-command-result.v1` | Compact CLI result referencing a persisted receipt | Phase 9 |
| `gate-receipt.v1.schema.json` | `inferseal.gate-receipt.v1` | Proof-carrying execution and required-check coverage record | Yes |
| `gate-receipt.v2.schema.json` | `inferseal.gate-receipt.v2` | Transport-aware receipt for target fingerprints v1/v2/v3 | No — Phase 13 |
| `receipt-verification.v1.schema.json` | `inferseal.receipt-verification.v1` | Offline receipt verification result | Phase 9 |
| `capsule-manifest.v1.schema.json` | `inferseal.capsule.v1` | Embedded replay-capsule archive manifest | Yes |
| `capsule-export-result.v1.schema.json` | `inferseal.capsule-export-result.v1` | Capsule export command result | Phase 9 |
| `capsule-verification.v1.schema.json` | `inferseal.capsule-verification.v1` | Offline capsule verification result | Yes |
| `capsule-replay-report.v1.schema.json` | `inferseal.capsule-replay-report.v1` | REST JSON capsule replay report | Yes |
| `capsule-replay-report.v2.schema.json` | `inferseal.capsule-replay-report.v2` | REST-binary/gRPC target-aware capsule replay report | No — Phase 13 |
| `cli-error.v1.schema.json` | `inferseal.cli-error.v1` | Machine-readable CLI error on stderr | Yes |
| `parity-matrix-report.v1.schema.json` | `inferseal.parity-matrix-report.v1` | REST JSON N-way runtime parity matrix report | No — Phase 10 main development only |
| `parity-matrix-report.v2.schema.json` | `inferseal.parity-matrix-report.v2` | Mixed REST/gRPC N-way parity matrix report | No — Phase 13 |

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

The published PyPI 1.0.0 artifact remains frozen with its original 19 schema resources. The Phase 10 main development line adds `inferseal.parity-matrix-report.v1` (20 resources). Phase 11 adds two more resources without modifying any earlier schema: `inferseal.verification-profile.v1` is a new input document, and `inferseal.profiled-execution-report.v1` is a new outer result envelope that embeds the original legacy report unchanged (22 resources). Phase 12 adds three resources (25 total); Phase 13 adds target-v3 and gate-receipt-v2 (27 total), plus six transport-aware output schema v2 resources (33 total). These new documents are not present in the immutable 1.0.0 wheel and do not imply an in-place migration of suite, policy, target, capsule or existing report formats.


## Phase 12 development-only schemas

The immutable 1.0.0 wheel retains its original 19 schema resources. Phase 12 adds three resources (`inferseal.target.v2`, `inferseal.suite.v2` and `inferseal.capsule.v2`, bringing development inventory to 25). Phase 13 adds eight resources (33 total). Phase 14 adds four signing resources (`signature-trust.v1`, `dsse-envelope.v1`, `in-toto-statement.v1`, `signature-operation-report.v1`), bringing development inventory to 37. No v1 schema is modified; the frozen gate-receipt.v1 and existing REST report v1 contracts remain unchanged. `target.v2` opts into REST binary tensor transport; `target.v3` opts into gRPC; `suite.v2` stores FP16/BF16 and canonical base64 BYTES values; `capsule.v2` binds binary-capable suite content. These additions are not backported into the published 1.0.0 artefact.


## Phase 13 development-only target schema

The gRPC transport uses `target.v3` (`inferseal.target.v3`) with `protocol="kserve-v2-grpc"`. Target-v1 and target-v2 are unchanged and remain REST-only. The target-v3 example is `docs/examples/target-grpc.json`. The v3 configuration records a CA bundle and optional mTLS certificate/key file paths by configuration reference; credential material is not embedded in reports or fingerprints. The v3 schema is additive and is not included in the immutable 1.0.0 wheel.


## Gate receipt versioning

`gate-receipt.v1` remains immutable and accepts only `target-fingerprint.v1` for the published REST JSON contract. Development targets using REST binary (`target-fingerprint.v2`) or gRPC (`target-fingerprint.v3`) produce `gate-receipt.v2`, whose target union explicitly validates all three target fingerprint versions. The offline verifier accepts both receipt versions, recomputes the target fingerprint from the supplied transport-aware target document, and never contacts the endpoint. Unknown receipt majors remain fail-closed.


### Phase 13 output report versioning

The original REST JSON report schemas remain unchanged. gRPC discovery and golden execution emit `discovery.v2` and `golden-test-report.v2`; gRPC benchmarks emit `benchmark-report.v2`; comparisons and N-way parity that include any gRPC target emit their transport-aware v2 envelopes and permit mixed REST-v1/gRPC-v2 discovery subreports. Capsule replay emits `capsule-replay-report.v2` for binary REST or gRPC targets and validates the appropriate target fingerprint version. These are additive resources; no frozen v1 schema is widened.


### Phase 14 signing schemas

The optional signing feature adds strict `signature-trust.v1`, DSSE envelope v1, in-toto Statement v1 (with the InferSeal evidence predicate) and a safe signature operation report v1. These schemas describe only public keys/trust policy, signed statements and verification metadata; private key material and passphrases are never represented. They are additive and absent from the immutable 1.0.0 artifact.
