# Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| [0001](ADR-0001-python-floor.md) | CPython 3.11 floor; 3.11–3.15 candidate matrix | Accepted |
| [0002](ADR-0002-kserve-v2-rest.md) | KServe V2 HTTP/REST first | Accepted |
| [0003](ADR-0003-zero-runtime-dependencies.md) | Dependency-free base runtime; optional extras remain isolated | Accepted |
| [0004](ADR-0004-json-and-jsonl.md) | JSON config/policy and JSONL suites | Accepted |
| [0005](ADR-0005-three-state-gate.md) | PASS / FAIL / ERROR, fail closed | Accepted |
| [0006](ADR-0006-sequential-mvp.md) | Sequential MVP execution | Accepted |
| [0007](ADR-0007-framework-independence.md) | Never load or execute model artifacts | Accepted |
| [0008](ADR-0008-proof-carrying-receipt.md) | Coverage ledger and evidence receipt | Accepted in principle |
| [0009](ADR-0009-replay-capsule.md) | Portable deterministic replay capsule | Accepted |
| [0010](ADR-0010-contract-lock.md) | Contract Lock and Drift Sentinel | Accepted |
| [0011](ADR-0011-discover-to-contract.md) | Discover-to-contract bootstrap | Accepted |
| [0012](ADR-0012-differential-failure-atlas.md) | Differential Failure Atlas | Accepted |
| [0013](ADR-0013-proof-carrying-gate-receipt.md) | Policy gate, coverage ledger and offline-verifiable receipt | Accepted |
| [0013](ADR-0013-pypi-package-name.md) | Previous InferGate namespace proposal | Superseded |
| [0014](ADR-0014-unified-inferseal-identity.md) | Unified InferSeal product/package identity | Accepted |
| [0015](ADR-0015-tiered-release-cadence.md) | Fifth-patch milestone and mandatory major-release matrix | Accepted |
| [0016](ADR-0016-kserve-json-tensor-profile.md) | Strict KServe V2 JSON tensor datatype profile | Accepted |
| [0017](ADR-0017-sequential-benchmarking.md) | Sequential, budgeted client-observed benchmarking | Accepted |
| [0018](ADR-0018-bounded-cpython-support.md) | Bound CPython support to tested minors | Accepted; applied in published 1.0.0 |
| [0019](ADR-0019-python-cli-public-contract.md) | Freeze Python and CLI public contract for 1.x | Accepted; owner-ratified and effective in published 1.0.0 |
| [0020](ADR-0020-serial-apple-silicon-major-gate.md) | Keep all Apple Silicon coverage while serializing M1 runner allocation | Accepted with temporary non-blocking scope (owner-approved 2027-01-01; explicit GitHub-normalization re-entry trigger) |
| [0021](ADR-0021-runtime-parity-matrix.md) | N-way Runtime Parity Matrix from a verified replay capsule | Accepted; Phase 10 complete and PR #17 merged |
| [0022](ADR-0022-roadmap-to-1.5.0.md) | Cumulative feature roadmap and designated 1.5.0 milestone | Accepted for execution; owner-directed 2027-01-01 |
| [0023](ADR-0023-verification-profiles.md) | Deterministic verification profiles and honest coverage | Accepted for Phase 11 implementation; 2027-01-01 |
| [0024](ADR-0024-kserve-v2-rest-binary-tensor-data.md) | Explicit KServe V2 REST Binary Tensor Data | Accepted; implementation merged in PR #20; independent-server integration in Phase 15 |
| [0025](ADR-0025-roadmap-to-2.0.0.md) | Cumulative engineering roadmap to 2.0.0 with mandatory self-test | Accepted for execution planning; 2027-01-01 |
| [0026](ADR-0026-product-roadmap-governance.md) | Product vision, multi-horizon roadmap and requirements governance | Accepted for product planning; 2027-01-01 |
| [0027](ADR-0027-kserve-v2-grpc.md) | KServe V2 gRPC transport and optional dependency boundary | Accepted for Phase 13 implementation; 2027-01-01 |

ADR-0020's temporary exception remains active until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization, the full five-version native ARM64 lane passes, and a separate owner-approved policy PR changes the required matrix. Accepted in principle means the product direction is approved; the exact public schema/command contract remains subject to specification review and implementation tests. ADR-0010, ADR-0011 and ADR-0016 are fully accepted with Phase 3; ADR-0012 and ADR-0017 are fully accepted with Phase 4; ADR-0013 is accepted with Phase 5.
| [0028](ADR-0028-detached-evidence-signatures.md) | Detached DSSE/in-toto evidence signatures, Ed25519 and offline trust thresholds | Accepted for Phase 14 implementation; 2027-01-01 |
