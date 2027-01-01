# ADR-0024: Explicit KServe V2 REST Binary Tensor Data

- Status: ACCEPTED; IMPLEMENTED AND MERGED IN PR #20 (`02c2ffc`)
- Decision date: 2027-01-01

## Context

The shipped InferSeal 1.0.0 path uses KServe V2 REST JSON tensors and a dependency-free Python implementation. Larger payloads and datatypes such as FP16 or arbitrary BYTES need the standard KServe Binary Tensor Data Extension. Reinterpreting v1 target/suite objects or silently negotiating binary mode would change established request serialization and weaken reproducibility.

## Decision

1. Keep target v1 strictly JSON-only. Introduce target v2 with required `tensor_data_format="binary"`; no implicit negotiation or auto-fallback.
2. Keep the existing `TensorPayload` JSON datatype restrictions. Introduce `BinaryTensorPayload` as a subtype to allow FP16 and raw BYTES values without widening the legacy payload validator.
3. Keep suite v1 parsing and serialization unchanged. Introduce suite v2 with canonical base64 wrappers for arbitrary BYTES octets and explicit FP16/BF16 scalars; BF16 is reserved for the separate gRPC raw-content profile and does not widen the REST datatype allowlist.
4. Emit capsule v2 only for suites that require suite v2. Preserve the v1 capsule path for JSON-compatible suites and retain v1 load support. Capsule-v2 evidence hashes the actual source archive bytes.
5. Implement the standard KServe framing on the existing stdlib HTTP transport: one strict JSON header, exact `Inference-Header-Content-Length`, contiguous little-endian tensor segments in metadata order, no hidden retries or POST redirects.
6. Support numeric BOOL/INT/UINT/FP16/FP32/FP64 and BYTES encodings. BYTES uses a 4-byte unsigned little-endian length prefix per element. No padding or strides. Validate exact tensor sizes, shapes, bounds and trailing bytes. BF16 is not claimed for REST: the current REST type table omits it, whereas the gRPC proto explicitly assigns BF16 to raw contents; Phase 13 handles that transport-specific behavior.
7. Support mixed JSON and binary outputs as the protocol allows. Each output must declare exactly one of JSON `data` or `parameters.binary_data_size`.
8. Reuse existing request/response size bounds and apply a bounded element count during decode. Unknown fields, malformed lengths, invalid BOOL values, truncated/trailing data and model/request identity mismatches are protocol errors.
9. Keep the default installation free of new runtime dependencies. gRPC is a separate Phase 13 optional transport; detached signatures are Phase 14.
10. Do not bump package version or change release workflows/dependency locks in Phase 12. New target/suite/capsule schemas are additive; historical v1 schema resources remain byte-for-byte unchanged.

## Consequences

- Binary requests are deterministic across host platforms because encoding is explicit little-endian and row-major.
- Binary mode can represent FP16 and arbitrary BYTES without changing the JSON default. It requires `application/octet-stream`, exact `Content-Length` and `Inference-Header-Content-Length` response framing.
- Suite and capsule v2 add versioned evidence formats; v1 files retain their original behavior.
- Operators must opt in by selecting a target-v2 configuration and suite-v2 data when required.
- HTTP binary mode remains sequential, bounded, and one POST per inference attempt.


## Interoperability evidence qualification

Phase 12 local HTTP-socket fixtures validate exact request and response bytes, limits and failure cases. They are protocol conformance fixtures, not a claim of independent model-server interoperability. A separately implemented KServe-compatible inference server is tested in the cumulative Phase 15 integration gate after its image distribution and license terms are reviewed. No external vendor image was pulled for Phase 12.
