# InferSeal Security Requirements — Product Horizons

- Document ID: IG-SEC-NEXT-001
- Version: 1.0.0
- Status: 2.0 target catalogue; threat-model closure required in Phase 16

| ID | Priority | Target | Requirement | Required evidence |
|---|---|---|---|---|
| SEC-201 | MUST | 2.0 | Every configuration, plan, suite, capsule, report and trust-policy input shall be treated as untrusted data and parsed with strict schemas, duplicate-key rejection and size limits. | Malformed/duplicate/oversized/unknown-field/unknown-major corpus. |
| SEC-202 | MUST | 2.0 | Plans shall not execute shell commands, Python, templates, expressions, dynamic imports or arbitrary plugins. | Schema prohibits executable constructs; negative tests and code-path review show no evaluator. |
| SEC-203 | MUST | 2.0 | Every network operation shall have explicit target, deadline, request/response limits and observable accounting; inference POSTs shall not be retried automatically. | Request recording, timeout, redirect, limit and no-retry tests for every adapter. |
| SEC-204 | MUST | 2.0 | Signed evidence shall bind the exact artifact digest and size to a typed attestation payload using the selected standard's prescribed signing representation. | Interoperability vectors; byte-level signing tests; one-byte tamper rejection. |
| SEC-205 | MUST | 2.0 | Signer trust shall come only from an explicit caller-supplied trust policy; key identifiers alone shall never establish trust. | Unknown-key and untrusted-key tests; trust-root lookup tests. |
| SEC-206 | MUST | 2.0 | Default evidence verification shall be offline and shall not fetch keys, revocation lists, transparency entries or timestamps. | Network-denied verification; exact local trust bundle fixture. |
| SEC-207 | MUST | 2.0 | Threshold verification shall count distinct trusted signers and reject duplicate signatures from the same key as multiple independent approvals. | Duplicate-key, threshold-boundary and signer-role tests. |
| SEC-208 | MUST | 2.0 | Secret material, raw request/response payloads and private keys shall be excluded from default reports, diagnostics and logs. | Canary-based tests for all error branches and serialization paths. |
| SEC-209 | MUST | 2.0 | Optional crypto/gRPC dependencies shall be isolated from the base installation and loaded only by explicitly selected features. | Base/extra installation tests, import graph boundary and lock audit. |
| SEC-210 | MUST | 2.0 | Archive and evidence processing shall reject traversal, duplicate members, unsupported compression/encodings, size expansion abuse and integrity mismatch without extracting attacker-controlled paths. | Fuzz/property corpus within bounded limits; traversal/duplicate/symlink/oversize/tamper tests. |
| SEC-211 | MUST | 2.0 | Unknown security-critical algorithms, schema majors, trust-policy versions and ambiguous identities shall fail closed. | Compatibility and cryptographic-policy rejection matrix. |
| SEC-212 | MUST | 2.0 | A valid signature shall not be described as proof of model correctness, execution environment integrity, trusted time or publisher identity unless that distinct property is independently evidenced. | Claims-to-evidence review checklist; schema and docs tests for prohibited overclaims. |
| SEC-213 | MUST | 2.0 | The threat model shall cover plans, minimized artifacts, adapters, signer trust, key lifecycle, local storage and CI integration before implementation begins. | Phase 16 approved threat model and abuse-case closure record. |
| SEC-214 | SHOULD | 2.x | Trust rotation and revocation inputs may be supported as explicit, auditable offline artifacts. | Chain/rollback/unknown-revocation test suite; operator-reviewed update semantics. |
| SEC-215 | MAY | 3.x+ | Online transparency and trusted timestamp services may be explored. | Independent threat model, service trust model and explicit online/offline guarantees; research only. |

## Security review rules

Automated scans are evidence about the tools' declared scope, not a blanket proof of security. Every scan result must record tool/version, target inventory, exit status, findings and blind spots. Missing targets, unavailable scanners or unsupported platforms must be visible. Critical/high findings block release unless the owner explicitly approves a documented mitigation with residual risk and a regression control.

The current [Threat Model](../security/THREAT_MODEL.md) remains the source for 1.x controls and accepted residual risks. It must be extended—not silently replaced—during Phase 16.
