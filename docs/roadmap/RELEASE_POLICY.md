# InferSeal Release Policy — Product Lifecycle

- Document ID: IG-RELEASE-POLICY-001
- Version: 1.0.0
- Status: Consolidated policy map; subordinate to accepted release ADRs and workflow enforcement

## 1. Authority

This document summarizes the release model for product planning. The executable release validator and accepted ADRs remain authoritative. If this summary conflicts with a workflow or accepted ADR, stop and resolve the discrepancy through an owner-approved change; do not use this document to bypass a gate.

## 2. Immutable baseline

- Published `inferseal==1.0.0`, tag `v1.0.0`, wheel and sdist remain immutable.
- 1.x public Python API/signatures, CLI options/defaults/exit codes, dataclass semantics and existing v1 schemas are frozen under ADR-0019.
- The 1.x baseline declares CPython `>=3.11,<3.16` and zero mandatory runtime dependencies.

## 3. Existing 1.x stable channels

Follow ADR-0015:

- The first public `0.x` release exception was exactly `0.5.0`; no other `0.x` tags are eligible.
- From `1.x` onward, fifth-patch milestones `vX.Y.5`, `vX.Y.10`, `vX.Y.15`, etc. use the required single-platform regression, static/security and package gates.
- Major releases `vX.0.0` require all 25 mandatory OS/CPU/CPython configurations for the declared support set, plus baseline quality/security/package/provenance validation.
- Apple Silicon remains a distinct optional/non-blocking manual lane under ADR-0020 until its explicit re-entry conditions and owner-approved policy change are met.

The cumulative 1.5.0 plan defines a one-time designated feature-milestone exception that requires its own narrow release-validator/workflow update and full 25-configuration matrix. It does not grant blanket permission for arbitrary minor tags. See ADR-0022 and the detailed 1.5.0 plan.

## 4. 2.0.0 release gate

In addition to the complete then-supported major-release matrix and all regular gates, 2.0.0 requires:

- Phase 16 architecture, API/CLI/schema and migration closure before implementation;
- all 2.0 MUST requirements verified or explicitly removed from scope through an owner-approved decision before implementation freeze;
- documented threat model, compatibility statement, deprecation and migration guides;
- base and each optional-extra clean-install validation;
- independent interoperability across every supported transport;
- three consecutive successful end-to-end dogfood runs from clean installed artifacts; a failure resets the counter;
- exact RC artifact hashes, SBOM/dependency inventory and available publisher provenance/attestation checks;
- no unresolved critical/high security finding without an explicit owner-approved mitigation;
- separate explicit publication authorization after exact-candidate verification.

A missing or unavailable mandatory job is not a pass. A source-tree test cannot substitute for a clean installed package. A mock cannot substitute for an independent server in the interoperability gate.

## 5. 2.x and later

Every stable 2.x release must pass the regular PR regression/static/security/package gates and the declared supported-platform test contract. Major releases repeat the full matrix and forward-compatibility review. Fifth-patch channel behavior remains governed by ADR-0015 unless superseded by a future owner-approved release ADR. No new release channel is inferred from this roadmap.

## 6. Exact artifact discipline

All release proof is tied to exact source commit, version, tag, wheel/sdist hashes, dependency inventory and test results. Release notes and user-facing statements must distinguish code merged, locally verified, hosted validated, released and independently attested. Do not claim a release before the published files and attestations are verified.
