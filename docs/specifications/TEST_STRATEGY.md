# InferSeal Test Strategy

- Document ID: IG-TEST-001
- Version: 0.1.0-draft
- Status: DRAFT

## 1. Test layers

### Unit tests

Pure domain behavior: canonical JSON, contract fingerprinting/diffing, tensor shape/count/datatype validation, numeric tolerances, comparison diagnostics, policy truth table, coverage arithmetic, percentile calculations and redaction.

### Protocol contract tests

Local deterministic HTTP server fixtures for all KServe V2 REST endpoints and response forms: valid responses, protocol errors, invalid status codes, missing fields, wrong types, malformed JSON, unexpected model identity, versioned paths, dynamic dimensions and unknown extensions.

### Integration tests

End-to-end CLI and Python API tests against a local mock inference server. Include discovery, contract freeze/diff, golden test, two-endpoint compare, gate receipt, capsule export/verify/replay and offline report verification.

### Security tests

TLS verification, cross-origin redirects, credentials not forwarded, token redaction, oversized request/response, ZIP traversal, duplicate members, hash mismatch, malformed JSON, malicious error strings, path handling and no import/exec of model artifacts.

### Packaging tests

Build wheel and sdist; inspect metadata to prove no unconditional `Requires-Dist` entries and only approved optional-extra markers; install the base wheel and each opted-in extra in separate clean environments; run CLI smoke test; validate wheel contents and sdist contents.

## 2. Test environments

The mandatory major-release verification matrix is Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64 across CPython 3.11–3.15 (25 configurations). Every pull request runs the complete test suite on Linux x86_64 / CPython 3.11. Fifth-patch milestone releases use the same single-platform regression gate. Apple Silicon ARM64 remains an optional manual lane covering CPython 3.11–3.15 sequentially; while test-machine infrastructure remains unstable, it is non-blocking for pull requests and all release channels. This is a temporary owner-approved exception dated 2027-01-01, to remain in force until explicit GitHub normalization confirmation and successful full native ARM64 validation, as specified by ADR-0020. The project keeps distinct test status per configuration; an absent optional run is recorded as unverified, never as PASS.

## 3. Test data

All protocol fixtures and mock endpoints must be local and deterministic. Golden test inputs must be synthetic. Never include production credentials, private customer data or real secret values in repository fixtures.

## 4. Determinism

Tests must use fixed request sequences and synthetic outputs. No public external service is required. Time-dependent tests should inject a clock or assert bounded invariants, not rely on sleep timing. Benchmark percentile tests use fixed sample arrays.

## 5. Quality gates

Required PR/release checks are the complete pytest suite on the baseline Linux x86_64 / CPython 3.11 runner, Ruff lint/format, strict mypy, Bandit, compileall, wheel/sdist build, distribution metadata validation, Twine and clean wheel installation. Trivy is used where relevant for repository/artifact scanning; no runtime dependency is introduced. Major releases additionally run all 25 mandatory platform/architecture × interpreter combinations: five Linux/Windows/macOS Intel platforms times CPython 3.11–3.15. Apple Silicon can be tested through the separate manually dispatched, non-blocking lane; it is not a publish dependency under the temporary infrastructure exception.

## 6. End-to-end acceptance fixture

At least one mock KServe endpoint must implement:

- server metadata, liveness and readiness;
- model metadata with fixed and dynamic dimensions;
- model readiness;
- valid inference responses with mandatory matching request ID and model identity;
- deterministic numeric mismatch and tolerance boundaries;
- structural output mismatch, unsupported datatype, and malformed tensor values;
- POST redirect and disconnect paths proving no retry or redirect-follow;
- baseline/candidate same-request body equality, request-ID preservation, endpoint failure isolation and output-difference classification;
- known-sample benchmark statistics (median and nearest-rank p95/p99), sequential warm-up order, request/duration budgets and low-sample warnings;
- timeout and malformed response paths.

A second mock endpoint must support baseline/candidate comparison. Tests prove that the same serialized case is sent to both endpoints in identical order.

## 7. Release gate

A fifth-patch milestone is not publishable until the single-platform full test suite, static/security checks and packaging gates pass, runtime dependency metadata is empty, documentation matches implementation, and all open critical/high security findings are resolved or explicitly accepted with documented rationale. A major release (`X.0.0`) additionally requires all 25 mandatory OS/CPU/CPython configurations across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64. Apple Silicon ARM64 remains a separate manually dispatched, non-blocking lane while test-machine infrastructure remains unstable; the lane must report actual failures and is not a publish dependency.


## N-way Runtime Parity Matrix (Phase 10 main development)

The parity suite must use local recording KServe fixtures and verify the feature's side-effect contract, not just its JSON output:

- 2–8 unique named endpoints; insertion-order request and pair orientation.
- Every target is discovered and checked against the verified capsule contract; every capsule input and expected-output tensor is validated against each target signature before any inference POST. A discovery/contract failure on one target results in zero inference POSTs to all targets.
- Exactly one inference POST per target per case; identical case IDs and serialized inputs; all pair rows are computed from captured responses without pair-specific requests.
- Pairwise output classification, left-anchored relative tolerance, deterministic pair ordering and error isolation when one endpoint fails.
- Hard bounds (2,000 request attempts / 10,000 pair-case rows), report exclusive-create semantics and JSON schema validation.
- Reports do not contain raw tensor values, credentials or arbitrary response bodies; no retry or concurrency.

The 20th `parity-matrix-report.v1` schema and sample output are development-only on main; the published PyPI 1.0.0 package remains at 19 schemas until a future release.


## Verification Profiles (Phase 11)

The profile tests are a first-class part of the application regression suite:

- `tests/test_profiles.py` covers strict JSON loading, duplicate/unknown-key rejection, size/UTF-8/BOM/non-finite boundaries, immutable profile values, selector union/exclusion, stable source ordering, complete omission reason accounting, deterministic fingerprints, case/request caps, endpoint multiplicity and pre-network coverage floors.
- `tests/test_profiled_runs.py` exercises the four profile-aware application paths against local KServe fixtures, verifies exact inference POST counts and capsule identity, and tests deadline expiry before a case plus an overrun while a case is in flight.
- `tests/test_cli_profiles.py` verifies `--profile` and report persistence for `test`, `compare`, `parity` and `gate`; it asserts endpoint request counts and validates the emitted outer schema.
- `tests/test_public_contract.py` snapshots all additive exports, signatures, dataclass fields/types/hashability and CLI options while preserving the previous API signatures.
- `tests/test_schema_resources.py` validates both profile schemas, the custom profile example and the versioned profile output fixture.

Acceptance requires every selected source case to appear exactly once as selected or omitted, and every started/unstarted operation case to remain visible in the report. An incomplete or duration-exceeded run must never produce top-level PASS. Gate coverage rejection and a missing `minimum_gate_coverage` must be proven to happen before any HTTP request. A profile's request budget counts inference attempts only; discovery/preflight and benchmark traffic remain covered by their own existing transport and benchmark limits.


## KServe V2 REST Binary Tensor Data (Phase 12)

Phase 12 requires both codec-level golden vectors and end-to-end wire tests:

- `tests/test_kserve_v2_binary.py` pins exact little-endian bytes for every supported fixed-width datatype; it also covers row-major multidimensional flattening, BOOL domain, integer overflow, BYTES uint32 length prefixes, byte ceilings and decoder truncation/trailing data.
- `tests/test_kserve_binary_rest.py` inspects the actual local HTTP request body and headers, checks the exact JSON prefix boundary and binary segment ordering, validates mixed JSON/binary outputs and confirms malformed response framing is rejected. Request-size rejection must happen before the first POST.
- `tests/test_target_v2.py` confirms explicit target-v2 opt-in and target-v1 JSON default/loader stability.
- `tests/test_suite_v2.py` verifies canonical base64 bytes and FP16 parsing while target/suite v1 continue rejecting binary-only values.
- `tests/test_capsule_v2.py` verifies v2 manifest emission and digest preservation for binary suites, plus unchanged v1 manifest behavior for JSON suites.
- `tests/test_schema_resources.py` validates all three new schemas and the target/suite v2 examples. `tests/test_public_contract.py` snapshots additive public API exports and preserves existing signatures.

No test may accept a silent downgrade from binary to JSON. No malformed header, truncated segment, unconsumed trailing byte, incorrect `binary_data_size`, invalid BOOL byte, malformed BYTES length prefix or target-v1 binary payload may be accepted. The full pre-existing suite is required to prove the JSON REST and historical capsule paths remain compatible.


## Phase 13 KServe V2 gRPC

- `tests/test_kserve_v2_grpc.py` uses the pinned generated Open Inference Protocol stubs and a local independent service implementation to test all six unary RPCs, typed protobuf contents, message-wide raw FP16/BF16/BYTES segments, status mapping, deadlines, request/response message caps, custom-CA TLS and required mTLS client certificates, environment-backed Authorization metadata, invalid-CA fail-closed discovery and sanitized errors. OpenSSL generates disposable certificates in a temporary directory; no private key fixture is committed. The test increments the server-side inference counter before each request so the no-retry assertion observes real received attempts.
- `tests/test_grpc_target.py` covers strict target-v3 parsing, explicit host/port, loopback-only plaintext, TLS requirement for remote hosts and paired mTLS client certificate/key fields.
- `tests/test_runtime_dependency_boundary.py` statically restricts optional imports and starts a clean subprocess to prove base package import and REST target client construction do not load `grpc` or `google.protobuf`.
- `requirements-grpc.lock` and `requirements-grpc-tools.lock` are independently hash-audited. Base clean install allows no unconditional dependencies; gRPC clean install uses only the exact `grpc` extra markers.
- The optional gRPC matrix covers 20 cells: Linux x86_64/ARM64, Windows x86_64 and macOS Intel x86_64 × CPython 3.11–3.15. Windows ARM64 is unsupported for the gRPC extra until upstream wheel support exists. The existing base 25-cell matrix is unchanged.
- Independent-server smoke was executed against OpenVINO Model Server 2026.5.1 using an ONNX Identity model: all five discovery checks and one FP32 golden inference matched. The image digest and request/output evidence are in `ROADMAP_TO_1.5.0.md` Phase 13.


## Phase 14 detached evidence signatures

- `tests/test_signatures.py` verifies DSSE PAE byte vectors, independently checks emitted Ed25519 signatures, in-toto Statement v1 subject/predicate binding, receipt v1/v2 and capsule v1/v2 sidecars, multi-signature threshold and distinct-key counting, duplicate signer rejection, canonical standard/URL-safe base64, canonical Ed25519 point decoding and prime-order subgroup validation (including small-order/identity rejection), unknown/revoked/unauthorized key handling, malformed trust policy and keyid-as-hint semantics.
- `tests/test_cli_signatures.py` exercises `sign` and `verify-signature` JSON output, sidecar no-overwrite, artifact tampering and encrypted PEM passphrases supplied only via a named environment variable.
- Exact-byte tests validate the same in-memory buffer after PAE verification; the verifier must not re-open the artifact between signature verification and the existing receipt/capsule internal validator. Tampering a single artifact/payload/payloadType byte must fail closed.
- All evidence/envelope/trust/key inputs use a single opened regular-file descriptor and a strict `limit + 1` bounded read. Private-key opens reject symlinks (using `O_NOFOLLOW` where available and comparing opened-descriptor identity to non-following path metadata); on POSIX, the descriptor is checked for group/world permission bits before reading. Tests cover oversized input without `Path.read_bytes`, symlinks/path substitution, permissive modes, malformed/non-finite/duplicate-key JSON, base64 excess padding/mixed alphabets/non-canonical pad bits, low-order Ed25519 public keys, and rejection of RSA key material without algorithm fallback.
- Private-key files are bounded regular files; on POSIX they must not be group/world-accessible. No private key, passphrase or secret path may appear in operation reports, CLI logs or DSSE predicates.
- Signing tests skip in the base environment when `cryptography` is absent, but are mandatory in the separate `signing_tests` PR job and all 20 signing-matrix jobs with `requirements-signing.lock` installed.
- Signing dependency graph is hash-pinned and separately audited. Local base+signing lock co-installation, full regression, schema validation, clean base wheel install and the focused signing suite pass. Hosted PR baseline checks and the mandatory optional-extra matrix remain pending. The matrix covers Linux x86_64/ARM64 and Windows x86_64/ARM64 × CPython 3.11–3.15 (20 jobs); macOS ARM64 is a separate manually dispatched five-version lane. macOS Intel is explicitly unsupported for this pinned signing extra.
