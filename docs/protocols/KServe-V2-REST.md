# KServe / Open Inference Protocol V2 — REST Profile

- Document ID: IG-PROT-001
- Version: 0.1.0-draft
- Status: DRAFT
- Upstream profile: https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/
- REST schema: https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md

## 1. Scope

The MVP implements the JSON-over-HTTP portion of Open Inference Protocol V2 (also known as KServe V2). gRPC, binary tensor extension and server-specific extensions are not part of MVP. The implementation must follow the upstream protocol specification rather than assume that all servers expose optional behavior.

## 2. Endpoint profile

Assuming configured base URL `https://host:port`:

| Operation | Method | Path |
|---|---|---|
| Server metadata | GET | `/v2` |
| Server liveness | GET | `/v2/health/live` |
| Server readiness | GET | `/v2/health/ready` |
| Model metadata | GET | `/v2/models/{model_name}` or `/v2/models/{model_name}/versions/{model_version}` |
| Model readiness | GET | `/v2/models/{model_name}/ready` or versioned equivalent |
| Inference | POST | `/v2/models/{model_name}/infer` or versioned equivalent |

The base URL may include a configured reverse-proxy path prefix. URL path components must be safely encoded; query strings and fragments are not part of the configured base URL contract. All protocol strings are case-sensitive; model names and versions must be preserved exactly.

## 3. Metadata interpretation

Server metadata contains server name, version and supported extensions where provided. Model metadata contains model name, optional versions, platform (informational), input tensors and output tensors. Each tensor signature contains name, datatype and shape. A shape dimension of `-1` indicates a variable-size dimension.

InferSeal must preserve the difference between:

- protocol-required fields;
- optional fields;
- missing fields that make a required check incomplete;
- vendor-specific extensions that InferSeal does not interpret.

Unknown extensions are retained as safe metadata or counted as unsupported; they must not be executed or treated as trusted instructions.

## 4. Health checks

The adapter requests server liveness and readiness and model readiness independently. It must validate HTTP status and JSON structure against the protocol. A live but not ready server is not reported as ready. A ready server with an unready selected model is not reported as a ready model. Health check states are separate checks in the coverage ledger.

## 5. Inference request/response

A V2 inference request includes `inputs` and may include request `id`, parameters and requested outputs. Each input includes `name`, `shape`, `datatype` and `data`. A successful response includes `model_name`, optional `model_version`, request `id` where applicable, and `outputs`; each output includes name, shape, datatype and data.

Tensor data is JSON array data in row-major order; upstream REST documentation permits natural multidimensional arrays or flattened one-dimensional representation. InferSeal must validate the supplied shape against the value count and preserve the declared representation where sent.

## 6. MVP tensor data profile

The implementation must publish an explicit datatype support table. Protocol metadata may describe datatypes that the MVP cannot safely construct or compare; metadata recognition does not imply request/response payload support. For each datatype it will define:

- whether it may be read from model metadata;
- whether JSON request values can be serialized portably;
- accepted Python JSON value kind;
- local validation rules;
- comparison semantics.

The MVP supports JSON-expressible scalar values for boolean, integer and FP32/FP64 numeric tensors, plus string/BYTES values only after the upstream representation is verified in contract tests. FP16/BF16 numeric equivalence is not promised in the MVP because the upstream REST specification notes representation/interoperability issues for explicit JSON values. Binary tensor transport is deferred. Unsupported types must produce an explicit unsupported-capability result, never silent coercion or a false PASS.

## 7. Error handling

A non-success HTTP response, malformed JSON, protocol error object, missing required response field, invalid tensor structure, unexpected model identity or timeout must be classified distinctly. Error body text is untrusted; it must be bounded and sanitized before being included in diagnostics.

## 8. Security profile

- HTTPS with certificate/hostname verification is required for non-loopback endpoints.
- Plain HTTP is permitted by default only for literal loopback targets (`localhost`, `127.0.0.1`, `::1`) and only without credentials. Remote cleartext HTTP is rejected in MVP.
- Credentials are attached only to the configured HTTPS origin.
- Cross-origin redirects are rejected.
- Redirects are not followed for inference POST requests.
- Request and response size limits apply before full buffering.
- No automatic inference retries.
- No server extension is executed or dynamically loaded.

## 9. Conformance strategy

Tests must use protocol fixtures and local HTTP servers for every defined endpoint, success/error response, missing field, malformed response, timeout, redirect and oversized body. Before each major release, the implementation must review the current upstream Open Inference Protocol specification and record any changes to paths, schemas, datatype definitions, extension semantics or optional behavior.
