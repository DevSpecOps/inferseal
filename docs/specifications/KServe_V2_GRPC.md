# KServe V2 gRPC transport

- Document ID: IG-PROTOCOL-GRPC-001
- Status: Phase 13 complete; merged in PR #22 (`66875cf`); hosted support matrix 20/20 PASS
- Protocol source: Open Inference Protocol `d49cc23f89d709d87b210ef9449e273ae243984e`
- Proto SHA-256: `0f715460d60b014a23e06ac8e768cfa3d8336221cdb66bd7aeeab6dc27620b0f`
- Optional runtime: `grpcio==1.86.1`, `protobuf==7.37.1`, `typing-extensions==4.16.0`

## Scope

InferSeal calls the six official unary service methods: `ServerLive`, `ServerReady`, `ModelReady`, `ServerMetadata`, `ModelMetadata`, and `ModelInfer`. It does not implement streaming RPCs, server administration, repository/model-load extensions, compression policy or vendor-specific metadata. The checked-in `.proto` is the authoritative wire contract; generated Python stubs are reproducibly produced by `python scripts/generate_grpc_stubs.py` using the pinned `grpcio-tools==1.86.1` from `requirements-grpc-tools.lock`. The generator verifies the exact source SHA-256 before invoking protoc and refuses a different proto revision. The script rejects a different compiler version and normalizes only the generated sibling import / lint header. The baseline gRPC CI job regenerates the sources and requires `git diff --exit-code` on the generated directory. No handwritten HTTP/2 or protobuf serializer is used.

## Target configuration

`inferseal.target.v3` requires `protocol: kserve-v2-grpc`, an absolute endpoint URL with explicit port, and `model_name`. `model_version`, `auth_env`, `ca_bundle`, `client_certificate`, `client_key`, connect/read timeouts and byte caps are optional. A path component, user-info, query or fragment is rejected. Remote endpoints require HTTPS; plaintext HTTP is permitted only for literal loopback addresses. Mutual TLS is enabled only when both client certificate and private key paths are supplied. gRPC bearer metadata requires TLS; `auth_env` contains the complete ASCII Authorization metadata value (for example `Bearer [token]`), not a bare token. Credential values and certificate/private-key contents are never serialized to reports.

PEM files are read as bounded regular files (1 MiB maximum); the CA bundle is optional and omitted when system roots are sufficient. gRPC channel options enforce maximum send/receive message sizes and disable retries. Channel establishment uses the connect timeout; each RPC uses the read timeout as its deadline. Requests execute synchronously and sequentially. There is no automatic retry, redirect, fallback, stream multiplexing or concurrent inference.

## Tensor representation

The protocol's typed `InferTensorContents` representation covers BOOL, signed and unsigned integers, FP32, FP64 and BYTES. BYTES typed contents are protobuf byte strings; Unicode values in the local suite are encoded as UTF-8 before transmission. FP16 and BF16 have no typed protobuf field and must use `raw_input_contents` / `raw_output_contents`.

A raw-content field corresponds one-for-one with the message's entire input/output tensor list, in that exact order. The protocol forbids typed `contents` on any tensor when the corresponding raw content list is initialized. InferSeal therefore selects typed mode only when all tensors have typed representation, and raw mode for every tensor when any tensor is FP16 or BF16. Raw segments use flattened row-major representation without strides or padding. Fixed-width encodings are little-endian. BYTES raw values use one uint32 little-endian byte-length followed by the bytes for each element. Exact element counts, shapes and message/segment limits are enforced. NaN and infinity are rejected.

The current gRPC proto comments explicitly require raw FP16 and BF16. The prose document at the pinned revision has an older narrower passage mentioning FP16; the checked-in service proto is the normative field-level source for this implementation. A server that does not support raw BF16 is reported as an RPC/capability failure, not silently coerced. This does not extend REST JSON's datatype allowlist or assert BF16 support for REST binary transport.

## Status semantics

A false health/readiness boolean is `FAIL`. `INVALID_ARGUMENT`, `NOT_FOUND`, `FAILED_PRECONDITION` and `OUT_OF_RANGE` are currently classified as server/request verification `FAIL`; authentication/authorization, unimplemented method, deadline, resource exhaustion, unavailable server and internal/data-loss statuses remain `ERROR`. The original numeric gRPC code name is retained as a safe diagnostic. Server-provided status details, metadata values, request payloads and credentials are not copied into the error message. gRPC outcomes carry no synthetic HTTP status code. Transport success alone never means that model outputs match the golden contract.

## Optional dependency support contract

The base InferSeal install remains mandatory-dependency-free. The gRPC extra has a separately hash-locked runtime dependency graph and a separately audited `grpcio` support matrix of 20 configurations: Linux x86_64, Linux ARM64, Windows x86_64 and macOS Intel x86_64 × CPython 3.11–3.15. Windows ARM64 is explicitly excluded from the optional gRPC extra because the pinned grpcio distribution does not publish compatible wheels there and gRPC Python does not officially support a Windows source build. This exclusion does not affect the base package or REST support matrix, and must be revisited against upstream wheel availability before each major release.

`requirements-grpc.lock` pins the runtime extra and hashes; `requirements-grpc-tools.lock` pins the code-generation toolchain. Both are audited separately. CI always installs the optional runtime and runs the gRPC fixtures on the baseline Linux x86_64 / CPython 3.11 job. The 20-cell platform matrix is an additional major/Phase 13 acceptance gate and does not replace or reduce the existing 25-cell base matrix.

## Verification

- `tests/test_kserve_v2_grpc.py`: local gRPC server using the checked-in upstream-generated service stubs; six RPC mapping; typed contents; raw FP16/BF16 and mixed-type raw messages; status mapping; deadline; request/response size caps; generated CA/server/client certificates; custom-CA TLS plus required mTLS client certificate; Authorization metadata forwarding and report redaction; invalid-CA fail-closed discovery; safe diagnostics; no retry. OpenSSL is used only to create temporary self-signed test certificates; no test private key is checked in. This fixture verifies the protocol client/channel path but is not an independent serving implementation.
- `tests/test_grpc_target.py`: strict target-v3 loader, loopback/TLS and mTLS-pair semantics, documented example.
- `tests/test_runtime_dependency_boundary.py`: static import boundaries and subprocess proof that base/REST paths do not import grpc/protobuf.
- `tests/test_kserve_v2_binary.py`: FP16/BF16 endian/rounding and invalid raw values.
- Clean base and gRPC-extra wheel installations plus both optional-lock audits are required.
- Independent OpenVINO Model Server smoke: locally passed on image digest `sha256:aff9d040e3e5157a514763661cb03824a07f77e04b097720bb16391b696dd0a3` (OpenVINO Model Server 2026.5.1.e44fe29f8). Five discovery checks passed; the application-level golden suite returned PASS for FP32 `x=[1.25,2.5]` -> `y=[1.25,2.5]`, with one case, zero mismatches. Hosted verification: PR #22 run `53181027096` passed all 20 gRPC platform/interpreter cells and all four baseline/transport jobs, with zero failures.

## Non-goals

No async or streaming client, no connection retries, no background polling, no custom root certificate discovery, no automatic model-version selection guarantees, no arbitrary gRPC interceptors, no data logging, no compression guarantee and no vendor-specific extension claims.
