# ADR-0009: Portable Replay Capsules

- Status: ACCEPTED IN PRINCIPLE
- Decision date: 2026-12-31

## Context

A CI failure is difficult to reproduce when its test vector, expected output and contract context are distributed across a workspace or ephemeral runner.

## Decision

Define a portable `.iscapsule` archive containing selected explicit test cases, optional expected outputs, contract context, format manifest and per-member hashes. The archive is verified offline and can be replayed against a separately selected endpoint.

Live traffic capture is disabled by default. Credentials are never included. Capsule hashes verify content consistency but do not authenticate the creator.

## Consequences

- Capsule format and parser become security-sensitive public contracts.
- ZIP extraction must reject path traversal, duplicate members, symlinks and oversized entries.
- Deterministic archive metadata is required for reproducible artifacts.
