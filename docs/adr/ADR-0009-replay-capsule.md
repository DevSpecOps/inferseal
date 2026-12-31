# ADR-0009: Portable Replay Capsules

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

A CI failure is difficult to reproduce when its test vector, expected output and contract context are distributed across a workspace or ephemeral runner.

## Decision

Define a portable `.iscapsule` archive with exactly four ZIP members: `manifest.json`, `contract.lock.json`, `policy.json` and `suite.jsonl`. The suite member contains only explicitly selected golden cases, including expected outputs when present. The policy and contract lock are embedded as validated versioned documents.

The archive profile is deterministic: `ZIP_STORED`, canonical sorted member names (`contract.lock.json`, `manifest.json`, `policy.json`, `suite.jsonl`), fixed 1980-01-01 timestamp, normalized regular-file permissions and canonical UTF-8 JSON/JSONL members. The manifest contains each data member byte length and SHA-256, tool/format versions, ordered case IDs, policy ID and contract fingerprint; the manifest itself has a canonical SHA-256 digest.

Live traffic capture is not supported. Credentials, target URLs/security settings, environment-variable values and live request/response data are never added. A capsule can be verified offline and replayed against an independently supplied target. Replay performs discovery and contract diff before any inference POST. Breaking or unclassified contract changes stop before replay; compatible/additive changes permit sequential golden cases. POST requests are never retried.

Capsule integrity hashes provide consistency/integrity checking, not creator authenticity or a digital signature.

## Consequences

- Capsule format and parser are security-sensitive public contracts and use the exact member allowlist above; no archive member path is extracted to disk.
- Import rejects absolute/traversal/backslash/drive paths, duplicate names, unexpected members, symlinks/non-regular members, encryption, compression, comments/extra fields, unsupported format versions, oversized archives/members/expanded data, noncanonical ZIP structure, CRC/length mismatch and member/manifest hash mismatch. Manifest JSON has strict UTF-8/duplicate-key/non-finite/depth limits.
- Hard bounds: 32 MiB archive, 16 MiB per content member, 1 MiB manifest and 32 MiB expanded content; suite loader additionally enforces its own JSONL and case limits.
- Temporary files use fixed names in a private temporary directory only after all ZIP member names, sizes and hashes have been validated; no untrusted archive path is used for extraction. Embedded suite/policy/lock are parsed by the existing strict versioned loaders.
- Capsule export uses exclusive-create and never overwrites an existing artifact.
- Successful offline verification states explicitly that endpoint access was not performed and creator authenticity was not verified.
- Replay uses the caller-selected `TargetConfig` only; no endpoint, credentials, CA path or TLS override is loaded from a capsule. The embedded policy supplies golden-suite tolerances; replay does not claim to re-execute the entire policy check set (such as benchmark or differential checks), and its report states this explicitly.
