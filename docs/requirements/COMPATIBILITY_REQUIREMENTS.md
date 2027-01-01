# InferSeal Compatibility Requirements

- Document ID: IG-COMP-NEXT-001
- Version: 1.0.0
- Status: 2.0 target catalogue; detailed decisions pending Phase 16

| ID | Priority | Target | Requirement | Acceptance evidence |
|---|---|---|---|---|
| COMP-201 | MUST | All | Published 1.x Python, CLI, dataclass, exception and v1 schema contracts shall remain immutable within the 1.x line. | Frozen API/CLI/schema snapshots and historical wheel/tag fixtures. |
| COMP-202 | MUST | 2.0 | Any breaking API/CLI/config/report change shall be documented as a 2.0 contract decision before implementation. | Owner-approved RFC/ADR and exact contract snapshots. |
| COMP-203 | MUST | 2.0 | 1.x-to-2.x migration shall be explicit, offline, deterministic and non-destructive; no in-place modification or automatic migration shall be assumed. | Migration fixture corpus, no-overwrite tests, rollback/atomicity tests and migration guide. |
| COMP-204 | MUST | 2.0 | Every persisted format shall carry a version; unknown major versions shall fail closed. | Version matrix tests covering supported, deprecated, unknown minor and unknown major cases. |
| COMP-205 | MUST | 2.0 | The supported CPython minor range shall be chosen at RC freeze from stable upstream releases and actual CI evidence, not from a forecast. | Phase 22 forward-compatibility review plus complete declared matrix. |
| COMP-206 | MUST | 2.0 | The declared OS/CPU support matrix shall match actual hosted/native test evidence; optional lanes shall not be presented as certified when not run. | Per-configuration report and exact job results. |
| COMP-207 | MUST | 2.0 | Each protocol adapter shall pin and document the upstream protocol/proto revision used for its implementation and tests. | Revision manifest, generated-code provenance where relevant, conformance suite. |
| COMP-208 | MUST | 2.0 | Optional extras shall state their supported Python/platform versions and never become accidental transitive requirements of the base package. | Extra-specific clean-install matrix and metadata/import checks. |
| COMP-209 | MUST | 2.0 | Report/evidence readers shall distinguish format compatibility from trust validity; a parseable artifact is not automatically trusted. | Reader/trust-policy matrix and negative tests. |
| COMP-210 | MUST | 2.0 | Deprecations shall include a rationale, replacement, earliest removal release, migration example and compatibility tests. | Deprecation register and CLI/API warnings/snapshot tests. |
| COMP-211 | SHOULD | 2.x | Additive minor releases should preserve existing major-version CLI/API/schema behavior. | Cross-version compatibility tests against preserved public fixtures. |
| COMP-212 | SHOULD | 2.x | New adapter versions should coexist with prior versions where feasible and be selected explicitly by capability/contract. | Adapter selection tests; no silent protocol downgrade. |
| COMP-213 | MAY | 3.x+ | Distributed components may require an independently versioned wire/API contract. | Research RFC and compatibility strategy; no current commitment. |

## Current immutable baseline

The published package is `inferseal==1.0.0`, CPython `>=3.11,<3.16`, with zero mandatory runtime dependencies. The release tag `v1.0.0` and its wheel/sdist are immutable. The existing 25 mandatory major-release OS/CPU/interpreter configurations and the separate optional/non-blocking Apple Silicon lane remain governed by accepted ADRs. This catalogue does not alter those facts.
