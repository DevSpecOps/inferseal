# InferSeal Signature Features — Product Differentiators

- Document ID: IG-WOW-001
- Version: 0.1.0-draft
- Status: DIRECTION APPROVED IN PRINCIPLE

The goal is not to claim that no competitor has ever implemented any similar idea. The goal is to deliver a distinctive, coherent workflow that is unusually lightweight, portable, protocol-first and evidence-oriented. Before each major release, the competitive review must be refreshed against public and commercial product documentation.

## 1. Discover-to-Contract — turn an endpoint into a reviewed test project

**User experience:**

```text
inferseal discover --url https://staging.example --model credit-score --out ./inferseal/
```

InferSeal calls documented metadata/health GET endpoints and generates:

- `target.json` — the endpoint/model connection profile (no secret values);
- `contract.lock.draft.json` — the observed input/output signature;
- `suite.template.jsonl` — syntactically valid test-case scaffolding with required fields clearly marked;
- `DISCOVERY.md` — what was discovered, what is unknown, and what the operator must supply.

**Wow moment:** a developer does not have to hand-copy tensor names, types and shapes into config. The tool turns live metadata into a reviewable starting point in seconds.

**Non-negotiable guardrail:** the tool never invents expected outputs, valid business ranges or policy thresholds. By default it does not send inference requests. Generated artifacts are drafts and cannot silently become an approved gate.

**MVP:** yes.

## 2. Contract Lock + Drift Sentinel — detect a healthy endpoint that changed its contract

InferSeal freezes a canonical signature of model name/version and input/output tensor names, datatypes and shapes. Later checks compare live metadata with the approved lock.

The result is a semantic diff, not just a changed hash:

- input added/removed/renamed;
- output added/removed/renamed;
- datatype changed;
- rank changed;
- fixed dimension changed;
- fixed/dynamic dimension changed;
- model version changed;
- change that cannot safely be classified.

**Wow moment:** a deployment can be healthy at the HTTP layer and still be blocked because the serving contract changed unexpectedly.

**Guardrail:** unknown changes are not silently called compatible. The policy owner decides which change classes may be accepted. A gate never rewrites the lock.

**MVP:** yes.

## 3. Replay Capsule — a CI failure becomes a portable, reproducible artifact

A `.iscapsule` is a deterministic archive containing a selected test case (or a small selected set), approved expected outputs, the contract snapshot, relevant safe policy context, format manifest and hashes.

A developer can attach the capsule to a PR/CI artifact, validate it offline, and replay it against a different endpoint:

```text
inferseal capsule export --report report.json --case-id credit-042 --out credit-042.iscapsule
inferseal capsule verify credit-042.iscapsule
inferseal replay credit-042.iscapsule --config candidate.json
```

**Wow moment:** the failure is no longer tied to an ephemeral runner, virtual environment or original project checkout. The reproducer travels with the bug.

**Guardrails:** only explicitly supplied test vectors are included by default. No credentials, environment-variable values or live traffic are captured. Capsule contents are treated as untrusted input. Hashes provide integrity consistency, not creator authenticity.

**MVP:** yes, constrained to explicit suite cases; production traffic capture is out of scope.

## 4. Proof-Carrying Gate Receipt — every PASS says exactly what it checked

Each gate produces a versioned receipt with:

- PASS/FAIL/ERROR outcome;
- required-check inventory and coverage accounting;
- per-check state and safe diagnostic;
- hashes of policy, suite and contract inputs;
- target model/protocol metadata and safe run parameters;
- warnings, unsupported capabilities and not-run reasons;
- report/canonicalization version.

`inferseal verify report.json` validates the receipt offline.

**Wow moment:** instead of a green CI tick with an opaque log, a team gets a portable record of the actual checks and artifacts behind the decision. A missing required check cannot hide behind an overall PASS.

**Guardrails:** the receipt proves neither universal model correctness nor endpoint honesty. SHA-256 hashes are not digital signatures. Signing/attestation is deferred until key ownership and trust roots are designed.

**MVP:** yes.

## 5. Differential Failure Atlas — explain where baseline and candidate diverge

Run the same suite against baseline and candidate endpoints. Report:

- test cases that changed outcome;
- output tensors that appeared/disappeared;
- datatype/shape changes;
- maximum absolute and relative deltas;
- index/path of largest differences;
- first N bounded mismatch examples;
- stable classification of observed divergence.

**Wow moment:** instead of `candidate accuracy dropped` or `test failed`, the developer sees which case, output and tensor element changed, with a portable reproducer.

**Guardrail:** InferSeal reports observed differences; it does not pretend to know the causal reason for a change. It is not ground-truth classification/regression evaluation and does not compute ROC-AUC/F1 from labels in MVP.

**MVP:** yes, two endpoints.

## 6. Runtime Parity Matrix — compare one model contract across a fleet

Phase 10 is implemented and merged on `main`: replay one verified capsule against 2–8 explicitly named endpoints (for example CPU and GPU, two serving runtimes, staging and production) and produce an all-unordered-pairs parity matrix. The `inferseal parity` command and additive `compare_capsule_matrix` API are not included in the published PyPI `1.0.0` package yet.

The matrix identifies which endpoint pairs diverge, where tensor values diverge and whether their signatures differ. Reports include endpoint metadata and conditions so hardware/backend changes are not hidden.

**Wow moment:** portability and numerical consistency can be checked across runtime/hardware combinations with one suite, without installing the model frameworks in the verification client.

**Guardrail:** no claim of bitwise equality unless the test's explicit policy requires it; floating-point runtime differences are evaluated under declared tolerances.

**Status:** Phase 10 implementation complete and merged in PR #17; the published 1.0.0 artefacts remain immutable and contain only two-endpoint `compare`. The N-way capability is planned for the cumulative 1.5.0 release.

## 7. Verification Profiles with honest budgets

Phase 11 (1.1.0 engineering checkpoint): predefined `smoke`, `standard` and `deep` profiles with request/time budgets. Any selection must be deterministic and reported with selected/total case counts and coverage. No hidden random sampling and no profile may claim full coverage when it ran only a subset.

**Wow moment:** teams can choose a fast PR gate and a deeper pre-release gate while understanding the exact coverage sacrificed.

**MVP:** no.

## 8. Counterexample Shrinker — find a smaller failing tensor case

Post-MVP research candidate: given a failing explicit fixture and a user-approved deterministic simplification strategy (for example remove selected optional inputs, reduce a batch dimension, or replace selected numeric slices with declared neutral values), attempt to produce a smaller valid test case that preserves the same failure predicate.

**Wow moment:** a large regression vector can be reduced to a compact reproducer that is easier to inspect and share.

**Guardrails:** never assume that zero is semantically neutral; never mutate production data; only operate on an explicit capsule/fixture copy; record every transformation; stop on strict request/time budgets; do not claim feature attribution or causal importance. This is an experimental feature and requires a separate ADR before implementation.

**MVP:** no.

## Product signature

The strongest differentiator is the complete chain:

`discover -> contract lock -> golden tests -> differential atlas -> replay capsule -> evidence receipt -> offline verify`

This is the product experience InferSeal should become known for: no heavy runtime stack, no hosted dependency, no mystery PASS, and no lost regression reproducer.


## Verification Profiles — Phase 11

The Phase 11 development branch adds deterministic suite slicing through existing case labels and explicit case IDs. The new input and output schemas record the exact selected/omitted cases, selection reasons, coverage, request multiplier, actual inference attempts and `NOT_RUN` cases. A gate profile must carry its own explicit coverage floor; incomplete or over-budget work cannot pass. The implementation is additive and is not included in the published 1.0.0 package. Full semantics and limits are documented in [VERIFICATION_PROFILES.md](VERIFICATION_PROFILES.md).
