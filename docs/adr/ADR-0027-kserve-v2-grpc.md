# ADR-0027: KServe V2 gRPC transport

- Status: Accepted for Phase 13 implementation
- Date: 2027-01-01

## Context

The cumulative 1.5.0 roadmap includes KServe V2 gRPC as a separate transport. InferSeal 1.0.0 and Phase 12 REST behavior must remain stable; adding gRPC to the default import/runtime path would violate the dependency-free product boundary. Protocol behavior must be generated from the official Open Inference Protocol `.proto`, not reproduced with a custom client wire format.

The pinned upstream commit is `d49cc23f89d709d87b210ef9449e273ae243984e`; `open_inference_grpc.proto` SHA-256 is `0f715460d60b014a23e06ac8e768cfa3d8336221cdb66bd7aeeab6dc27620b0f`. The proto has six unary RPC methods. It also specifies global raw tensor content lists; FP16 and BF16 have no typed protobuf field and must be sent raw.

## Decisions

1. Add strict `inferseal.target.v3` and `GrpcTargetConfig`; leave target-v1 and target-v2 REST-only. Do not add a gRPC flag or protocol alias to older schemas. Add `gate-receipt.v2` for transport-aware target fingerprint versions (including REST binary v2), leaving frozen receipt-v1 unchanged; offline verification must accept both versions.
2. Add only the opt-in `grpc` extra, pinned to `grpcio==1.86.1`, `protobuf==7.37.1` and `typing-extensions==4.16.0`. Keep `[project].dependencies=[]`, base wheel's runtime requirement set empty and package imports lazy.
3. Generate and check in protocol stubs from the pinned upstream proto using `grpcio-tools==1.86.1` via `scripts/generate_grpc_stubs.py`; CI regenerates and rejects drift. Preserve the upstream Apache-2.0 license and source revision/hash.
4. Provide TLS with system trust/optional CA, optional paired mTLS certificate/key files and environment-backed Authorization metadata. Cleartext is loopback-only. Do not serialize credentials/private-key material.
5. Enforce channel connect timeouts, per-RPC deadlines, send/receive byte caps, sequential unary calls and zero automatic retries. Do not manufacture HTTP status codes for gRPC results.
6. Use one raw mode for the complete input or output message whenever FP16/BF16 requires it; reject mixed typed/raw representations. Use the same domain/application services and PASS/FAIL/ERROR semantics as REST.
7. Optional gRPC dependency support is limited to 20 platform/Python configurations (Linux x86_64/ARM64, Windows x86_64 and macOS Intel x86_64 × CPython 3.11–3.15). Windows ARM64 is excluded while grpcio wheels and official supported builds are unavailable. This does not alter the base 25-cell release matrix.
8. Treat independently implemented KServe-compatible server discovery+inference as a mandatory Phase 13 exit gate; local fake services alone are insufficient.

## Consequences

The base package remains installable without gRPC packages and the REST-only path does not import them. gRPC and REST-binary gate execution emits receipt-v2; the receipt-v1 and target-fingerprint-v1 contracts remain immutable. Users explicitly choosing target-v3 install the optional extra. Release validation must permit precisely the three dependencies with an `extra == "grpc"` marker and reject all unconditional/other dependency metadata. Runtime/tool lockfiles are audited separately. The optional gRPC platform support statement must be rechecked before a major release.

## Verification obligations

- Generated-proto conformance and local-channel tests for all six RPCs, message-wide raw tensor handling, data limits, TLS/auth, deadlines and statuses.
- Base import/REST import isolation and base/extra clean wheel installs.
- Optional gRPC 20-cell CI matrix, separate from the mandatory base 25-cell matrix.
- Real server smoke for discovery and one expected-output inference.
