# InferSeal Foundation API and Input Contracts

- Version: 0.1.0-draft
- Status: Phase 1 implementation contract; subject to the 1.0 public API freeze.

This document records the concrete foundations introduced in Phase 1. It does not claim that endpoint operations are available yet. The initial CLI intentionally exposes only `--help` and `--version`; protocol commands are added only alongside working implementations and tests.

## Runtime and package

- Distribution and import namespace: `inferseal`.
- Runtime: CPython 3.11+.
- Runtime dependencies: none; Standard Library only.
- Source layout: `src/inferseal/`.
- Entry point: `inferseal = inferseal.cli:main`.
- Typed-package marker: PEP 561 `py.typed` is included in the wheel.
- Current development version: `0.1.0`; this does not imply a PyPI release.

## Target configuration (`inferseal.target.v1`)

A UTF-8 JSON object has required fields `schema_version`, `protocol`, `base_url` and `model_name`. The only initial protocol is `kserve-v2-rest`. Optional fields are `model_version`, `auth_env`, `ca_bundle`, `connect_timeout_seconds`, `read_timeout_seconds`, `max_request_bytes` and `max_response_bytes`.

Credentials are never stored as values. `auth_env` names the environment variable to resolve later. Unknown fields, duplicate JSON object keys, non-finite numbers, embedded URL credentials, URL query/fragment components and unsafe URL paths are rejected. HTTPS is required for remote targets; cleartext HTTP is accepted only for literal loopback targets and cannot be combined with credentials. Defaults are 5 seconds connect timeout, 30 seconds read timeout, 1 MiB request bytes and 8 MiB response bytes. Timeouts are capped at 300 seconds; byte limits are capped at 1 GiB.

## Policy (`inferseal.policy.v1`)

A UTF-8 JSON object has required fields `schema_version`, `policy_id` and non-empty `required_checks`. Check IDs are unique lowercase identifiers. Optional fields are `atol` and `rtol` (finite, non-negative numbers) and `minimum_benchmark_samples` (positive integer, default 30). Empty policies are invalid and cannot result in vacuous PASS.

## Golden suite (`inferseal.suite.v1`)

A UTF-8 JSONL file starts with exactly one header object containing `schema_version`. Each subsequent non-empty line is one test case with `case_id` and non-empty `inputs`; optional fields are `expected_outputs`, `atol`, `rtol` and `labels`. Each tensor has `name`, `datatype`, `shape` and `data`. Test-case order is preserved and IDs must be unique.

The loader rejects duplicate keys, non-finite numbers, unknown fields, malformed UTF-8, BOMs, invalid tensor shape/data counts, ragged nested arrays, duplicate tensor names and oversized input. Limits are 16 MiB per suite, 1 MiB per line and 10,000 test cases. The JSON Schema resource documents each JSONL line; stream-level rules are enforced by the loader.

## Domain outcomes

- Gate outcomes: `PASS`, `FAIL`, `ERROR`.
- Check states: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `NOT_RUN`.
- A required check omitted from results is counted as `NOT_RUN`.
- Empty required-check coverage and any required `ERROR`, `SKIPPED` or `NOT_RUN` state yield gate `ERROR`.
- A fully executed required set with at least one failure yields `FAIL`; only a fully executed all-pass required set yields `PASS`.

CLI exit codes follow `CLI_SPECIFICATION.md`: 0 through 5.

## Canonical JSON

Schema IDs use stable URNs such as `urn:inferseal:schema:target:v1`, avoiding an unowned placeholder domain. Canonicalization ID: `inferseal.canonical-json.v1`. Object keys are sorted; separators are compact; UTF-8 is used; NaN/Infinity and non-string object keys are rejected. Arrays retain order. SHA-256 helpers return lowercase hexadecimal digests. These hashes are integrity fingerprints, not digital signatures or proof of author identity.
