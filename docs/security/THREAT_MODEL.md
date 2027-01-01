# InferSeal Threat Model

- Document ID: IG-SEC-001
- Version: 0.2.0
- Status: PHASE 9 SECURITY REVIEW COMPLETE — OWNER ACCEPTED DOCUMENTED RESIDUAL RISKS FOR 1.0.0 ON 2027-01-01; EXTERNAL AUDIT NOT PERFORMED
- Reviewed: 2026-12-31

## 1. Scope and assumptions

InferSeal is a local CLI/library that connects to explicitly configured inference endpoints and reads user-selected configuration, policy, suite, report and capsule files. It is not a sandbox and does not defend a compromised host or malicious code running with the same user privileges.

The endpoint and every response from it are untrusted. Input files and archives are untrusted. The operator is responsible for selecting authorized endpoints and providing approved test cases. The CLI runs with the operator's OS permissions; it is not a network service, sandbox or isolation boundary. A deliberately malicious configuration can still direct a local process toward an address reachable from the host. The operator must review target files and apply host/network egress restrictions when operating in sensitive environments.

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

## 6. Phase 9 security-control evidence and residual risk register

This review maps the implemented controls to regression evidence. It is an engineering review of the source/tests, not an external penetration test, formal verification or independent security audit.

| ID | Security property | Implementation / regression evidence | Residual risk / disposition |
|---|---|---|---|
| SEC-01 | HTTPS certificate and hostname validation for remote targets; cleartext HTTP restricted to literal loopback and no credentials. | `configuration/target.py`, `transport/http_client.py`; `tests/test_configuration_foundation.py`, `tests/test_http_transport.py`. | Trust depends on the system CA store or explicitly configured CA bundle. Accepted operator-controlled trust anchor. |
| SEC-02 | Authorization is sourced from a named environment variable, bounded, not embedded in URLs, and only sent to the configured HTTPS origin. Ambient proxy variables are not inherited. | `transport/http_client.py`; `tests/test_http_transport.py`, `tests/test_gate_receipt.py`, `tests/test_report_writer.py`. | A compromised host, shell, same-user process or endpoint can still access secrets available to that process. Host isolation is out of scope. |
| SEC-03 | GET redirects are bounded and same-origin; POST inference is sent once, not redirected or retried. | `transport/http_client.py`; `tests/test_http_transport.py`, `tests/test_kserve_v2_rest.py`, `tests/test_golden_execution.py`, `tests/test_replay.py`. | The configured endpoint may itself perform non-idempotent or resource-intensive work; operators choose targets and vectors. |
| SEC-04 | Response bytes and transport timeouts are bounded; protocol payloads and tensor structures are strictly validated. | `transport/http_client.py`, `protocols/kserve_v2_rest.py`, `domain/tensors.py`; `tests/test_http_transport.py`, `tests/test_kserve_v2_rest.py`, `tests/test_domain_foundation.py`. | Parser/CPU cost remains proportional to the bounded input; server-side resource use is not controlled by the client. |
| SEC-05 | Target/policy JSON and contract locks reject duplicate keys, unknown fields, wrong schema versions, BOMs, invalid UTF-8 and oversized inputs. JSONL parsing is bounded line-by-line with size/count/strict-UTF8 limits. | `configuration/common.py`, `target.py`, `policy_loader.py`, `suite_loader.py`, `application/contract_lock.py`; `tests/test_configuration_foundation.py`, `tests/test_contract_lock.py`. | Human-authored policies can still omit checks an organization needs. Policy completeness is an operator/governance responsibility. |
| SEC-06 | Capsule verification treats ZIP files as untrusted, enforces a fixed four-member archive profile, rejects path traversal, duplicates, symlinks, compression/encryption, unexpected members and size/hash/canonicalization errors; never extracts archive paths. | `evidence/capsule.py`; `tests/test_capsules.py`. | A malicious capsule can still consume bounded CPU/memory and exploit a future parser vulnerability; keep size limits and regression review. |
| SEC-07 | Replay uses an independently supplied target, performs discovery/contract comparison before POST and rechecks metadata immediately before the first inference request. | `application/replay.py`; `tests/test_replay.py`, `tests/test_cli_phase6.py`. | The remote model can change immediately after the final check or during a multi-case replay; this is an endpoint consistency limitation, not solved by client-side checks. |
| SEC-08 | Receipt and capsule hashes verify content integrity; output receipts omit secrets and raw inference payloads. CLI JSON errors are versioned and unexpected exceptions do not leak implementation details. | `evidence/receipt_verifier.py`, `application/gate.py`, `cli.py`; `tests/test_gate_receipt.py`, `tests/test_cli_foundation.py`, `tests/test_report_writer.py`. | SHA-256 is not a digital signature or creator identity proof. PyPI publisher attestations authenticate uploaded artifact publisher identity, not receipt/capsule authorship. |
| SEC-09 | Required checks use explicit coverage and fail-closed semantics; skipped/unsupported required checks cannot silently become PASS. | `application/gate.py`; `tests/test_gate_receipt.py`. | A policy authored without a desired check remains internally consistent but may not represent the organization's intended policy. |
| SEC-10 | Python API, CLI and schema version contracts are snapshot/fixture tested; v1 readers reject unknown v2 identifiers instead of silently downgrading. | `tests/test_public_contract.py`, `tests/test_schema_resources.py`, `tests/test_configuration_foundation.py`, `tests/test_contract_lock.py`, `tests/test_gate_receipt.py`, `tests/test_capsules.py`. | This protects implemented contracts but does not replace external review or major cross-platform execution. |
| SEC-11 | Runtime has no third-party dependencies and does not load/execute model artifacts or user plugins. | `pyproject.toml`, `tests/test_runtime_dependency_boundary.py`, wheel metadata validator. | Development/build/CI tools still have a supply-chain footprint; their pins and advisories require regular review. |
| SEC-12 | PyPI releases use isolated GitHub OIDC publisher; no long-lived PyPI API token. Artifact publish attestations are verified after release. | `.github/workflows/publish.yml`, `docs/PUBLISHING.md`, PEP 740 verification record. | PyPI publish attestation is not a complete SLSA build provenance or source-code safety audit. |

### Owner-reviewed residual risks and deployment assumptions

1. **Operator-configured network target:** InferSeal is not a remote service receiving arbitrary user input. A user who runs a malicious target file can direct the CLI to networks reachable from that host. There is no built-in CIDR/SSRF allowlist because this is an operator-run client. In CI or shared environments, apply egress policy and review target files.
2. **Endpoint trust and model identity:** TLS authenticates the endpoint hostname, not the model's provenance or operational safety. Model-version pinning and contract locks improve repeatability but do not prove the model is trustworthy.
3. **Host/process trust:** credentials are available to the OS user/process during a request. InferSeal does not protect against a compromised host, shell, same-user process, debugger or endpoint-side data exfiltration.
4. **Payload privacy:** user-selected golden vectors and expected outputs may contain private/business data. Capsules intentionally include selected vectors; operators must review/export only approved cases and protect artifacts at rest.
5. **DNS/endpoint behavior:** the application validates URL syntax/origin and applies socket connect/read settings, but does not pin resolved IP addresses. A hostname can resolve differently between runs. OS-level name resolution occurs before the socket connection timeout is applied and is not independently time-bounded by the CLI. Use trusted DNS, bounded host resolver configuration and network egress controls where this matters.
6. **No independent audit:** Bandit and Trivy are scoped automated scans. Trivy 0.77.0 found zero language-specific dependency manifests and zero IaC/config files, so it had no dependency or infrastructure targets to inventory. No independent penetration test or external security certification is claimed.

### Owner disposition — 2027-01-01

The project owner explicitly reviewed and accepted the residual risks listed above as justified limitations for the current InferSeal 1.0.0 scope and available test/operating infrastructure. This acceptance covers the documented operator-configured network target, endpoint/model identity, host/process trust, payload privacy, DNS/endpoint behavior and lack of an independent external audit. The risks remain visible and are not represented as eliminated. Existing mitigations and safe-operation guidance remain applicable; organizations with stricter assurance requirements should apply their own network egress, host isolation, data handling and independent security review controls.

The owner also directed that Apple Silicon ARM64 not be a mandatory merge or publication gate while test-machine infrastructure remains unstable. The major-release blocking matrix therefore contains 25 configurations; Apple Silicon remains an opt-in, non-blocking manual lane. This is a release-policy decision, not a claim that Apple Silicon compatibility is certified when no optional run exists.

### Phase 9 release-security gate

Before `1.0.0` RC freeze:

- Re-run all security tests and the scoped scanner against the release tree, excluding generated `.git`, `.mycodex`, build and distribution artifacts.
- Refresh action pins/advisories, Python security lifecycle and pinned developer-tool advisories.
- Reconcile any new high/critical finding with an implementation fix, regression test or explicitly approved residual-risk record.
- Complete all 25 mandatory platform/interpreter configurations in the exact release gate. Apple Silicon is temporarily optional and non-blocking while test-machine infrastructure is unstable; absence of that optional run must be recorded as unverified, never represented as a PASS.
- Recheck package metadata and ensure `dependencies=[]`; any runtime dependency requires a separate architectural/security decision.

## 7. Out of scope

- Hostile same-user process isolation.
- Remote endpoint authorization and access control.
- Sandboxing the inference server.
- Proof of model fairness, correctness, robustness or absence of data leakage.
- Cryptographic identity/signature of the operator without an approved signature design.

## 8. Review trigger

Review this threat model whenever authentication modes, archive/capsule formats, remote transport, payload capture, report signing or plugin mechanisms change, and before each major release.
