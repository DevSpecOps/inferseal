# InferSeal Architecture

- Document ID: IG-ARCH-001
- Version: 0.2.0-draft
- Status: DRAFT

## 1. Architectural style

InferSeal uses a layered, ports-and-adapters architecture with a framework-independent domain core. Protocol-specific behavior belongs in adapters; HTTP details belong in transport; application services orchestrate domain policies and produce results.

## 2. Logical layers

1. **Interface layer** — CLI (`argparse`) and public Python API. It validates invocation shape and translates results into terminal/JSON output.
2. **Application layer** — inspect, discover, contract freeze/diff, golden test, benchmark, two-endpoint comparison, N-way capsule parity (Phase 10 main development), capsule export/replay, gate and receipt verification use cases.
3. **Protocol ports/adapters** — a small protocol interface and the KServe V2 REST adapter. Adapters translate protocol wire objects into domain values and structured errors.
4. **Transport layer** — bounded HTTP/HTTPS requests implemented with the Python Standard Library. It owns TLS, timeouts, redirects, authorization header handling and response limits.
5. **Domain core** — immutable/typed model signatures, tensor metadata, test cases, comparison settings, check results, policies, outcome states and error taxonomy. It does not import CLI, transport or third-party packages.
6. **Evidence layer** — canonical serialization, JSON reports, coverage ledger, contract locks, replay capsules and offline integrity verification.

## 3. Dependency direction

Allowed direction:

```text
CLI / Public API
       |
       v
Application services
       |
       +------> Domain core
       |
       +------> Protocol ports <------ KServe V2 adapter
       |                                  |
       +------> Evidence services         v
                                     HTTP transport
```

The domain core MUST NOT import from CLI, application, protocols, transport or reporting. Protocol adapters MUST depend on a transport abstraction and domain types, not on CLI. The report renderer MUST consume completed domain results and MUST NOT initiate network calls.

## 4. Proposed package layout

```text
src/inferseal/
  __init__.py
  __main__.py
  cli.py
  public_api.py
  domain/
    __init__.py
    errors.py
    outcomes.py
    tensors.py
    model_signature.py
    test_cases.py
    comparison.py
    policy.py
    checks.py
  application/
    discovery.py
    inspection.py
    contract_lock.py
    golden_testing.py
    benchmarking.py
    endpoint_comparison.py
    gate.py
    replay.py
  protocols/
    ports.py
    kserve_v2_rest.py
  transport/
    http_client.py
    auth.py
  configuration/
    target.py
    policy_loader.py
    suite_loader.py
  evidence/
    canonical_json.py
    report.py
    receipt.py
    capsule.py
    archive_safety.py
  schemas/
    target.v1.schema.json
    contract.v1.schema.json
    suite.v1.schema.json
    policy.v1.schema.json
    report.v1.schema.json
    capsule-manifest.v1.schema.json
```

Exact modules may be adjusted during implementation, but package boundaries and dependency direction are architectural constraints.

## 5. Main data flow

1. Load and strictly validate target, policy and JSONL suite files.
2. Resolve named credentials from the environment without copying secret values into domain objects or reports.
3. Build a transport client using explicit TLS, timeout and byte-limit settings.
4. Call protocol inspection methods and convert server responses into domain model signatures and check results.
5. Compare the live signature to an optional approved contract lock.
6. Validate each test vector locally before sending it.
7. Execute inference requests in declared order; validate and compare responses.
8. Optionally benchmark sequential requests after warm-up.
9. Evaluate policy using only explicit check results and required-coverage rules.
10. Produce a report and evidence receipt; write files atomically where practical.

## 6. Core invariants

- No third-party runtime imports.
- No model file import, deserialization or execution.
- No network calls from the domain core or report renderer.
- No implicit baseline/contract updates.
- No inference retries by default.
- No PASS if a policy-required check is skipped, unexecuted or errored.
- No raw payload or credential in reports/capsules unless an explicit opt-in capture mode is later approved.
- No hidden random sampling or nondeterministic test ordering in MVP.
- All external data (JSON, HTTP responses, ZIP entries) is untrusted and bounded.

## 7. Domain concepts

- `Target`: endpoint URL, model name/version, auth environment variable name, TLS and request-limit settings.
- `ModelSignature`: model identity and ordered input/output tensor metadata.
- `ContractLock`: approved canonical signature, schema version and SHA-256 fingerprint.
- `TestCase`: stable ID, V2 request tensors, optional expected outputs, per-case tolerances and safe labels.
- `CheckResult`: stable check ID, state, category, summary, safe details and evidence references.
- `Policy`: explicit required checks, thresholds, sample rules and failure semantics.
- `GateOutcome`: PASS, FAIL or ERROR.
- `EvidenceReceipt`: report binding hashes, run scope, timestamps and coverage ledger.
- `ReplayCapsule`: manifest plus safe test vectors, expected outputs and referenced contract/policy material.

## 8. Contract canonicalization

Contract fingerprints MUST be computed from a versioned canonical JSON representation. Object key order and insignificant JSON whitespace MUST NOT affect the fingerprint. Semantically meaningful order (for example tensor order, unless the protocol contract explicitly declares it irrelevant) MUST be handled by a documented canonicalization rule. The canonicalization algorithm and version are part of the stored lock so future changes do not silently invalidate historical fingerprints.

The contract includes model name, requested/resolved version when available, platform (informational), input/output tensor names, datatypes and shapes. Runtime server name/version/extensions are evidence metadata, not necessarily part of the model signature fingerprint; they receive separate fields/fingerprints where useful.

## 9. Comparison semantics

Numeric values use explicitly selected `atol` and `rtol`. Shape, datatype and output-name mismatches are structural failures and are not masked by numeric tolerances. Per-element diagnostics are bounded: aggregate deltas are always retained, while detailed mismatch indices are limited by a configured maximum. NaN, infinity, signed zero, integer overflow and string/BYTES values have explicit semantics documented in the tensor comparison module before implementation.

## 10. Benchmark semantics

MVP benchmark requests are sequential. The timer measures client-observed end-to-end request latency, including serialization, transport, server queueing and response receipt. It is not a direct measurement of model compute. Warm-up samples are excluded. P95/P99 use nearest-rank: sorted sample at one-based rank `ceil(p * n)`. Median is the conventional median (middle value for odd n, arithmetic mean of the two middle values for even n) and is reported as P50. Low-sample warnings are included; policy can require a minimum count. The report records sample count, warm-up count and algorithm identifier.

## 11. Replay capsule format

A `.iscapsule` is a ZIP container using a versioned manifest and canonical JSON/JSONL members. Archive paths are fixed relative paths; absolute paths, `..`, symlinks, duplicate names and unexpected members are rejected. Each member is listed with byte length and SHA-256. Creation uses stable member ordering, `ZIP_STORED` (no compression), fixed ZIP metadata timestamps and normalized permissions to allow reproducible bytes for identical inputs and format version. No credentials or raw live payloads are added by default.

Capsule integrity hashes provide consistency/integrity checking, not authenticity. A malicious creator can modify content and recompute hashes. Detached signatures are deferred to a later version and must use established signature formats rather than a custom cryptographic protocol.

## 12. Evidence receipt limits

The receipt records what the tool says it executed and binds referenced files by hashes. Offline verification checks schema, canonical hashes, required coverage accounting and internal consistency. It does not independently prove that a remote server returned truthful responses, that the operator did not alter and regenerate the whole report, or that the model is correct. Signing/attestation can be considered separately after key-management and trust-root design.

## 13. Extension points

- Additional protocol adapters (gRPC or generic REST) may implement the protocol port without changing domain logic.
- Additional test case sources may feed the same typed TestCase model.
- The Phase 10 development branch adds N-way capsule parity as an additive application service in `application/parity.py`: all-target discovery/contract preflight, one inference attempt per endpoint/case and in-memory all-pairs comparison. It reuses KServe REST transport, contract drift and Differential Failure Atlas rules without changing the existing `compare` path. Its release gate is still in progress.
- A future monitoring integration may consume JSON reports, but no daemon or telemetry service belongs in MVP.
