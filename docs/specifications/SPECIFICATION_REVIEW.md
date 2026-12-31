# InferSeal Specification Review Register

- Document ID: IG-REVIEW-001
- Version: 0.1.0-draft
- Status: REVIEW REQUIRED BEFORE IMPLEMENTATION

This register separates decisions already accepted at the product-direction level from detailed engineering parameters that must be pinned before they become public contracts.

## Accepted direction

- Python >=3.11.
- Zero runtime dependencies / Python Standard Library only.
- KServe / Open Inference Protocol V2 HTTP/REST first.
- JSON configuration, policy and reports; JSONL golden suites.
- Framework-independent; do not load, deserialize or execute model artifacts.
- Sequential MVP execution; no automatic inference POST retries.
- PASS / FAIL / ERROR with required-check coverage and fail-closed behavior.
- The five MVP differentiators listed in `WOW_FEATURES.md`.

## Detailed design decisions to close before implementation

| ID | Topic | Proposed resolution | Closure evidence |
|---|---|---|---|
| SR-01 | Tensor datatype support | Publish a strict allowlist for JSON scalar representations; initially BOOL, integer types, FP32/FP64 and BYTES strings where confirmed by protocol fixtures. FP16/BF16 and binary transport remain unsupported for golden numeric comparison in MVP. | Datatype matrix and KServe conformance tests. |
| SR-02 | Numeric comparison | Integers exact; floating values use `abs(a-e) <= atol + rtol*abs(e)`; reject non-finite values in test JSON; structural mismatch is never hidden by tolerance. | Boundary test vectors. |
| SR-03 | Percentiles | Median as P50; P95/P99 nearest-rank; warnings for low sample counts; record algorithm ID. | Known-sample table tests. |
| SR-04 | Cleartext HTTP | Permit only literal loopback hosts without credentials; require HTTPS for any non-loopback target. | URL policy and transport tests. |
| SR-05 | Contract change classification | Conservative classifier: signature changes are breaking or unclassified unless a documented rule proves compatibility; policy explicitly controls allowed classes. | Compatibility truth table. |
| SR-06 | Coverage ledger | Build expected check inventory from policy/capabilities before execution; every expected check receives exactly one state. | No-vacuous-PASS and duplicate-ID tests. |
| SR-07 | Receipt integrity | Hash canonical inputs and report sections; explicitly no signature/authorship claim in MVP. | Offline verify tests and security documentation. |
| SR-08 | Capsule determinism | ZIP_STORED, sorted member paths, fixed timestamp, normalized permissions and canonical JSON/JSONL members. | Byte-for-byte repeatability tests. |
| SR-09 | Resource limits | Define conservative defaults and hard ceilings for input file, JSONL line, case count, tensor elements, request/response bytes, archive expansion and benchmark requests. | Boundary and resource tests. |
| SR-10 | Public API stability | API is provisional in 0.x; freeze named public objects and compatibility policy before 1.0. | API review and compatibility tests. |

## User scope approval gate

Before implementation, approve or amend:

1. The MVP feature set in Product Spec sections 6–7.
2. The five MVP differentiators in `WOW_FEATURES.md`.
3. The post-MVP deferral of Runtime Parity Matrix, budget profiles, gRPC and binary tensor transport.
4. The security/privacy boundaries and PASS/FAIL/ERROR semantics.

After approval, detailed resolutions SR-01 through SR-10 can be closed through implementation design and tests without reopening the product scope unless a material trade-off is discovered.
