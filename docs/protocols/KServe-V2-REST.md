# KServe / Open Inference Protocol V2 — REST Profile

- Document ID: IG-PROT-001
- Version: 0.1.0-draft
- Status: IMPLEMENTATION PROFILE — pre-RC upstream review reconfirmed 2026-12-31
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

Server metadata contains server name, version and supported extensions where provided. Model metadata contains model name, optional versions, platform (informational), input tensors and output tensors. Each tensor signature contains name, datatype and shape. A shape dimension of `-1` indicates a variable-size dimension. The V2 REST URL may omit the model version; in that case version selection is delegated to the serving implementation's default policy. For reproducible release verification, operators SHOULD pin `model_version` in the target where available and freeze a matching contract lock. An unversioned target does not guarantee that a later server run will select the same deployed revision.

InferSeal must preserve the difference between:

- protocol-required fields;
- optional fields;
- missing fields that make a required check incomplete;
- vendor-specific extensions that InferSeal does not interpret.

Unknown extensions are retained as safe metadata or counted as unsupported; they must not be executed or treated as trusted instructions.

## 4. Health checks

The adapter requests server liveness, server readiness and selected-model readiness independently. HTTP status is always evaluated: `200` is a positive probe; a `4xx` is a negative probe; a `5xx` is an execution/protocol error rather than proof of a negative readiness state. Redirects are resolved by the transport under the same-origin rule before the final status is evaluated.

Health response bodies differ across protocol documentation and implementations. The current KServe website documents JSON bodies (`live` for server liveness, `ready` for server readiness and `{name, ready}` for model readiness). The Open Inference Protocol REST prose has historically used `live` for server readiness too. Its OpenAPI file does not describe health response bodies, while Triton's official quickstart shows an empty `text/plain` body and says the HTTP status is authoritative. InferSeal therefore accepts an empty health body and uses the HTTP status, or validates a non-empty JSON object. For server readiness it accepts `ready` (current KServe website) and the historical `live` spelling; if both appear they must agree. For server liveness it validates `live`; for model readiness it validates `ready` and the matching `name`. A non-empty non-JSON body is rejected. A JSON `false` produces a negative check even when the status is 200; a contradictory success field on a non-200 response is not used to turn the probe into PASS.

A live but not ready server is not reported as ready. A ready server with an unready selected model is not reported as a ready model. Health check states are separate entries in the coverage ledger.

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

The implemented JSON value allowlist is `BOOL`, `UINT8`, `UINT16`, `UINT32`, `UINT64`, `INT8`, `INT16`, `INT32`, `INT64`, `FP32`, `FP64` and `BYTES` represented as UTF-8 JSON strings. Boolean values are exact booleans; integer values are exact integers in range; FP32/FP64 values must be finite JSON numbers and booleans are rejected. FP32 values outside the finite FP32 range are rejected. FP16/BF16 are not included in the target-v1 JSON profile because the upstream REST specification has no portable explicit JSON representation for them. Unknown/vendor-specific types remain unsupported in JSON mode. Metadata may still describe such datatypes, but using one in a JSON golden payload yields a typed unsupported-capability result rather than coercion or a false PASS. The separate, explicit target-v2 binary REST profile is specified in [BINARY_TENSOR_REST.md](../specifications/BINARY_TENSOR_REST.md); it supports documented FP16 binary data. BF16 is reserved for the gRPC raw-content contract in Phase 13. See ADR-0016 for the v1 JSON profile.

## 7. Error handling

A negative health status (`4xx`), server error (`5xx`), malformed JSON, protocol error object, missing required metadata field, invalid tensor structure, unexpected model identity or timeout must be classified distinctly. Error body text is untrusted; it is bounded by the transport and is not copied into ordinary reports or diagnostics. Metadata JSON must be strict UTF-8, reject duplicate object keys and non-finite numbers, and fit the configured response-byte limit.

## 8. Security profile

- HTTPS with certificate and hostname verification is required for non-loopback endpoints.
- Plain HTTP is permitted by default only for literal loopback targets (`localhost`, `127.0.0.1`, `::1`) and only without credentials. Remote cleartext HTTP is rejected in MVP.
- `auth_env` names an environment variable whose value is the complete HTTP `Authorization` field value (for example `Bearer <token>`). The value is never copied into `TargetConfig`, logs, output, reports or errors. Control characters, non-ASCII header bytes and values over 8192 bytes are rejected.
- Credentials are attached only to the configured HTTPS origin. Environment proxies are not used implicitly by the direct Standard Library transport.
- Same-origin GET redirects may be followed up to three hops. Cross-origin, scheme-changing, credential-bearing or malformed redirect targets are rejected before another request is sent. The Authorization value is never sent to a different origin.
- Discovery exposes GET only and never sends an inference POST. The explicit `test` operation uses the same bounded transport's JSON POST path. Each case is sent once; POST redirects are returned as protocol/HTTP errors, never followed, and no retry is attempted.
- Response size limits apply before full buffering. Compressed response bodies are not accepted in the initial JSON profile.
- No automatic retries.
- No server extension is executed or dynamically loaded; extension names are treated as untrusted descriptive metadata only.

## 9. Conformance strategy

Tests must use protocol fixtures and local HTTP servers for every defined endpoint, success/error response, missing field, malformed response, timeout, redirect and oversized body. Before each major release, the implementation must review the current upstream Open Inference Protocol specification and record any changes to paths, schemas, datatype definitions, extension semantics or optional behavior.


## 10. Upstream conformance review — 2026-12-31

The implementation profile was cross-checked against the current KServe website and the Open Inference Protocol REST specification on 2026-12-31:

- KServe V2 endpoint list and JSON response examples: <https://github.com/kserve/website/blob/main/docs/concepts/architecture/data-plane/v2-protocol/v2-protocol.md>.
- OpenAPI endpoint/schema definitions: <https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/open_inference_rest.yaml>.
- Protocol prose: <https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md>.
- Triton HTTP health behavior (HTTP 200 and empty `text/plain` body): <https://github.com/triton-inference-server/server/blob/main/docs/getting_started/quickstart.md>.
- KServe required API historical health semantics (status code as boolean, empty body): <https://github.com/kserve/kserve/blob/master/docs/predict-api/v2/required_api.md>.

The main documentation conflict is the server readiness JSON key (`ready` on the current KServe website versus historical `live` in Open Inference protocol prose). The transport accepts either exact boolean field for server readiness and rejects disagreement. Empty health bodies remain supported because real compatible Triton deployments use status-only probes. Discovery never issues the inference `POST` endpoint.


## 11. Contract and JSON golden execution profile

The Phase 3 implementation adds an explicit `inferseal.contract-lock.v1` document and `contract freeze`/`contract diff` commands. Signature tensor arrays are sorted by name for fingerprint stability. Compatible, additive, breaking and unclassified changes use the rules in ADR-0010. A lock is never updated as a side effect of discovery, diff or a test run.

Golden cases are loaded from strict versioned JSONL. Input tensors are checked against model metadata before POST. Output model identity, request ID, names, datatypes, shape, element count and JSON value types are validated. Expected-output comparisons apply the test-case tolerance formula. Missing expected outputs are not guessed; those cases validate response structure only and explicitly state that numeric comparison was not performed.

## 12. Real-server interoperability smoke test

A real compatibility smoke test was executed on 2026-12-31 using **MLServer 1.7.1** on CPython 3.11, bound only to `127.0.0.1`. The model was a metadata-only test class whose `load()` method performed no artifact I/O and whose `predict()` method wrote a sentinel file and raised an error. The model metadata was configured explicitly in a temporary directory outside the repository. MLServer's `parallel_workers` was set to `0` to avoid its optional process-worker path in this test environment.

InferSeal ran:

```console
python -m inferseal discover --target /tmp/inferseal-mlserver-target.json --contract-out /tmp/inferseal-mlserver-contract.json
```

Result: all five discovery checks passed (`server.live`, `server.ready`, `server.metadata`, `model.ready`, `model.metadata`); the generated artifact had `status: DRAFT`, a canonical SHA-256 fingerprint, and no expected outputs. The MLServer access log contained five GET requests and no POST request. The `predict()` sentinel file was absent. The temporary server and test virtual environment are not project dependencies and were not committed.

This is one real-server interoperability smoke test, not a substitute for the complete multi-server/platform matrix planned for major-release validation.


## 13. Upstream compatibility review — 2026-12-31; final Pre-RC recheck 2027-01-01

The V2 REST adapter was checked against the current Open Inference Protocol REST specification and KServe V2 protocol guide on this date. The implemented HTTP routes and inference request/response field requirements are consistent with the V2 protocol profile. Health response-body variants remain intentionally tolerant only for documented server-ready spellings (`ready` and historical `live`), while HTTP status is always authoritative. Unknown model metadata extensions remain descriptive input and are never executed.

References:

- <https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md>
- <https://kserve.github.io/website/latest/modelserving/data_plane/v2_protocol/>

The final Pre-RC recheck on 2027-01-01 consulted the current KServe V2 guide and the upstream Open Inference Protocol repository. The six REST endpoint patterns and optional model-version path behavior remain unchanged; the upstream repository's `main` currently resolves to `d49cc23f89d709d87b210ef9449e273ae243984e` (2025-05-12). The current KServe guide still distinguishes the HTTP/REST and gRPC interfaces and documents an extension mechanism. InferSeal's published support remains the bounded JSON-over-HTTP client profile described above; it does not claim gRPC, binary tensor or arbitrary vendor-extension execution. Its health-body compatibility behavior is unchanged. No source/schema change is required. Re-run this upstream review before every major release candidate and record protocol changes, deprecations, security advisories and compatibility gaps in the major-release checkpoint.


## Phase 12 forward-compatibility check — 2027-01-01

The official KServe Binary Tensor Data Extension documentation specifies little-endian, row-major, contiguous tensor segments; `Inference-Header-Content-Length` for the JSON prefix; `Content-Length` for the entire body; and `binary_data_size` for individual binary inputs/outputs. The examples identify `application/octet-stream`, support mixed JSON/binary response outputs, and describe FP16 as a native 16-bit binary representation. InferSeal therefore validates all three framing/content headers and refuses FP16 when a response tries to encode it as ordinary JSON data.

The current Open Inference Protocol REST tensor datatype table lists BOOL, integer types, FP16, FP32, FP64 and BYTES; it does not list BF16. The gRPC proto separately documents that both FP16 and BF16 must use raw tensor contents. InferSeal keeps this transport boundary explicit: Phase 12 REST supports the documented REST binary profile and does not claim BF16-over-REST; Phase 13 gRPC will cover raw BF16 according to the gRPC proto. Re-run this check before the 1.5.0 Pre-RC review.
