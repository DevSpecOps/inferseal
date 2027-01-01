# InferSeal Non-Functional Requirements — Product Horizons

- Document ID: IG-NFR-NEXT-001
- Version: 1.0.0
- Status: 2.0 target catalogue; quantitative baselines to be finalized in Phase 16
- Complements: `docs/specifications/NON_FUNCTIONAL_REQUIREMENTS.md` (frozen/implemented 1.x baseline)

| ID | Priority | Target | Requirement | Verification / measurable acceptance |
|---|---|---|---|---|
| NFR-201 | MUST | 2.0 | The base package shall have zero mandatory runtime dependencies unless a documented Phase 16 decision approves a narrowly justified exception. | Inspect built wheel metadata and clean-install base environment; `Requires-Dist` is empty. |
| NFR-202 | MUST | 2.0 | Optional dependencies shall be declared in named extras, imported only when the corresponding feature is selected, and absent from base import paths. | Clean base install and one clean install per extra; import-boundary tests; lock/hash/security audit per extra. |
| NFR-203 | MUST | 2.0 | Domain decisions and deterministic evidence fields shall be reproducible for identical canonical inputs, tool version and declared execution conditions. | Golden snapshots and repeated-run equality; nondeterministic endpoint output is separately identified, not hidden. |
| NFR-204 | MUST | 2.0 | Missing, unsupported, incomplete, malformed or unverified required work shall never produce PASS. | Outcome truth-table tests for every check/plan state and schema-level consistency validation. |
| NFR-205 | MUST | 2.0 | Plan validation, plan explanation, artifact inspection and offline evidence verification shall function without network access. | Execute under denied network egress; zero attempted sockets for offline commands. |
| NFR-206 | MUST | 2.0 | Requests, cases, bytes, attempts, wall time, archive expansion and retained diagnostics shall have explicit hard bounds. | Boundary/property tests at limit, limit+1 and overflow; prove actual counters never exceed ceilings. |
| NFR-207 | MUST | 2.0 | The exact release candidate shall pass the complete OS/CPU/CPython support matrix declared at RC freeze. | Matrix report enumerates every required configuration; unavailable/failed mandatory jobs block release. |
| NFR-208 | MUST | 2.0 | The 2.0 clean-artifact self-test shall complete three consecutive independent successful end-to-end runs. | Three dated run records from clean environments and exact artifact hashes; any failure resets the consecutive count. |
| NFR-209 | MUST | 2.0 | No telemetry or remote reporting shall occur by default; network activity shall be limited to explicitly configured inference targets and explicitly requested external actions. | Static inspection, network-call tests and network-denial tests for offline operations. |
| NFR-210 | MUST | 2.0 | Credentials and raw tensor values shall not appear in reports, logs or diagnostic bundles by default. | Secret canary and tensor-canary tests across success, failure, timeout and exception paths. |
| NFR-211 | MUST | 2.0 | Reports and persistent formats shall be versioned, schema-validated and reject unknown major versions. | Schema inventory, compatibility corpus and unknown-major rejection tests. |
| NFR-212 | MUST | 2.0 | A clean user shall be able to install, invoke CLI help, run the self-test and verify an evidence artifact using only documented instructions. | Rehearsed onboarding from a clean OS environment; record command transcript and completion outcomes. |
| NFR-213 | MUST | 2.0 | Release artifacts shall have independently checkable hashes, package metadata, dependency inventory and provenance/attestation evidence where supported by the publisher. | Wheel/sdist validation, metadata inventory, hash manifest and cryptographic attestation verification. |
| NFR-214 | SHOULD | 2.0 | Performance shall be measured separately for startup, parsing, plan scheduling, verification and evidence verification; no unreviewed regression shall be accepted. | Establish reproducible benchmark datasets/environments in Phase 16; store median/p95 and memory/resource baselines. Do not invent a universal wall-clock target before baseline data exists. |
| NFR-215 | MUST | 2.0 | The implementation shall remain portable across the declared supported operating systems and file systems. | Full support matrix; path, encoding, permissions, atomic-write and newline tests on every supported OS family. |
| NFR-216 | MUST | 2.0 | Diagnostics shall identify the failing operation, safe cause, relevant requirement/check ID and next actionable step without leaking secrets. | Error taxonomy fixtures, redaction canaries, human-readable review and JSON/human parity tests. |
| NFR-217 | SHOULD | 2.0 | Maintainability shall be supported by modular transport/domain/evidence boundaries and documented public/internal APIs. | Architecture dependency checks, strict typing/linting, public API snapshots and module-level test boundaries. |
| NFR-218 | MUST | 2.0 | All user-visible execution must be foreground and explicit; the product shall not silently launch background model calls or long-lived daemons. | Process/network side-effect tests and documentation review. |
| NFR-219 | MUST | 2.0 | Build/test tooling and optional dependencies shall be pinned/audited with reproducible lock inputs; security scans shall distinguish PASS from unavailable/no-target. | Hash-mode lock audit and machine-readable scan inventory; missing scan target is reported as a limitation, not blanket security PASS. |
| NFR-220 | SHOULD | 2.x | Supported operations shall have documented serviceability diagnostics and local recovery guidance. | Support runbooks and tests for log bundle redaction, state reset and reproducible issue capture. |
| NFR-221 | SHOULD | 2.x | Larger workloads may improve throughput without weakening deterministic accounting, explicit concurrency, request bounds or user opt-in. | Comparative benchmark plus race/budget tests; concurrency remains disabled unless an ADR defines its safety semantics. |

## Quantitative target policy

Where a defensible number already exists (request ceilings, supported format limits, exact dogfood count, matrix size), it is recorded in the corresponding technical contract. Where no measured baseline exists (startup latency, memory, throughput), Phase 16 must create a reproducible baseline and then approve a threshold. A guessed performance number is not an acceptance criterion.

## Relationship to existing 1.x requirements

The existing NFR-001–NFR-082 set and ADRs remain authoritative for 1.x behavior. This catalogue describes target 2.0+ product requirements and does not silently alter the published `1.0.0` support range, dependency policy or release gates.
