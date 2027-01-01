# InferSeal 2.x Roadmap — Operational Maturity

- Document ID: IG-ROADMAP-2X-001
- Version: 1.0.0
- Status: Planned candidate portfolio; not release commitments

## Entry condition

This roadmap begins only after InferSeal 2.0.0 is released and its support/maintenance baseline is established. It assumes the 2.0 transport conformance model, declarative plans, evidence trust policy and migration contracts are stable. If 2.0 exit evidence does not establish those foundations, 2.x candidates must be re-scoped rather than worked around.

## 2.1 — Operator experience and integration

**Problem:** a technically correct verifier still needs low-friction use in routine CI and incident investigation.

Candidate scope:
- consistent machine-readable CLI summaries and stable CI annotations;
- plan/report explainability and safe diagnostics bundles;
- improved examples, onboarding, configuration validation and migration guidance;
- local support bundle export with strict redaction and bounded size;
- integration adapters for common pipeline environments where the contract remains simple and testable.

Acceptance direction: a new user completes documented install → validate → run → inspect → offline verify journey without a hosted account; pipeline integrations do not change verification semantics; all reports are redacted and versioned.

## 2.2 — Evidence lifecycle and trust operations

**Problem:** teams need to manage local evidence and trust policy over time without weakening the offline verifier.

Candidate scope:
- local evidence catalog/index and deterministic lookup;
- retention, archive and export rules with explicit deletion semantics;
- trust-key rotation and operator-supplied revocation state;
- signer role policies and auditable trust-bundle updates;
- evidence relationship views across plans, runs and artifacts.

Acceptance direction: trust updates are explicit, reviewable and rollback-resistant; offline verification remains possible with a pinned trust bundle; evidence lifecycle operations never mutate signed content silently.

## 2.3 — Advanced verification and measured efficiency

**Problem:** larger and more complex inference systems require deeper regression insight without uncontrolled request volume.

Candidate scope:
- richer differential diagnostics and regression grouping;
- repeatable test selection based on explicit policy labels and historical evidence, with no hidden sampling;
- measured parser/report/verification performance improvements;
- explicit opt-in concurrency only when its impact on determinism, server load and budget accounting is fully specified;
- better support for long-running but bounded verification sessions.

Acceptance direction: every optimization is compared to a reproducible baseline; outcome semantics and request ceilings are unchanged; partial coverage remains visible; concurrency never becomes an implicit default.

## 2.4 — Reviewed adapters and constrained extensibility

**Problem:** users may need additional serving protocols or organization-owned adapters.

Candidate scope:
- additional built-in transport adapters;
- a constrained, versioned adapter contract or SDK;
- compatibility checks, adapter conformance fixtures and supply-chain policy;
- explicit opt-in loading only after the security design is accepted.

Acceptance direction: one shared conformance suite proves domain-level equivalence; unsupported capabilities fail closed; adapter identity and version are included in evidence; base installation does not load arbitrary code.

## Candidate graduation checklist

A candidate can move into an approved release scope only after:

1. A user problem and intended workflow are documented.
2. A product RFC compares at least one simpler alternative.
3. Functional and NFR IDs, priority, target version and dependencies are assigned.
4. Architecture and data-flow changes are reviewed.
5. Threat model, privacy and optional-dependency impact are assessed.
6. Measurable acceptance tests and independent interoperability expectations are defined.
7. Migration, compatibility, deprecation and rollback plans are specified.
8. The owner approves the scope and roadmap version.

No release date is assigned by this candidate document.
