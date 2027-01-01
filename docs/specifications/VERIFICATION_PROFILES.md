# Verification Profiles

- Document ID: IG-PROFILES-001
- Version: 1.0.0
- Status: PHASE 11 IMPLEMENTATION SPECIFICATION (development-only; not in PyPI 1.0.0)
- Related ADR: [ADR-0023](../adr/ADR-0023-verification-profiles.md)
- Roadmap: [Phase 11–15 roadmap](ROADMAP_TO_1.5.0.md)

## Purpose and compatibility boundary

A verification profile chooses a deterministic subset of an existing golden suite and places explicit ceilings on selected-case inference work. It is an execution plan, not a change to the suite, endpoint contract, gate policy or model-quality threshold. The feature is additive to the 1.x development line. It does not change `suite.v1`, existing public runner signatures, or the existing golden/comparison/parity/gate report schemas. Profile input and profile execution evidence use new independently versioned documents:

- `inferseal.verification-profile.v1`
- `inferseal.profiled-execution-report.v1`

Without `--profile`, the existing command and Python API paths retain their existing behavior. The published `inferseal==1.0.0` wheel remains unchanged.

## Profile document

A profile is a strict UTF-8 JSON object, maximum 65,536 bytes, with no BOM, duplicate object keys, non-finite numeric values or unknown properties. Its schema is `src/inferseal/schemas/verification-profile.v1.schema.json`. The loader accepts either a built-in name (`smoke`, `standard`, `deep`) or a path to such a document.

| Field | Meaning |
|---|---|
| `schema_version` | Must be `inferseal.verification-profile.v1`. |
| `profile_id` | Lowercase stable identifier, 1–64 characters. |
| `include_labels` | Optional unique labels. A case is eligible when it has any listed label. |
| `include_case_ids` | Optional unique case IDs. ID and label includes combine with OR semantics. |
| `exclude_labels` | Optional unique labels; any matching case is excluded. |
| `exclude_case_ids` | Optional unique case IDs; exclusions always override includes. |
| `max_cases` | Optional cap on selected cases, 1–10,000. |
| `max_requests` | Optional cap on selected-case inference request attempts, 1–2,000. |
| `max_duration_seconds` | Optional best-effort wall-clock budget, 0.01–3,600 seconds. |
| `minimum_coverage` | Optional minimum selected fraction of the complete source suite, 0–1. Applied by test/compare/parity and also as a lower bound for gate mode. |
| `minimum_gate_coverage` | Optional gate-only minimum selected fraction, greater than 0 and at most 1. Required for `gate --profile`; applied before network work. |

A profile with no include selectors makes every case eligible before exclusions. A profile that selects no cases is a configuration error; it never falls back to another profile or the complete suite. Selection preserves source suite order, does not sample randomly, and emits every omitted case with one stable reason: `EXCLUDED_BY_CASE_ID`, `EXCLUDED_BY_LABEL`, `NOT_SELECTED_BY_PROFILE`, `MAX_CASES_LIMIT` or `MAX_REQUESTS_LIMIT`.

## Built-in profiles

| Profile | Selection | `max_cases` | `max_requests` | Duration budget | Gate coverage floor |
|---|---|---:|---:|---:|---:|
| `smoke` | label `smoke` | 50 | 100 | 60 s | 10% |
| `standard` | labels `smoke` OR `standard` | 250 | 500 | 300 s | 50% |
| `deep` | all cases | 10,000 | 2,000 | 1,800 s | 100% |

`deep` additionally has `minimum_coverage=1.0`, so an explicit `max_cases`/`max_requests` cap that would truncate the suite fails during selection rather than silently degrading the full-suite profile.

The built-ins are conservative defaults, not a guarantee that a particular deployment or model has enough labelled cases. For reproducible CI, maintainers should label golden cases deliberately and inspect the coverage ledger in the generated report.

## Request accounting and hard limits

`max_requests` counts inference request attempts attributable to the selected cases. The multiplier is applied before execution:

- `test`: 1 request per selected case.
- `compare`: 2 requests per selected case (baseline, then candidate).
- `parity`: one request per selected case per configured target (2–8 targets).
- `gate`: 1 request per selected case when `golden.suite` is required, plus 2 when `differential.comparison` is required. If both are required, both operations are counted.

The effective ceiling is the smaller of the profile's `max_requests` and the implementation hard limit of 2,000 attempts. `max_cases` is also capped at 10,000. The selection phase computes planned attempts and fails before network work when even one case cannot fit the request budget or when selected coverage is below the effective minimum.

Discovery and metadata-refresh GETs are not inference request attempts and remain subject to the transport's own timeout/response bounds and parity preflight rules. Gate benchmark warm-up and measured requests remain governed by their separate benchmark request-count and duration limits; they are not silently charged to the profile's selected-case request budget. Profiled parity preserves its existing all-target preflight: no inference POST is sent unless every configured target's required preflight reaches PASS.

## Wall-clock behavior

The duration budget is deliberately best-effort rather than a hard process kill. The engine checks the monotonic deadline at selected-case boundaries and, for gate, before each required policy check. Discovery/preflight and a network operation already in progress are allowed to finish under the endpoint's configured transport timeouts. This avoids abandoning an active inference request in a way that would make its side effects and evidence ambiguous.

When a deadline has expired, no further selected case/check starts. Unstarted selected cases are recorded as `NOT_RUN`; an in-flight case is recorded as started and its request attempts are counted. The outer profile report becomes `ERROR` if execution overruns the profile duration or any selected case remains `NOT_RUN`, even when the completed subset itself passed. A profile budget is therefore not a substitute for setting sensible endpoint timeouts.

A complete execution of a deliberately selected subset may return `PASS`, but that result applies only to the selected profile scope. The report retains the total-suite coverage ratio and explicitly sets `profiled_result_is_full_suite_coverage=false` whenever source cases were omitted. Consumers must not interpret that scoped `PASS` as a full-suite verification result.

## Gate coverage is explicit

A profile used with `gate --profile` must set `minimum_gate_coverage`. This field is separate from `minimum_coverage`, so a smoke or standard profile can run a smaller subset in a test/compare/parity workflow without inheriting an unintended gate-wide coverage floor. Gate mode uses the greater of the two values and evaluates it against the complete suite before any network call. The original profile document and its fingerprint remain unchanged in the report.

The gate still evaluates every required policy check. Profile selection does not remove checks, modify policy thresholds, turn unsupported checks into skips, or change the `PASS`/`FAIL`/`ERROR` truth table. A required check that is skipped, unstarted or incomplete prevents `PASS`. A complete gate over a profile subset can pass only when the explicit gate-coverage floor is met; it is still evidence for that selected scope and is never represented as full-suite coverage when cases were omitted. Profiles do not provide a way to weaken a policy.

## Report contract

`inferseal.profiled-execution-report.v1` is an additive outer envelope. It records:

- the exact profile document and its canonical SHA-256 fingerprint;
- total, eligible, selected and omitted case counts;
- selected case IDs and every omitted case ID with a reason;
- actual suite coverage and both configured coverage floors;
- request multiplier, planned request attempts, effective maximum and actual attempts;
- per-operation started and `NOT_RUN` case IDs;
- elapsed time, the time budget and its best-effort enforcement semantics;
- the original report/receipt as a nested object, retaining its original schema version and meaning.

For parity, the envelope includes the SHA-256 digest of the original capsule and explicitly states that this is an identity digest, not a claim that capsule authenticity has been verified. A temporary selected-case capsule is used only to reuse the existing offline verification and all-target preflight path; the source capsule is never rewritten.

Reports do not include raw inference tensors, credentials or arbitrary response bodies. They are evidence of the selected execution and its coverage, not proof of model correctness, statistical representativeness, an atomic deployment snapshot or a calibrated model-accuracy measure.

## CLI and Python interfaces

The CLI adds optional `--profile` to `test`, `compare`, `parity` and `gate`. Profiled `test` also accepts `--report`; the output is always the new outer report. The `gate` command still requires `--report`; when `--profile` is present, `--suite` is mandatory and the result is the profiled envelope containing the unchanged gate receipt. `compare --profile` does not accept `--max-mismatch-examples`; the complete bounded details remain in its versioned JSON evidence.

The additive Python entry points are:

- `load_verification_profile`
- `select_profile_cases`
- `run_profiled_golden_suite`
- `compare_profiled_suite`
- `compare_profiled_capsule_matrix`
- `run_profiled_gate`

The legacy `run_golden_suite`, `compare_suite`, `compare_capsule_matrix` and `run_gate` signatures are unchanged.
