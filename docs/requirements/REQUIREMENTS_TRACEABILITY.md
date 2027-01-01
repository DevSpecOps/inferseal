# InferSeal Product Requirements Traceability

- Document ID: IG-TRACE-NEXT-001
- Version: 1.0.0
- Status: Initial traceability baseline; implementation links are populated as phases deliver

## Traceability rule

Every accepted requirement must link to (1) a decision/architecture element, (2) implementation module or an explicit not-yet-implemented status, (3) acceptance tests, (4) user/operator documentation, and (5) the release gate that verifies it. A requirement without an acceptance method cannot be marked Accepted. A requirement is Verified only against the exact code/artifact under review.

## 2.0 functional traceability

| Requirement IDs | Planned phase | Architecture area | Required verification | Current status |
|---|---|---|---|---|
| FR-201–FR-203 | 16–17 | Transport adapters, protocol capability model, common domain boundary | Shared adapter conformance; same fixtures across transports; independent REST JSON, REST binary and gRPC servers | Target; implementation not started |
| FR-204–FR-207, FR-216 | 16–18 | Plan schema, validator, explain engine, bounded scheduler and report | Offline validate/explain; canonical plan hashes; budget boundary tests; zero POST on failed preflight | Target; implementation not started |
| FR-208–FR-209 | 16, 19 | Reducer operators, failure predicate and trace artifact | Determinism; bounded attempts; exact predicate re-check; capsule export/round-trip | Target; implementation not started |
| FR-210–FR-212 | 14, 16, 20 | DSSE/in-toto envelope, signer trust policy and offline verifier | Independent interoperability, exact bytes/digest/size, trust threshold, tamper and offline tests | Planned; Phase 14 is on the 1.5.0 roadmap |
| FR-213 | 21 | Test lab, pinned servers, build/install pipeline | Three consecutive clean-artifact end-to-end passes; failures reset counter | Target; test lab not yet established |
| FR-214 | 16, 22 | Migration engine/documentation and v1 compatibility adapters | Offline/no-overwrite/idempotence/rollback tests over preserved 1.x corpus | Target; design pending |
| FR-215, FR-217 | 16, 18, 22 | CLI/API contracts and report semantics | Snapshot, schema, error taxonomy, overclaim review and CLI/API parity | Target; public contracts pending |
| FR-218–FR-222 | 2.x candidate RFCs | CI interfaces, evidence store, diagnostics, adapters and SDK | Per-RFC contract and measurable acceptance gate | Planned, not a 2.0 commitment |
| FR-230–FR-232 | 3.x+ discovery | Distributed/fleet/control-plane topology | Research RFC, threat model and product-boundary approval | Research only |

## Non-functional traceability

| Requirement IDs | Evidence source / acceptance method | Owner |
|---|---|---|
| NFR-201–NFR-202 | Wheel metadata; base and extra clean installs; import-boundary tests; lock/hash audit | Packaging/release |
| NFR-203–NFR-204 | Canonical fixture equality; outcome truth-table; schema semantic validation | Domain/QA |
| NFR-205–NFR-206 | Network-denial; counters; max/overflow boundaries; request upper-bound property tests | Runtime/security |
| NFR-207–NFR-208 | Exact hosted matrix plus three clean dogfood run records | Release engineering |
| NFR-209–NFR-210 | Network egress tests and secret/tensor canary tests | Security/privacy |
| NFR-211–NFR-212 | Schema catalogue, unknown-major tests and clean-user onboarding rehearsal | Documentation/QA |
| NFR-213, NFR-219 | Artifact hashes, attestation verification, dependency and scanner inventory | Supply chain |
| NFR-214, NFR-221 | Reproducible benchmarks and regression comparison | Performance/architecture |
| NFR-215–NFR-218 | Platform matrix, diagnostics fixtures, architecture checks and side-effect tests | Platform/QA |
| NFR-220 | Runbooks and supportability test cases | Operations |

## Security traceability

| Requirement IDs | Phase | Required test evidence |
|---|---|---|
| SEC-201, SEC-210–SEC-211 | 16–22 | Strict parser/schema corpus, malformed archive corpus, fuzz/property tests within declared bounds, unknown-major/algorithm fail-closed tests |
| SEC-202 | 16–18 | Plan schema forbids executable content; no evaluator/import/shell execution; malicious-input tests |
| SEC-203 | 17–21 | Per-adapter timeout/limit/no-retry/redirect/request-accounting tests |
| SEC-204–SEC-207 | 14, 16, 20 | Independent DSSE/in-toto vectors; signer identity, trust threshold, duplicate signer, tamper and offline tests |
| SEC-208–SEC-209 | 16–22 | Data canaries; base/extra dependency and import isolation tests |
| SEC-212–SEC-213 | 16, 22 | Claims-to-evidence audit; approved threat model and abuse-case closure |
| SEC-214–SEC-215 | 2.x/3.x+ | Explicit trust-lifecycle RFC or research-only service threat model |

## Compatibility traceability

| Requirement IDs | Decision / source of truth | Required verification |
|---|---|---|
| COMP-201 | ADR-0019; v1 compatibility freeze and published 1.0.0 snapshots | Historical public API, CLI and schema regression tests |
| COMP-202–COMP-204 | Phase 16 architecture RFC; Phase 22 release contract | Approved ADRs, migration fixtures, unknown-major rejection and no-overwrite tests |
| COMP-205–COMP-208 | SUPPORT_CONTRACT; Phase 22 forward-compatibility review | Exact release matrix and base/extra platform tests |
| COMP-209–COMP-210 | Evidence trust and deprecation policies | Parse-vs-trust tests, deprecation register and migration examples |
| COMP-211–COMP-213 | Future 2.x/3.x RFCs | Compatibility corpus or research review before commitment |

## Existing 1.x requirements remain authoritative

Use `docs/specifications/REQUIREMENTS_TRACEABILITY.md` for the currently implemented FR-001–FR-092 and NFR-001–NFR-082 mappings. This next-generation matrix does not rewrite or renumber them. During implementation, add exact module/test references here and keep both matrices synchronized.

## Change audit

The PR that changes a requirement must include the requirement diff, implementation/test/docs links, status transition, roadmap impact and any associated ADR/RFC. Deferred and rejected decisions remain visible with a reason; IDs are never silently reused.
