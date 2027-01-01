# InferSeal Roadmap to 2.0.0

> This is the detailed engineering delivery plan for the 2.0 product target. The product horizons, requirement catalogues, traceability and scope governance live in the [Master Product Roadmap](../roadmap/MASTER_PRODUCT_ROADMAP.md), [2.0 functional requirements](../requirements/FUNCTIONAL_REQUIREMENTS.md), [2.0 non-functional requirements](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md) and [Roadmap Governance](../roadmap/ROADMAP_GOVERNANCE.md).

- Document ID: IG-ROADMAP-200
- Version: 1.0.0
- Status: OWNER-DIRECTED EXECUTION ROADMAP (2027-01-01)
- Starting release line: cumulative 1.5.0
- Current implementation stage: Phase 14 — Detached Evidence Signatures (local implementation and regression complete; hosted signing matrix pending)

This roadmap starts after the cumulative `1.5.0` milestone. It deliberately separates architecture/contract decisions from implementation and reserves a full, hands-on self-test cycle before the `2.0.0` release candidate. A major version is not a version-number-only event: all breaking changes must be specified, tested, documented and accompanied by an explicit 1.x-to-2.x migration path.

## Current position and path to 1.5.0

| Phase | Scope | State at 2027-01-01 |
|---|---|---|
| 10 | N-way Runtime Parity Matrix | Complete; merged to `main` in PR #17. |
| 11 | Verification Profiles | Complete; merged to `main` in PR #19 (`f853449`). |
| 12 | KServe V2 REST Binary Tensor Data | Complete; merged to `main` in PR #20 (`02c2ffc`). |
| 13 | KServe V2 gRPC | Complete; merged to `main` in PR #22 (`66875cf`). Hosted CI run `53181027096`: all four PR baseline/transport jobs and the 20-cell optional gRPC matrix passed; local regression 424 tests / 661 subtests; independent OpenVINO discovery/golden smoke passed. |
| 14 | Detached Evidence Signatures | Implemented locally on `feature/phase-14-detached-signatures`; DSSE/in-toto Ed25519, offline trust threshold, CLI/API, four schemas, bounded file handling and local regression PASS; hosted signing matrix pending. |
| 15 | Integrated interoperability and 1.5.0 release hardening | Planned; cumulative integration and full release gate. |

The `1.1.0`–`1.4.0` values remain engineering checkpoints only, not package versions or public releases. The one cumulative feature milestone remains `1.5.0`. See [Roadmap to 1.5.0](ROADMAP_TO_1.5.0.md) and [ADR-0022](../adr/ADR-0022-roadmap-to-1.5.0.md) for its scope and release gates.

## Non-negotiable principles for 2.0.0

1. **The 1.x line remains immutable.** Preserve ratified 1.x public APIs, CLI behavior, dataclass field order, exception semantics and all existing v1 schema contracts. New major behavior gets explicit v2 identifiers and documented migration. No silent in-place conversion of persisted user files.
2. **No false proof.** PASS/FAIL/ERROR/NOT_RUN semantics, honest coverage, fail-closed parsing and bounded execution remain mandatory. Unknown protocol capabilities, unsupported schema majors and incomplete evidence never become PASS.
3. **No mandatory runtime dependencies.** Keep the core install on the Python Standard Library. Protocol/signing capabilities may use narrowly scoped optional extras only when justified; optional imports must remain isolated from the core and REST-only path.
4. **No arbitrary code execution.** A verification plan is declarative. Do not add a remote plugin loader, shell-command step, embedded expression language or arbitrary Python callback execution to configuration files.
5. **Explicit network budgets.** Any operation that sends inference requests must disclose and enforce request, byte, time and target limits. Sequential execution and no automatic inference retries remain defaults unless a separately reviewed RFC proves otherwise.
6. **Evidence is not identity by itself.** Hashes prove byte integrity; signatures prove control of a key; trust policy decides whether that key is accepted. Do not imply trusted time, trusted model origin or correctness of a model solely from a signature.
7. **Self-test before RC.** The 2.0.0 candidate must be exercised from built release artifacts against reproducible local inference services, not only against mocks or an editable source checkout.
8. **No weakening of release gates.** Major-release matrix, package provenance, dependency audits, security tests and platform-support evidence are release requirements. Apple Silicon policy remains governed by ADR-0020 and may not be changed implicitly.

## Major milestone map

| Phase | Engineering objective | Principal deliverable | Exit evidence |
|---|---|---|---|
| 16 | 2.0 Architecture & Compatibility Closure | Approved RFC set; frozen 2.0 scope; migration/deprecation and support contracts | No unresolved breaking API/schema decision; threat model and compatibility decisions approved before feature implementation. |
| 17 | Unified Transport Core & Conformance | One internal transport boundary and adapter conformance suite for REST JSON, REST binary and gRPC | Same domain outcomes across transports; protocol-specific fixtures and real-server interoperability evidence. |
| 18 | Declarative Verification Plans | Versioned plan schema and `inferseal plan` workflow to compose existing verification operations | Deterministic plan validation/execution, explicit dependencies/budgets, reproducible plan report and receipt. |
| 19 | Deterministic Counterexample Minimizer | Bounded reduction of failing tensor cases to smaller reproducible fixtures | Preserves the original failure predicate; deterministic trace; hard inference budget; minimized case can be exported as a capsule. |
| 20 | Evidence Trust Policy v2 | Offline trust store, signer identity policy, key rotation/revocation inputs and threshold verification | Independent DSSE/in-toto verification tests; explicit trusted/untrusted outcomes; legacy 1.x evidence still verifiable. |
| 21 | Interoperability Lab & Internal Dogfooding | Reproducible local inference stack and clean-artifact self-test campaign | Three complete successful runs from clean installed artifacts; REST/gRPC interoperability, plan execution, minimization, signatures and offline verification all exercised. |
| 22 | 2.0 Pre-RC Closure, RC and Release | Final forward-compatibility/security review, migration docs, full matrix and exact release proof | All mandatory checks pass on the exact candidate; no unresolved critical/high findings; 2.0.0 publication separately authorized. |

## Phase 16 — 2.0 Architecture & Compatibility Closure

### Deliverables

- Create a dedicated 2.0 architecture RFC describing the product boundary, new public API surface, CLI contract, report/evidence model, transport capabilities and data-flow boundaries.
- Close every potentially breaking decision before implementation: public API exports and signatures; immutable dataclass behavior; error hierarchy; CLI commands/options/defaults/exit codes; configuration and report schemas; capsule evolution; Python support range; optional dependency policy; and 1.x deprecation/support policy.
- Decide whether `Policy`, `VerificationProfile`, `TargetConfig` and `ReplayCapsule` receive new major models or remain compatible with explicit adapters. Do not perform a broad rewrite without a demonstrated contract benefit.
- Define the 1.x-to-2.x migration contract. Migration, when needed, must be explicit, offline, deterministic, non-destructive and tested against preserved fixtures. There is no automatic migration promise.
- Re-run the threat model and data-flow review for plans, minimization, signatures, trust stores and new transports. Identify any operation that could send unexpected inference traffic or expose tensor data.
- Reassess Python/OS/CPU support at the time of 2.0 RC freeze. As of 2027-01-01, CPython 3.11 is scheduled to reach end of security support in October 2027; CPython 3.16 is still in alpha with final release scheduled for October 5, 2027. Do not decide the final floor or advertise 3.16 until the relevant interpreter is released and tested.
- Reconfirm upstream Open Inference Protocol, KServe, DSSE and in-toto specifications and record exact revisions, deprecations and advisories.

### Exit gate

- Owner-approved architecture RFCs and ADRs for all breaking changes.
- A 2.0 public contract snapshot, schema/migration matrix and compatibility statement.
- Threat model, abuse cases, operational limits and security review updated before feature work starts.
- Any unresolved decision is explicitly deferred from 2.0 scope; no implementation begins by guessing.

## Phase 17 — Unified Transport Core & Conformance

### Deliverables

- Introduce one internal transport boundary for KServe V2 REST JSON, REST Binary Tensor Data and gRPC. Keep public API compatibility adapters where required by the 2.0 RFC.
- Define explicit transport capability reports: supported protocol/version, tensor datatypes and encodings, metadata/readiness behavior, TLS features, message/body limits and unsupported optional extensions.
- Reuse the same domain validation, request accounting, comparison, gate outcome and receipt logic across adapters. The transport must not decide whether a model result passes a policy.
- Add a reusable adapter conformance suite covering discovery, model metadata, inference, deadlines/timeouts, TLS, malformed messages, response identity, size limits and error mapping.
- Implement the gRPC raw tensor profile using the official protocol definitions. Include `FP16` and `BF16` only where the upstream gRPC contract explicitly requires raw tensor contents; keep datatype/encoding support transport-specific rather than assuming REST and gRPC are identical.
- Keep external adapter loading out of scope. A future plugin system would require a separate security and ABI review; Phase 17 uses bundled, reviewed adapters only.

### Exit gate

- The same semantic test cases return identical domain-level outcomes across transports where the target advertises equivalent capabilities.
- Unsupported behavior is explicit and fail-closed; no silent JSON/binary/gRPC fallback.
- All adapter conformance tests pass with local protocol fixtures and at least one independently implemented server per supported transport.
- The base installation and REST-only import path remain free of gRPC dependencies.

## Phase 18 — Declarative Verification Plans

### Deliverables

- Add a strict, versioned JSON plan format. A plan composes existing capabilities—discovery, contract comparison, profile-based golden tests, parity, bounded benchmarks, gate evaluation and evidence verification—without introducing shell execution or arbitrary expressions.
- Use stable step IDs, explicit inputs/outputs, declared dependencies, deterministic ordering, fail-fast/continue policy and per-step plus whole-plan budgets.
- Add `inferseal plan validate`, `inferseal plan explain` and `inferseal plan run`. Validation and explanation must be offline and must not send inference requests. `run` must show its planned request upper bound before execution.
- Support target aliases and explicit target sets; never resolve a target from ambient environment or network discovery without an explicit plan binding.
- Produce a versioned plan report recording step state, input artifact digests, selected profile/case counts, target identities, request counts, omitted/not-run work and diagnostics. Do not place raw tensors or credentials in the report.
- A plan may consume signed evidence only after the configured trust policy accepts it; hashes alone do not satisfy a signature requirement.

### Exit gate

- Deterministic plan parsing, canonicalization, dependency validation and stable report fingerprints.
- Cycle, missing-reference, duplicate-ID, unknown-version, excess-budget and unsupported-capability cases fail before any inference POST.
- Request-count tests prove that actual requests never exceed the declared plan bound.
- Replaying the same plan and same immutable inputs produces the same plan structure and deterministic evidence fields, apart from explicitly documented runtime measurements/timestamps.

## Phase 19 — Deterministic Counterexample Minimizer

### Deliverables

- Add an opt-in minimizer for a failing golden/parity case. It attempts deterministic reductions of tensor dimensions and values while preserving a caller-selected failure predicate (for example, contract-valid mismatch or a specific comparison classification).
- Define reduction operators per supported datatype. Reject operations that cannot preserve metadata validity or the original failure predicate. Do not infer semantically neutral values without an explicit operator contract.
- Require explicit operator opt-in for live inference. Default to an offline preview; live minimization must require a bounded request budget, deadline, explicit target and clear confirmation in command arguments.
- Enforce strict maximum attempts, bytes, elements, target count and wall-clock time. No retries, concurrency or hidden background work. Every attempt is counted, including failed/timed-out requests.
- Produce a deterministic minimization trace with the original fixture digest, ordered transformations, attempt results and final minimized fixture digest. The final fixture can be placed in a new capsule without overwriting the source capsule.
- Do not automatically upload minimized fixtures or include tensor values in logs/reports. User-controlled artifact export is explicit because test tensors may contain sensitive data.

### Exit gate

- Property and regression tests prove determinism for a fixed input, target behavior and budget.
- For every successful reduction, the exact original failure predicate is re-evaluated and preserved; otherwise the candidate reduction is rejected.
- Request-budget exhaustion yields an incomplete/NOT_RUN result, never a successful minimization claim.
- Malformed, non-finite, oversized and metadata-invalid tensors are rejected before use.

## Phase 20 — Evidence Trust Policy v2

### Deliverables

- Build on Phase 14's detached DSSE/in-toto evidence format with a versioned trust-policy model. Do not replace or reinterpret the v1 signature format in place.
- Support explicit local trust roots, signer identity/role constraints, accepted algorithms, key validity windows, minimum distinct-signer thresholds and operator-supplied revocation/rotation metadata.
- Verify evidence offline by default. No automatic network fetching of keys, revocation data or transparency records. A future online trust service requires a separate threat-model and architecture decision.
- Bind the signed statement to exact artifact digests and sizes, tool/package identity, schema version, plan/report identity and declared execution context. Avoid unsupported claims about trusted time, runtime integrity or model provenance.
- Define key rotation without silently trusting a new key: trust updates are explicit artifacts with their own verified provenance.
- Support trust-policy evaluation in both standalone `verify` and `plan run`; unknown policy schema majors or ambiguous signer identity fail closed.

### Exit gate

- Interoperability tests with independent DSSE/in-toto tooling and published test vectors.
- Tests for tampering, wrong payload type, wrong artifact digest/size, unknown signer, revoked signer, expired key, invalid signature, duplicate signer counting, threshold failure and rotation-chain confusion.
- Separate tests prove that v1 signatures/evidence remain verifiable under their documented rules.
- No secret key material or trust-store private data appears in receipts, reports or logs.

## Phase 21 — Interoperability Lab & Internal Dogfooding

This phase is a mandatory product test campaign, not an optional demo. It must start from built release artifacts and a clean environment; source-tree success alone is insufficient.

### Test environment

- Build a reproducible local test stack using pinned containers and small deterministic CPU models. Include independently implemented KServe-compatible servers that cover REST JSON, REST binary and gRPC; where feasible, exercise MLServer, Triton Inference Server and a KServe runtime implementation.
- Include both success and controlled failure fixtures: datatype/shape mismatch, model-version drift, server restart, connection timeout, bad TLS certificate, malformed binary framing, gRPC status failures, corrupt capsules and invalid evidence signatures.
- Do not require a GPU, production cluster, live customer endpoint, external credentials or internet access during the functional self-test. A GPU run may be supplementary evidence only. Review container licensing/terms before pulling or using any vendor image; do not imply EULA acceptance on the owner's behalf.

### Dogfooding procedure

1. Build the exact wheel and sdist intended for the 2.0 release candidate.
2. Install the wheel into clean virtual environments without the repository source path. Verify the base package and each optional extra independently.
3. Run real discovery, contract capture/diff, smoke/standard/deep verification, N-way parity, bounded benchmark, plan validation/execution, counterexample minimization and capsule export/replay against the local inference stack.
4. Sign resulting evidence with ephemeral test keys; verify it in a separate clean environment using only the explicit trust bundle. Tamper with copies of reports/capsules and require rejection.
5. Repeat the workflow from a clean checkout/container with no reused generated artifacts or hidden environment state.
6. Run the entire supported OS/CPU/CPython test matrix and preserve redacted logs, artifact hashes and machine-readable outcomes.

### Exit gate

- Three complete independent self-test runs from clean installed artifacts pass end-to-end. Any failure resets the consecutive-success count after the fix.
- Each supported transport is exercised against an independently implemented server, not only a local fake.
- Every major user journey produces an offline-verifiable evidence artifact; the verifier rejects all intentionally tampered copies.
- No secret, raw tensor or user data leaks into logs/reports beyond explicitly exported test fixtures.
- The complete test inventory, server versions, container digests, wheel hash, sdist hash and evidence hashes are recorded in the RC checkpoint.

## Phase 22 — 2.0 Pre-RC Closure, RC and Release

### Deliverables

- Run a dedicated forward-compatibility review immediately before RC freeze: Python lifecycle, KServe/OIP protocol changes, gRPC proto revisions, REST/Binary extensions, DSSE/in-toto versions, JSON Schema and CLI/Python API changes, deprecations, dependency advisories, platform risks and GitHub Actions/runtime changes.
- Freeze 2.0 API/CLI/schema contracts. Complete the 1.5-to-2.0 migration guide, deprecation table, support contract, security guide, plan authoring guide and real-server compatibility matrix.
- Resolve all critical/high security findings or record an explicit owner-approved mitigation with evidence. A missing/unavailable scan is not a pass.
- Validate the exact candidate wheel and sdist in clean environments, all optional extras, clean install, CLI/API smoke tests, SBOM/provenance metadata, package attestations and reproducible evidence bundle.
- Require the complete then-supported OS/CPU/CPython matrix. Reassess native Apple Silicon against ADR-0020; a policy change still requires official runner evidence and a separate owner-approved PR.
- Run all Phase 21 self-tests against the exact RC artifacts. Do not substitute tests run against an editable install or a different build.

### Exit gate

- Three clean-artifact dogfood runs from Phase 21 remain green for the exact RC candidate.
- All mandatory hosted matrix and baseline jobs pass; no required job is skipped or waived.
- Wheel/sdist hashes, attestations, schema inventory, dependency inventory and migration docs are independently checked.
- Release tag and GitHub Release are created only from the reviewed, merged candidate. PyPI publication remains a separate explicit authorization after exact-tag validation.
- `2.0.0` is called released only after the published artifacts and their attestations are independently verified.

## Explicit non-goals for 2.0.0

- A hosted SaaS control plane, telemetry backend or model registry.
- A Kubernetes operator or deployment controller.
- Arbitrary plugin loading, remote code execution, user-defined shell steps or embedded scripting in plans.
- Automatic production traffic replay, background fuzzing or unbounded inference load generation.
- Claims of model correctness, model-origin authenticity or trusted time based only on successful protocol calls or artifact signatures.

## Definition of Done for 2.0.0

InferSeal 2.0.0 is ready only when it provides a coherent, documented transport core; reproducible declarative verification plans; bounded, deterministic minimization of failing examples; offline evidence trust-policy verification; real-server interoperability across the supported transports; and three successful clean-artifact self-test runs. All 1.x compatibility/migration obligations, security gates and full release matrix requirements must also be satisfied. If any mandatory feature is incomplete, defer it explicitly or move the release target; do not lower the acceptance bar to meet a date.

## Upstream references for the current planning baseline

- [KServe 0.21 Binary Tensor Data Extension](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol/binary-tensor-data-extension) — REST binary framing, byte order, `binary_data_size`, and FP16/BOOL/BYTES representation.
- [Open Inference Protocol REST specification](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md) — REST tensor datatype inventory and JSON representation limits.
- [Open Inference Protocol gRPC proto](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_grpc.proto) — raw tensor fields and explicit FP16/BF16 raw-content requirement for gRPC.
- [Python version status](https://devguide.python.org/versions/) and [PEP 826](https://peps.python.org/pep-0826/) — interpreter support lifecycle; re-check at Phase 22.
- [DSSE specification](https://github.com/dsse-lf/dsse) and [in-toto Attestation Framework](https://github.com/in-toto/attestation) — signed envelope and attestation format references; re-check exact revisions before Phase 20 implementation and Phase 22 RC.

These are living upstream documents. The links establish the planning baseline, not a promise that upstream behavior will remain unchanged through the 2.0 release.
