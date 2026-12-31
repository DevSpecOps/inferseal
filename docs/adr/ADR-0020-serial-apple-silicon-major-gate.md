# ADR-0020: Serialize the Mandatory Apple Silicon Major-Release Gate

- Status: PROPOSED — implementation and hosted acceptance criteria PASS; owner ratification pending
- Decision date: 2026-12-31
- Scope: major-release CI and exact-tag PyPI publication workflows

## Context

The major-release support contract covers six platform/architecture pairs across CPython 3.11–3.15, for 30 required compatibility configurations. The initial workflow represented all 30 as independent matrix jobs, allowing five Apple Silicon macOS jobs to request hosted M1 runners at the same time.

On PR #12, non-Apple-Silicon legs completed. Apple Silicon jobs experienced runner allocation delays/cancellation. A targeted retry later obtained an M1 runner and passed the full test suite on CPython 3.11 (298 tests, 424 subtests) after a clean hash-locked dependency audit. However, the GitHub Actions API exposed multiple same-name queued check-run records for that one target while the successful execution and workflow conclusion disagreed with the PR check's pending state. Re-running the same matrix child is therefore not a dependable operational recovery mechanism. The available evidence points to hosted macOS runner capacity/check-run behavior, not a package failure.

## Decision proposed

Preserve all 30 platform/interpreter combinations but change their scheduling topology:

1. Keep five non-Apple-Silicon platform/architecture pairs × five CPython minors as 25 independent parallel matrix jobs: Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64.
2. Replace the five concurrent Apple Silicon matrix jobs with one mandatory job on native `macos-26` ARM64. On that single M1 runner, set up CPython 3.11, 3.12, 3.13, 3.14 and 3.15 sequentially. For each interpreter, independently install `requirements-test.lock` with hashes, run `pip-audit --require-hashes`, and execute the complete pytest suite. Assert the runner is Darwin/ARM64 before running tests.
3. Give the PR Apple Silicon job its own concurrency group and no `needs` dependency. A targeted retry must not replay the 25 other platform configurations. A newer PR run may supersede an older queued ARM job for the same PR.
4. Apply the same 25-plus-one topology to the exact-tag publish workflow. The Apple Silicon job may depend on the build/metadata classifier only; the PyPI publish job requires the build, all 25 matrix jobs, and all five serial Apple Silicon interpreter runs to succeed. Non-major release channels keep their current skip policy.
5. Keep unavailable/cancelled/queued Apple Silicon work as a hard major-release blocker. Never use `continue-on-error`, silently skip a version, or turn infrastructure unavailability into PASS.

## Alternatives considered

- **Keep five concurrent Apple Silicon jobs and retry them:** rejected because it retains five simultaneous hosted runner requests and the observed duplicate/pending check-run problem.
- **Remove Apple Silicon from the major gate or make it informational:** rejected because that would weaken the declared support contract and omit a required architecture.
- **Use a self-hosted M1 runner:** deferred. It introduces hardware ownership, runner patching, isolation, credential and availability obligations. Reconsider only if serial hosted allocation remains unreliable after the change.
- **Run only CPython 3.11 on Apple Silicon:** rejected because the declared support contract requires 3.11–3.15 on every declared platform/architecture.

## Consequences

- The 30 required configurations remain unchanged: 25 parallel jobs plus five sequential test runs in one Apple Silicon job.
- Apple Silicon now consumes one M1 runner allocation per workflow, reducing capacity pressure and isolating retries from the other platforms. Total wall-clock time for the five Apple Silicon versions may increase because they run sequentially.
- The single ARM job has a longer timeout and emits separate setup, audit and pytest steps for each Python minor, preserving per-interpreter evidence.
- Local workflow validation must assert the exact five Python versions, one native ARM runner, five locked installs, five audits, five full test runs, and a fail-closed exact-tag publish dependency.
- This decision changes scheduling only. It does not change supported platforms, interpreters, package metadata, runtime behavior or release requirements.

## Acceptance criteria

- CI and publish workflows each validate as 25 matrix jobs plus one serial Apple Silicon job covering all 30 configurations.
- Actionlint and local validator tests pass.
- The new PR workflow run completes the serial M1 job for all five CPython versions and all 25 matrix legs successfully.
- Exact-tag release workflow repeats both gates and cannot publish unless both succeed.

This ADR remains proposed until the owner reviews the operational trade-off and explicitly ratifies the serial scheduling topology. Hosted end-to-end evidence is now recorded in the validation section below.


## Validation evidence — 2027-01-01

PR #12 commit `d5a83273e93eaf16db340def20580e8e8a4dc27e`, workflow run `53037621584`:

- All 25 non-Apple-Silicon platform/interpreter jobs succeeded.
- The mandatory native Apple Silicon ARM64 job on `macos-26` succeeded, sequentially installing, auditing and running the full test suite on CPython 3.11, 3.12, 3.13, 3.14 and 3.15.
- All three baseline jobs succeeded.
- The only skipped check is the explicitly optional/non-blocking Apple Silicon dispatch job.
- PR check rollup: 29 `SUCCESS`, one `SKIPPED`, zero failed and zero pending required jobs.

The hosted acceptance criteria in this ADR are now satisfied. The ADR remains PROPOSED until the project owner explicitly ratifies the serial scheduling topology and accepts its longer single-runner wall-clock trade-off. This evidence does not waive any platform/interpreter configuration or the exact-tag release gate.
