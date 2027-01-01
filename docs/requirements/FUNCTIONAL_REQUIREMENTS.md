# InferSeal Functional Requirements — Product Horizons

- Document ID: IG-FR-NEXT-001
- Version: 1.0.0
- Status: 2.0 target catalogue; exact public contracts pending Phase 16
- Supersedes: nothing; complements `docs/specifications/FUNCTIONAL_REQUIREMENTS.md` (legacy 1.x catalogue)

## Reading this catalogue

The existing `FR-001`–`FR-092` catalogue records the 1.x baseline and Phase 12 additions. The IDs below use a separate `FR-2xx` namespace for post-1.0 product requirements. These IDs are stable references, not proof that a capability is implemented or released.

Priority: **MUST** = required for the stated target horizon; **SHOULD** = expected unless evidence justifies deferral; **MAY** = optional candidate. Status is `Target` until Phase 16 closes the 2.0 architecture and acceptance contract. `Planned` and `Research` items are not 2.0 promises.

| ID | Priority | Target | Status | Requirement | Acceptance evidence |
|---|---|---|---|---|---|
| FR-201 | MUST | 2.0 | Target | All supported transports shall expose one domain-level discovery/inference result model and identical PASS/FAIL/ERROR semantics for equivalent protocol capabilities. | Cross-transport contract tests with the same domain fixtures; independent server integration. |
| FR-202 | MUST | 2.0 | Target | Each transport shall publish an explicit capability description including protocol revision, datatype/encoding support, limits, TLS behavior and unsupported extensions. | Capability schema tests; unsupported capability fixtures; no implicit fallback tests. |
| FR-203 | MUST | 2.0 | Target | Every bundled adapter shall pass a common conformance suite for discovery, metadata, inference, deadlines, TLS, malformed data, limits and error mapping. | Adapter conformance suite plus at least one independently implemented server per supported transport. |
| FR-204 | MUST | 2.0 | Target | A verification plan shall use a strict, versioned declarative data format with stable step IDs, declared inputs/outputs, dependencies and deterministic order. | Schema/parser tests; canonical plan fixture and stable fingerprint tests. |
| FR-205 | MUST | 2.0 | Target | Plan validation and explanation shall be offline and shall not perform discovery or inference requests. | Network-call recorder proves zero sockets/requests for validate and explain. |
| FR-206 | MUST | 2.0 | Target | Plan execution shall produce a versioned report with every step state, input digest, target identity, selected/omitted coverage, diagnostics and evidence references. | Report schema, deterministic fixture and completeness/accounting tests. |
| FR-207 | MUST | 2.0 | Target | A plan shall calculate a conservative upper bound for inference requests and enforce per-step and whole-plan request, byte, time and attempt budgets. | Boundary/property tests prove actual work never exceeds the declared bound; preflight failures send zero inference POSTs. |
| FR-208 | MUST | 2.0 | Target | The counterexample minimizer shall be opt-in, deterministic for fixed inputs and budgets, and operate only on documented datatype-specific reduction operators. | Repeated-run trace equality; reducer-specific tests; invalid tensor rejection. |
| FR-209 | MUST | 2.0 | Target | Every accepted minimized case shall preserve the caller-selected original failure predicate, re-evaluated against the final candidate. | Differential tests prove predicate preservation; a failed recheck rejects the reduction. |
| FR-210 | MUST | 2.0 | Target | Evidence artifacts shall support detached signatures using established, versioned formats and exact artifact digests/sizes. | Published format vectors; independent signing/verification implementation; tamper tests. |
| FR-211 | MUST | 2.0 | Target | Evidence verification shall use an explicit local trust policy for signer identity/role, algorithm, key and threshold decisions. | Trust-policy matrix covering valid and invalid signer states and distinct-signer threshold behavior. |
| FR-212 | MUST | 2.0 | Target | Evidence verification shall work offline and shall not fetch keys, revocation data or trust roots implicitly. | Network-denial test plus verification from an explicit trust bundle in a clean environment. |
| FR-213 | MUST | 2.0 | Target | The product shall provide a documented self-test workflow that exercises installation, transports, plans, minimization and evidence verification from built artifacts. | Three consecutive clean-artifact end-to-end runs; each uses pinned independent server implementations. |
| FR-214 | MUST | 2.0 | Target | Any 1.x-to-2.x artifact/configuration migration shall be explicit, offline, deterministic and non-destructive; there shall be no implied automatic migration promise. | Preserved 1.x fixture corpus; idempotence, no-overwrite and failure-rollback tests; migration guide. |
| FR-215 | MUST | 2.0 | Target | CLI and Python APIs shall expose the same documented domain operations and clearly distinguish configuration errors, verification failures and operational errors. | CLI/API conformance tests, frozen snapshots and machine-readable error fixtures. |
| FR-216 | SHOULD | 2.0 | Target | The user shall be able to inspect a plan's expected request count, budgets, selected cases and potential side effects before execution. | Plan explain fixtures match actual execution accounting; no network activity. |
| FR-217 | SHOULD | 2.0 | Target | Each report shall distinguish product observations from inferences and shall identify the scope and limitations of each assurance claim. | Report schema and semantic review checklist; negative tests for overclaiming fields. |
| FR-218 | SHOULD | 2.x | Planned | CI integrations may expose stable, documented outputs for common pipeline systems without requiring a hosted service. | Integration contract tests and supported-version matrix. |
| FR-219 | SHOULD | 2.x | Planned | Evidence lifecycle operations may support local indexing, retention policies and verified artifact relationships without central mandatory storage. | Offline lifecycle tests; tamper and retention tests; no implicit upload. |
| FR-220 | SHOULD | 2.x | Planned | Diagnostic bundles may correlate plan steps, transport events and evidence references while retaining redaction and bounded-size guarantees. | Redaction tests, size-bound tests and user-reviewed diagnostic fixtures. |
| FR-221 | MAY | 2.x | Planned | Additional protocol adapters may be added when they pass the shared conformance contract and have an independent implementation for interoperability tests. | Adapter RFC, protocol revision pin, conformance suite and independent server. |
| FR-222 | MAY | 2.x | Planned | A safe adapter SDK may be considered only after an explicit threat model, ABI/versioning policy and isolation model are accepted. | Security architecture review, compatibility tests and explicit opt-in loading tests. |
| FR-230 | MAY | 3.x+ | Research | Fleet-scale/distributed verification may be explored for multiple independent operators or environments. | Discovery RFC; no implementation commitment. |
| FR-231 | MAY | 3.x+ | Research | Kubernetes-native controllers/operators may be explored as an optional deployment integration. | Product-boundary and safety RFC; no implementation commitment. |
| FR-232 | MAY | 3.x+ | Research | Centralized evidence index or transparency infrastructure may be explored while preserving offline verification. | Threat model, trust model, data-residency review and independent verifier design. |

## Exclusions from the functional catalogue

Shell/Python plan execution, arbitrary user plugins, production traffic mirroring, automatic deployment/rollback, model registry features, continuous monitoring, telemetry and hosted control plane are not implied by any requirement above.

## Change rule

A requirement becomes a 2.0 release commitment only after Phase 16 assigns its final priority, architecture dependency, acceptance test and owner disposition. Any scope reduction must update this table, traceability, master roadmap, phase roadmap and the relevant decision record together.
