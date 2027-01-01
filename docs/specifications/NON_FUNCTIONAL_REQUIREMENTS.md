# InferSeal Non-Functional Requirements

> This file records the published 1.x non-functional baseline. Additional product-horizon NFRs for 2.0 and beyond are maintained separately in [the next-generation NFR catalogue](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md).

- Document ID: IG-NFR-001
- Version: 0.3.0
- Status: 1.0.0 PUBLISHED; 1.x COMPATIBILITY CONTRACT FROZEN

## 1. Runtime and packaging

| ID | Requirement |
|---|---|
| NFR-001 | The base runtime and REST-only import path MUST use the Python Standard Library only and declare no mandatory third-party runtime dependencies. Optional extras are narrowly scoped, explicitly selected, separately pinned/audited and may not be imported by base/REST paths. |
| NFR-002 | `[project].dependencies` MUST be an empty array in the published distribution. |
| NFR-003 | The package MUST declare a `requires-python` range matching only tested supported interpreter minors. The published 1.0.0 package is `>=3.11,<3.16` and CPython-only. |
| NFR-004 | Build, test, typing, lint and security tools MAY be third-party development dependencies but MUST NOT be imported at runtime. |
| NFR-005 | The package MUST use a `src/` layout and publish a console command named `inferseal`. |
| NFR-006 | Wheels and source distributions MUST be reproducible to the extent supported by the selected build backend; release artifacts MUST be validated before publication. |

## 2. Platform compatibility

| ID | Requirement |
|---|---|
| NFR-010 | The intended support matrix is Linux, Windows and macOS on x86_64 and ARM64 where supported by the official Python interpreter. |
| NFR-011 | CI MUST test every required OS/architecture/interpreter combination in the major-release (`X.0.0`) gate: Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64 across every declared CPython minor (25 configurations for 3.11–3.15). Under the owner-approved temporary infrastructure exception dated 2027-01-01, macOS Apple Silicon ARM64 MUST remain an opt-in manual, non-blocking lane; when run, each supported CPython minor MUST remain individually auditable and actual failures MUST remain visible. Missing or failed optional Apple Silicon work MUST be recorded as NOT RUN/FAIL, never PASS, and MUST NOT block merge or publication. Keep this exception until GitHub explicitly confirms normalization of hosted macOS ARM64 runner capacity/scheduling and our full five-version native ARM64 manual lane passes; see ADR-0020. |
| NFR-012 | The major-release Python test matrix MUST include Python 3.11 and every newer stable CPython version declared supported for that release. Newly released stable versions are added after compatibility review. |
| NFR-013 | Runtime behavior MUST NOT depend on shell utilities, Docker, Kubernetes, GPU drivers or an ML framework. |
| NFR-014 | Filesystem and path handling MUST be cross-platform and must not assume POSIX-only path semantics. |
| NFR-015 | From `1.x` onward, every fifth-patch milestone (`vX.Y.5`, `vX.Y.10`, ... with X >= 1) MUST pass the single-platform full regression, static/security and packaging gates before publication; Apple Silicon is optional and non-blocking for this channel. |
| NFR-016 | The only publishable `0.x` tag is the exact first-public release `v0.5.0`; its complete single-platform regression, static/security and packaging gates are mandatory. All other `0.x` tags MUST be rejected. |

## 3. Security and privacy

| ID | Requirement |
|---|---|
| NFR-020 | TLS certificate and hostname verification MUST be enabled by default for HTTPS. Non-loopback targets MUST use HTTPS; cleartext HTTP is allowed only for literal loopback hosts in MVP, without credentials. |
| NFR-021 | Credentials MUST be supplied by environment-variable references or supported OS-native secret injection; literal secret values in checked-in config MUST be rejected or strongly warned against. |
| NFR-022 | Secrets MUST be redacted from errors, debug logs, JSON reports, capsules and evidence receipts. |
| NFR-023 | Authorization headers MUST NOT be forwarded across origins or redirects. Cross-origin redirects MUST be rejected. |
| NFR-024 | Request and response bodies MUST have configurable hard byte limits; defaults MUST be conservative and documented. |
| NFR-025 | Network operations MUST have explicit connection and total/read timeouts. |
| NFR-026 | Inference POST requests MUST NOT be retried automatically because retries can duplicate expensive or stateful server work. |
| NFR-027 | InferSeal MUST NOT execute, import or deserialize model artifacts, user Python files, plugins or test-suite code. |
| NFR-028 | Replay capsule extraction MUST defend against path traversal, duplicate archive names, oversized entries and hash mismatch. |
| NFR-029 | No telemetry or remote reporting is permitted by default; the product must operate without a DevSpecOps-hosted service. |
| NFR-030 | Live request/response payload capture MUST be off by default. All data-retention options must be explicit and documented. |
| NFR-031 | Users MUST be warned to run tests only against endpoints they are authorized to access; automatic network scanning/discovery is out of scope. |

## 4. Reliability and correctness

| ID | Requirement |
|---|---|
| NFR-040 | Invalid configuration, unsupported capabilities and incomplete verification MUST produce explicit non-PASS outcomes. |
| NFR-041 | Domain logic, protocol parsing, policy evaluation and report generation MUST be deterministic for identical serialized inputs and tool version. |
| NFR-042 | The tool MUST distinguish observed model nondeterminism from InferSeal nondeterminism; it cannot promise repeated output equality from a nondeterministic endpoint. |
| NFR-043 | Reports MUST use a versioned schema and include the schema version. Unknown major schema versions MUST be rejected by strict readers. |
| NFR-044 | Public API compatibility policy MUST be documented before 1.0; breaking changes after 1.0 require a major version. |
| NFR-045 | All output comparisons MUST use explicit numeric/type semantics and must not rely on implicit Python coercion. |
| NFR-046 | Latency percentiles MUST use one documented algorithm across supported platforms. |

## 5. Performance and resource bounds

| ID | Requirement |
|---|---|
| NFR-050 | The tool MUST bound suite file size, per-line size, tensor element count, HTTP request bytes, response bytes, capsule archive/member/expanded size, test count and benchmark request count. |
| NFR-051 | Network, HTTP body and benchmark defaults MUST be configurable within hard safety ceilings. Suite/parser and capsule archive limits are deliberately fixed hard safety ceilings in MVP. |
| NFR-052 | MVP suite execution and benchmark requests MUST be sequential and preserve deterministic order. |
| NFR-053 | The tool SHOULD stream JSONL source parsing and report aggregation rather than materialising an unbounded file. The implemented suite loader reads one UTF-8 line at a time, while retaining at most 10,000 parsed cases in its returned immutable tuple; source file/line limits are 16 MiB/1 MiB. |
| NFR-054 | The tool MUST NOT retain all benchmark response bodies; only bounded diagnostics and aggregates are retained. |
| NFR-055 | The benchmark MUST clearly label client-observed end-to-end latency and MUST NOT describe it as pure model compute time. |

## 6. Usability and automation

| ID | Requirement |
|---|---|
| NFR-060 | A basic inspection MUST be achievable with a small JSON target config and one CLI command. |
| NFR-061 | CLI output MUST be human-readable by default and machine-readable on demand through `--format json`; machine-readable errors must use the versioned `inferseal.cli-error.v1` envelope on stderr. |
| NFR-062 | Stable exit codes MUST make the tool suitable for CI/CD. |
| NFR-063 | Commands MUST be non-interactive when configuration and inputs are supplied. |
| NFR-064 | Discovery-generated files MUST be drafts and MUST not silently become trusted policy or expected-output baselines. |
| NFR-065 | Every skip, unsupported feature and low-confidence measurement MUST be visible in the report and in the default human gate summary. |

## 7. Maintainability and quality

| ID | Requirement |
|---|---|
| NFR-070 | Production code MUST use type annotations and pass strict mypy checks for the declared Python floor. |
| NFR-071 | Ruff lint/format checks, pytest, Bandit and package validation MUST be part of local validation. |
| NFR-072 | Unit, protocol contract, integration, security and packaging tests MUST be separated and independently runnable. |
| NFR-073 | No test may require a public internet endpoint; deterministic local test servers and fixtures MUST cover protocol behavior. |
| NFR-074 | Architecture decisions, public contracts, limitations and compatibility policy MUST be documented. |
| NFR-075 | Every public report/config/policy/capsule schema change MUST include migration or compatibility tests. |
| NFR-076 | Before a 1.0.0 release, `Requires-Python` MUST not admit stable interpreter minors outside the explicitly tested support matrix; either add the interpreter to the matrix or set an upper bound. |
| NFR-077 | The 1.x line MUST preserve the approved Python API, CLI semantics, exit-code meanings and existing versioned schema contracts; incompatible data formats MUST use new schema identifiers. |

## 8. Accessibility and output clarity

| ID | Requirement |
|---|---|
| NFR-080 | Terminal output MUST support non-colour environments and CI logs. |
| NFR-081 | Machine output MUST not rely on terminal colour or presentation-only fields. |
| NFR-082 | Error messages SHOULD provide a safe reason and actionable next step without leaking payloads or credentials. |

## Review closure notes (2026-12-31)

- NFR-053 is implemented as bounded line-by-line JSONL parsing. The loader does not retain the raw file/text or a `splitlines()` copy; it does retain the validated `TestCase` objects (hard capped at 10,000) because downstream suite execution/fingerprinting is ordered and repeatable. This is bounded eager domain materialisation, not an unbounded streaming execution engine.
- NFR-061 is implemented with human-readable terminal output by default, per-leaf-command `--format json`, and the versioned `cli-error.v1` machine-readable error envelope, including argparse failures. The top-level `--help`/`--version` remain argparse-managed and are not JSON report commands.
- NFR-010–NFR-012 support intent and the 25-configuration mandatory major gate are documented in [SUPPORT_CONTRACT.md](SUPPORT_CONTRACT.md). The Apple Silicon lane is optional/non-blocking pending test-machine infrastructure normalization. Each required platform/interpreter configuration is considered passing only when its corresponding GitHub Actions execution is successful.


## Phase 14 cryptographic evidence requirements

- Signed evidence MUST use DSSE PAE over the exact payloadType and serialized in-toto Statement bytes; implementations MUST NOT sign a normalized/reconstructed statement after decoding a different payload buffer.
- Trust MUST come only from the caller-supplied offline trust policy. An envelope `keyid` MUST NOT establish trust. Duplicate public key material MUST be rejected and thresholds MUST count distinct trusted keys only.
- A valid signature MUST authenticate the exact bounded receipt/capsule byte stream and its size/schema/artifact kind. The existing receipt/capsule validators MUST consume the same in-memory artifact bytes used for digest verification.
- Private key material and passphrases MUST remain outside all public reports, logs, receipts, envelopes and trust files. Literal passwords MUST NOT be accepted on the command line.
- Signing MUST remain an explicitly selected optional extra; the base package and ordinary non-signing commands MUST NOT import cryptography.
- Verification MUST be offline by default and MUST NOT claim online revocation freshness, trusted time, model correctness or accuracy from a signature alone.
