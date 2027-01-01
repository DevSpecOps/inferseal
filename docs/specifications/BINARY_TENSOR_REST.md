# KServe V2 REST Binary Tensor Data

- Document ID: IG-BINARY-REST-001
- Version: 1.0.0
- Status: PHASE 12 IMPLEMENTATION SPECIFICATION (development-only; not in PyPI 1.0.0)
- Related ADR: [ADR-0024](../adr/ADR-0024-kserve-v2-rest-binary-tensor-data.md)
- Roadmap: [Cumulative roadmap to 1.5.0](ROADMAP_TO_1.5.0.md)

## Purpose and compatibility boundary

Phase 12 adds the KServe V2 REST Binary Tensor Data Extension as an explicit transport option. It does not replace JSON REST. `target.v1` remains JSON-only, the existing `suite.v1` loader continues to use `TensorPayload`, and all published v1 capsule/report schemas remain unchanged. Binary configuration is represented by `target.v2`; binary-capable test data is represented by `suite.v2`; replay evidence uses `capsule.v2` when required.

The default installation remains Python standard-library only. The existing JSON target, suite and capsule paths remain the default. No protocol inference, automatic fallback or hidden encoding conversion is permitted.

## Target v2 opt-in

A target v2 document uses the same KServe V2 REST endpoint and existing bounded HTTP/auth/TLS settings as target v1, plus the required field:

```json
{
  "schema_version": "inferseal.target.v2",
  "protocol": "kserve-v2-rest",
  "base_url": "https://inference.example",
  "model_name": "model",
  "tensor_data_format": "binary"
}
```

Only the exact literal `binary` is accepted. Unknown keys remain rejected. The historical `load_target_config` and target-v1 mapper remain v1-only; the CLI uses the additive transport-aware loader to accept either version. Target v1 never upgrades itself based on input tensor values or a server response.

## Binary-capable tensor data

The existing immutable `TensorPayload` remains the JSON-profile value type. `BinaryTensorPayload` is an additive subtype used by suite v2 and binary transport. It permits FP16 and raw `bytes` elements for datatype BYTES; all existing REST JSON datatypes remain available. A JSON target explicitly rejects `BinaryTensorPayload` rather than emitting base64 objects or silently switching content type. The REST profile does not claim BF16 support: the current Open Inference Protocol REST datatype table omits BF16, while the gRPC proto explicitly requires raw BF16 content; BF16 is therefore reserved for Phase 13 gRPC.

Suite v2 is JSONL with the same case structure and labels as suite v1, but has the header `inferseal.suite.v2`. BYTES elements containing arbitrary octets are represented as canonical base64 JSON objects:

```json
{"base64":"AP8Q"}
```

The decoder accepts only an object containing exactly the `base64` key, validates ASCII/base64 strictly, and checks canonical re-encoding. Plain UTF-8 BYTES strings are accepted and normalized to their UTF-8 octets in memory; fingerprints/capsules serialize these bytes canonically as base64. FP16 values are JSON numeric scalars in the suite file and become 16-bit binary values only at the transport boundary. The binary target fingerprint uses `target-fingerprint.v2` and binds `tensor_data_format`; the historical v1 fingerprint document and digest are unchanged. No base64 representation is placed on the wire for binary tensor data.

## KServe request framing

For an explicit binary target, the client serializes each input tensor as one contiguous little-endian segment and emits its metadata in the JSON header:

- `name`, `datatype`, `shape` remain ordinary KServe tensor metadata;
- `parameters.binary_data_size` is the exact byte length of that input tensor segment;
- the request root sets `parameters.binary_data_output=true` to request binary output tensors;
- optional requested-output selection remains in the normal `outputs` array;
- `Inference-Header-Content-Length` is the exact UTF-8 JSON-header byte length;
- the HTTP body is the JSON header immediately followed by binary tensor segments in input order;
- `Content-Length` covers the complete concatenated body and is handled by the HTTP implementation.

The transport keeps one inference POST per case, no retries, no redirect following for POST and no concurrent reordering. Existing request-size limits cover the JSON prefix and every binary segment together.

## Encoding rules

All numeric data is contiguous, little-endian, row-major, with no stride or padding. Supported formats use standard fixed-width representation:

| KServe datatype | Wire representation |
|---|---|
| BOOL | One byte, exactly `0x00` or `0x01`. |
| INT8 / UINT8 | One signed/unsigned byte. |
| INT16 / UINT16 | Little-endian 16-bit integer. |
| INT32 / UINT32 | Little-endian 32-bit integer. |
| INT64 / UINT64 | Little-endian 64-bit integer. |
| FP16 | IEEE 754 binary16, little-endian. |
| FP32 | IEEE 754 binary32, little-endian. |
| FP64 | IEEE 754 binary64, little-endian. |
| BYTES | For each element, a 4-byte unsigned little-endian byte length followed by exactly that many raw bytes. Python strings are encoded as strict UTF-8. |

The encoder validates element count, shape, integer ranges, finite floating-point values, BOOL domain, per-segment limits and total request limits before opening the HTTP connection. It does not use native host endianness or alignment.

## Response framing and mixed outputs

The response requires `Content-Type: application/octet-stream`, an exact `Content-Length` matching the complete body and a valid `Inference-Header-Content-Length`. The response is split using the latter header. The prefix must be strict UTF-8 JSON; the remaining bytes are assigned sequentially to each output that declares `parameters.binary_data_size`. The response parser accepts ordinary JSON `data` outputs alongside binary outputs as the protocol permits. The current public inference method requests all outputs as binary and does not yet expose per-output format selection. A single tensor may not declare both forms, and FP16 must use a binary segment rather than JSON values.

The parser verifies model name, requested model version when configured, request ID, output metadata, datatype, shape, tensor byte count, BYTES element framing and duplicate output names. It rejects missing/invalid header lengths, truncated segments, invalid BOOL bytes, malformed BYTES prefixes, over-limit shapes, unknown fields and any unclaimed trailing binary bytes. There is no JSON fallback after binary mode is selected.

## Replay capsule v2

A suite containing FP16, BF16 or raw BYTES values uses suite-v2 serialization and an explicit capsule-v2 manifest. BF16 is a suite-v2 value available to the Phase 13 gRPC raw-content transport only; the REST binary adapter rejects BF16 inputs and outputs even though the shared low-level raw codec can encode its bytes for gRPC. A suite containing only v1-compatible JSON tensor values continues to produce a v1 capsule using the legacy serialization path. Capsule-v2 loading preserves the SHA-256 digest of the original archive; it does not report the digest of a temporary compatibility representation. Existing v1 capsules remain readable and retain their original manifest/schema contract.

The capsule content hash covers the canonical suite JSONL representation (including canonical base64 values), contract lock, policy and the rest of the existing manifest-bound archive contents. Binary mode does not weaken capsule integrity checks. The manifest's new schema is `inferseal.capsule.v2`; this is a format version, not a claim of cryptographic authenticity or signature verification.

## Resource and security limits

- Total request and response bytes remain controlled by the target's existing configured maximums.
- The binary decoder applies a maximum element count before expanding values.
- BYTES values are length-checked before slicing or allocating; unclaimed bytes are rejected.
- Integer conversions are range checked; BOOL accepts only zero and one; floating-point non-finite values are rejected by the domain model.
- No automatic fallback, retries, or content-type negotiation that silently changes data representation is allowed.
- Raw tensors are already part of local test-case objects; generated reports continue to follow the existing redaction/omission policy and do not echo arbitrary response bodies.
- No runtime dependency is introduced.

## Interoperability evidence status

The Phase 12 tests use a real local HTTP socket fixture that validates exact request bytes and response framing. This proves the client/transport behavior against the documented wire contract, but it is not claimed as an independently implemented inference-server interoperability test. The independent-server smoke is reserved for the cumulative Phase 15 integration gate. The available local Docker inventory did not contain a verified KServe V2 binary-capable server; an NVIDIA Triton NGC image was not pulled because the [NGC catalog](https://catalog.ngc.nvidia.com/orgs/nvidia/-/containers/tritonserver) states that pulling/using the image accepts vendor EULA/product terms, which have not been reviewed/authorized in this task.

## Out of scope

KServe V2 gRPC is Phase 13. Detached DSSE/in-toto signatures are Phase 14. Generic protocol adapters, arbitrary binary payload formats, compression, sparse tensors, BF16-over-REST and non-standard tensor strides are not part of Phase 12. The official KServe REST extension documentation describes the binary framing and native-width little-endian segments; the separate Open Inference Protocol gRPC proto explicitly specifies raw FP16/BF16 contents. See [KServe Binary Tensor Data Extension](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol/binary-tensor-data-extension), [REST specification](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md) and [gRPC proto](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_grpc.proto).
