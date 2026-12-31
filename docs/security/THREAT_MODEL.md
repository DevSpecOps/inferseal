# InferSeal Threat Model

- Document ID: IG-SEC-001
- Version: 0.1.0-draft
- Status: DRAFT

## 1. Scope and assumptions

InferSeal is a local CLI/library that connects to explicitly configured inference endpoints and reads user-selected configuration, policy, suite, report and capsule files. It is not a sandbox and does not defend a compromised host or malicious code running with the same user privileges.

The endpoint and every response from it are untrusted. Input files and archives are untrusted. The operator is responsible for selecting authorized endpoints and providing approved test cases.

## 2. Assets

- Endpoint credentials and private CA material.
- Test vectors and expected outputs, which may contain sensitive business data.
- Target endpoint identifiers and internal topology.
- Contract locks, policies, reports and replay capsules.
- Integrity hashes and evidence receipts.
- Local filesystem and process resources.

## 3. Trust boundaries

1. Local operator/configuration to InferSeal process.
2. InferSeal to remote inference endpoint over HTTP/HTTPS.
3. Untrusted HTTP response to protocol parser.
4. Untrusted JSONL/config/report/archive data to file parsers.
5. Generated evidence to CI systems and artifact stores.

## 4. Threats and mitigations

| Threat | Mitigation | Residual limitation |
|---|---|---|
| Credential leakage in logs/reports | Environment-variable references, central redaction, no raw headers | Secrets may still be exposed by a compromised host or shell environment |
| TLS interception | Verified TLS and hostname validation by default | Trust depends on host CA store and operator-supplied CA material |
| Credential forwarding through redirects | Reject cross-origin redirects; do not follow inference POST redirects | Same-origin endpoint behavior remains the operator's responsibility |
| Malicious or oversized server response | Strict status/schema checks, response byte limits, bounded diagnostics | Standard-library parser still consumes CPU proportional to bounded input |
| Malformed tensor payload | Validate datatype, shape, element count and JSON value types before request | Serving implementation may apply backend-specific coercion |
| Unsafe model artifact execution | Never open/import/deserialize model files or execute plugins | InferSeal cannot assess arbitrary model binary safety |
| Malicious capsule archive | Exact four-member allowlist; reject absolute/traversal/drive/backslash paths, duplicate names, symlinks/non-regular files, compression/encryption, unexpected members, oversized archives/members, unsupported versions, noncanonical metadata and CRC/length/hash mismatches; never extract archive-controlled paths | Hashes alone do not authenticate the capsule creator; a creator can recompute them |
| Misleading PASS due to skipped checks | Required-check coverage ledger and fail-closed policy logic | Incorrectly authored policy can still omit a desired check |
| Sensitive payload retained in evidence | Payloads omitted by default; explicit opt-in capture only | Users can deliberately create capsules containing sensitive fixture data |
| Resource exhaustion | Hard size/count/time limits; sequential execution | Endpoint itself may consume resources in response to authorized requests |
| False security from receipt hashes | Explicitly state hashes are not signatures or proof of model correctness | Authenticity requires an external trust/signing system, deferred |

## 5. Security requirements

- No default telemetry or remote service.
- No credentials in config literals, CLI arguments, reports or capsules.
- No automatic model loading, Python execution or plugin loading.
- Verified TLS by default.
- No cross-origin auth forwarding.
- Bounded file, archive, request and response processing.
- Capsule export includes only explicitly supplied golden test vectors, expected outputs, policy and contract lock. It never includes credentials, environment variable values, target settings or live traffic.
- Offline capsule verification performs no network activity and is not a creator-authenticity check.
- Replay uses only an independently supplied target and never loads credentials/TLS settings from the capsule.
- Safe, bounded diagnostics; never echo raw secret-bearing payloads by default.

## 6. Out of scope

- Hostile same-user process isolation.
- Remote endpoint authorization and access control.
- Sandboxing the inference server.
- Proof of model fairness, correctness, robustness or absence of data leakage.
- Cryptographic identity/signature of the operator without an approved signature design.

## 7. Review trigger

Review this threat model whenever authentication modes, archive/capsule formats, remote transport, payload capture, report signing or plugin mechanisms change, and before each major release.
