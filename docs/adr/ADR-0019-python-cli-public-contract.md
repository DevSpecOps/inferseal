# ADR-0019: Freeze the InferSeal Python and CLI Public Contract for 1.x

- Status: ACCEPTED; OWNER-RATIFIED CONTRACT FROZEN FOR 1.x AND EFFECTIVE IN PUBLISHED 1.0.0
- Decision date: 2026-12-31
- Baseline: published `inferseal==0.5.0`

## Context

The initial API document contained an illustrative `InferSeal` facade that is not implemented. Actual public exports are explicit and inspectable through `inferseal.__all__` and `inferseal.public_api.__all__`. Public reports are frozen dataclasses but some nested mappings are mutable. A few application APIs return detached JSON documents rather than dedicated data classes. The exception hierarchy includes internal subclasses that are not exported.

## Decision

1. **No unimplemented facade:** the published 1.0 API does not include an `InferSeal` client/facade class. The supported API starts with the explicit root and `inferseal.public_api` exports; a future facade would require separate design, implementation and review as a new compatibility commitment.
2. **Exports:** freeze the exact allowlists currently snapshot-tested in `tests/test_public_contract.py`. Existing public symbols remain available throughout 1.x; new public exports are additive only. Internal names and modules not in `__all__` are not public compatibility commitments.
3. **Function signatures:** preserve all current parameter names/order/kinds/defaults/meanings in 1.x. New optional parameters are keyword-only with backward-compatible defaults. No positional insertion that changes existing call sites.
4. **Dataclass values:** preserve exported class names, field order/names and enum values. Attribute assignment remains frozen. `GateReport` mapping fields and `ReplayCapsule.manifest` are defensively copied root-level mapping proxies; nested JSON values are not guaranteed deeply immutable. Consumers must treat nested values as read-only. This is explicitly not a deep-immutability promise. Six dataclasses with mapping/open-ended JSON fields are explicitly unhashable; the other immutable value dataclasses are hashable when their field values satisfy the declared types.
5. **Hashability:** `ContractDifference`, `ContractDiff`, `ComparisonReport`, `GateReport`, `ReplayCapsule` and `ReplayReport` are intentionally unhashable because they can contain mutable mappings or open-ended JSON values. Other immutable value dataclasses keep generated value hashes when their fields are hashable.
6. **Dictionary results:** APIs returning JSON-compatible dictionaries continue to return detached JSON documents, not wrappers. Each format has a stable version ID and packaged schema. The caller may mutate its returned dictionary without changing InferSeal-owned state.
7. **Exceptions:** `InferSealError` is the stable catch-all. `HttpStatusError` and `UnsupportedCapabilityError` are the explicitly exported specialized exceptions. Other derived implementation exceptions remain internal and may evolve without an API compatibility guarantee.
8. **CLI:** freeze the current command paths, `discover`/`inspect` alias, option names/defaults, `--format human|json` behavior and exit-code mapping 0–5. Additive commands/options are allowed; removal, renaming or semantic reinterpretation is prohibited in 1.x.
9. **Versioned JSON formats:** follow `SCHEMA_COMPATIBILITY.md`: existing v1 schema IDs/meanings are frozen, incompatible evolution uses a new schema ID/version with an explicit migration path.
10. **Deprecation:** no removal within 1.x. A deprecation requires release notes, a documented replacement, an appropriate warning and a migration period.

## Consequences

- `API_SPECIFICATION.md` describes the implementation, not a fictional client.
- `tests/test_public_contract.py` locks the two export lists, 22 full public function signatures, 23 dataclass constructor signatures/field names/order/types/equality/frozen/hashability status, error relationships, CLI command paths/options/defaults and schema IDs.
- `SCHEMA_COMPATIBILITY.md` and `scripts/validate_schemas.py` define and validate the JSON contracts.
- The published `v1.0.0` tag passed the exact-tag publisher gate: 25 mandatory OS/architecture × CPython configurations and all publisher baseline jobs succeeded before OIDC upload (run `53068863454`). The contract remains frozen for 1.x. Apple Silicon remains an optional manual lane under ADR-0020 until GitHub explicitly confirms hosted macOS ARM64 capacity/scheduling normalization and the full five-version native ARM64 manual lane passes; a separate reviewed owner-approved policy PR is required before restoring it as mandatory.
