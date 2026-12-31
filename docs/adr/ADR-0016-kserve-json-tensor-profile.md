# ADR-0016: KServe V2 JSON Tensor Support Profile

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

Open Inference Protocol V2 REST carries inference requests and responses as JSON. Its tensor datatype inventory is broader than can be transported and compared portably with ordinary JSON values. In particular, FP16/BF16 do not have a standard explicit JSON numeric representation across serving backends. Server metadata recognition alone must not imply that InferSeal can safely construct or compare values for a datatype.

## Decision

The initial explicit JSON payload profile supports:

- `BOOL`: JSON booleans only; integers 0/1 are not accepted as booleans.
- `UINT8`, `UINT16`, `UINT32`, `UINT64`: JSON integer values in the exact unsigned range.
- `INT8`, `INT16`, `INT32`, `INT64`: JSON integer values in the exact signed range.
- `FP32`, `FP64`: finite JSON numeric values; booleans are not numeric tensor values. FP32 values outside its finite maximum are rejected.
- `BYTES`: UTF-8 JSON strings as the REST representation.

`FP16`, `BF16`, unknown/vendor-specific datatypes, binary tensor extension values and other unlisted encodings are unsupported by the initial JSON payload profile. The implementation returns a typed unsupported-capability diagnostic; it never silently coerces the data. A server may still advertise such a datatype in metadata, but an explicit golden case using it cannot pass local payload validation.

Tensor arrays must be rectangular when nested. Flat row-major arrays and natural multidimensional arrays are accepted when element count matches shape. Non-finite JSON numbers, ragged arrays, data/type mismatches and integer overflows are rejected. Numeric output comparison uses the configured formula `abs(actual - expected) <= atol + rtol * abs(expected)`.

Inference POST requests are explicit and sequential. InferSeal sends each selected case once, never retries a POST, never follows a POST redirect, and applies the configured request/response size bounds. Discovery remains GET-only.

## Consequences

- The public JSON Schema for golden-suite tensors lists the exact supported datatype allowlist.
- Metadata tensors may describe unsupported datatypes, but an actual payload using them fails closed with `CAPABILITY_UNSUPPORTED`.
- Extending the datatype set requires upstream protocol review, contract tests and a versioned specification change.
- No model artifacts, tensor binary extension payloads, or backend-specific coercion code is loaded or executed.

## Upstream references

- Open Inference Protocol V2 REST specification: https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md
- KServe V2 protocol guide: https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/
