# InferSeal CLI Specification

- Document ID: IG-CLI-001
- Version: 0.1.0-draft
- Executable: `inferseal`
- Status: DRAFT

## 1. CLI design principles

- Commands are non-interactive when required inputs are supplied.
- Human-readable text is the default; `--json` or `--report PATH` enables machine consumption.
- Every command has bounded execution and meaningful error output.
- Secrets are supplied by environment variable references, never command-line literal values.
- No command silently modifies a trusted contract, policy or baseline.

## 2. Target configuration

Commands normally receive `--config target.json`. The target config contains protocol, base URL, model name/version, optional auth environment-variable name, TLS CA settings, timeouts and byte limits. It MUST NOT contain the credential value itself.

## 3. Commands

### `inferseal discover`

```text
inferseal discover --url https://host:port --model MODEL [--version VERSION] --out DIR
```

Performs metadata/health discovery only. It generates draft target config and contract files. It does not send an inference request unless an explicit future `--probe` option is supplied. The command must prominently label generated artifacts as drafts.

### `inferseal inspect`

```text
inferseal inspect --config target.json [--report report.json] [--json]
```

Runs server liveness/readiness, server metadata, model readiness and model metadata checks.

### `inferseal contract`

```text
inferseal contract freeze --target target.json --out contract.lock.json
inferseal contract diff --target target.json --lock contract.lock.json
```

`freeze` performs metadata discovery and explicitly creates a reviewed lock. The initial implementation uses exclusive-create semantics and always refuses to overwrite an existing lock. `diff` is read-only and returns PASS for compatible/additive changes, FAIL for breaking changes and ERROR for unclassified identity changes or incomplete discovery.

### `inferseal test`

```text
inferseal test --target target.json --suite golden.jsonl
```

Executes cases sequentially, validates input and output contracts, and compares optional expected outputs. A case without expected outputs performs response-structure validation only and explicitly reports that value comparison was not performed. Every case issues at most one inference POST; POST requests are never retried and redirects are not followed.

### `inferseal benchmark`

```text
inferseal benchmark --config target.json --requests 100 [--warmup 10] [--report report.json]
```

Runs sequential warm-up and measured requests. It is not a distributed load generator.

### `inferseal compare`

```text
inferseal compare --baseline baseline-target.json --candidate candidate-target.json --suite golden.jsonl [--report diff.json]
```

Sends identical test cases to two endpoints and generates the Differential Failure Atlas.

### `inferseal gate`

```text
inferseal gate --config target.json --suite golden.jsonl --policy policy.json [--contract contract.lock.json] [--report report.json]
```

Runs only the checks required by the explicit policy plus mandatory gate integrity checks. It emits PASS, FAIL or ERROR and an evidence receipt. Benchmark checks are run only when required by policy.

### `inferseal capsule`

```text
inferseal capsule export --report report.json --case-id CASE_ID --out failure.iscapsule
inferseal capsule verify failure.iscapsule
```

Exports explicit test inputs and expected outputs with manifest and hashes; verifies the archive without a network call.

### `inferseal replay`

```text
inferseal replay failure.iscapsule --config target.json [--report replay.json]
```

Executes the capsule's permitted cases against a selected target endpoint. Capsule metadata must not override target credentials or security settings.

### `inferseal verify`

```text
inferseal verify report.json
inferseal verify --capsule failure.iscapsule
```

Verifies report/capsule structure, hashes, supported schema version and coverage consistency offline.

### Global options

Proposed common options: `--version`, `--help`, `--quiet`, `--no-color`, `--json`, `--timeout`, and `--max-response-bytes`. Exact option availability is command-specific and must be documented in generated help.

## 4. Exit codes

| Code | Meaning |
|---:|---|
| 0 | Command completed successfully; gate outcome PASS. |
| 1 | Verification completed and gate outcome is FAIL. |
| 2 | Invalid CLI arguments, configuration, policy, suite or unsupported schema input. |
| 3 | Gate outcome ERROR: endpoint transport/protocol failure, timeout, unsupported required capability or incomplete required execution. |
| 4 | Evidence/capsule integrity or safety validation failure. |
| 5 | Unexpected internal error; the tool must not print secrets or full payloads. |

Non-gate informational commands return 0 when their requested operation succeeds. They return 2–5 for the corresponding errors.

## 5. Output stability

Human output is for operators and may evolve within documented limits. Exit codes, JSON schema versions, stable check IDs and documented CLI options are compatibility surfaces. Machine output must not rely on ANSI color or decorative glyphs.
