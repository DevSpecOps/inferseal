# ADR-0020: Keep Apple Silicon Verification Available but Non-Blocking

- Status: ACCEPTED WITH TEMPORARY NON-BLOCKING SCOPE
- Decision date: 2027-01-01
- Owner approval: confirmed in project conversation on 2027-01-01
- Scope: major-release CI and exact-tag PyPI publication workflows
- Review trigger: test-machine infrastructure has normalized and reliable Apple Silicon capacity is available

## Context

InferSeal's intended compatibility set includes Linux x86_64/ARM64, Windows x86_64/ARM64, macOS Intel x86_64 and Apple Silicon ARM64 across CPython 3.11–3.15. The initial major-release design required all 30 platform/interpreter combinations. Five concurrent M1 requests caused runner allocation delays and confusing duplicate queued check-run records. A serial native `macos-26` job was introduced and successfully exercised all five CPython versions in hosted runs.

The owner has now clarified that the current test-machine situation is not reliable enough to make Apple Silicon a release blocker. The residual risks in `docs/security/THREAT_MODEL.md` were also explicitly accepted as justified limitations for the 1.0.0 scope. This operational decision takes precedence over the earlier six-platform mandatory release matrix until test-machine infrastructure normalizes.

## Decision

1. **Mandatory major-release gate:** keep five platform/architecture pairs × five CPython minors as the required 25 configurations: Linux x86_64, Linux ARM64, Windows x86_64, Windows ARM64 and macOS Intel x86_64. Every required configuration independently installs the hash-locked test dependencies, runs `pip-audit --require-hashes` and executes the full pytest suite.
2. **Apple Silicon lane:** preserve a separate manually dispatched `workflow_dispatch` job on native `macos-26`. It sequentially sets up CPython 3.11–3.15, audits the locked test dependencies and runs the full test suite for each interpreter. Do not mask failures with `continue-on-error`: a manually requested run must report its actual PASS/FAIL result. It must not run automatically on pull requests and must not be a dependency of the PyPI publisher; optionality is enforced by isolation, not by hiding failures.
3. **Exact-tag publication:** the major release publisher requires the successful build/metadata/package gate and all 25 mandatory matrix jobs. It does not depend on Apple Silicon job existence, scheduling, conclusion or runner availability.
4. **Status reporting:** optional Apple Silicon status is reported truthfully as PASS, FAIL, CANCELLED, QUEUED or NOT RUN. No missing or failed optional result may be represented as PASS. The distinction between non-blocking and passed must remain explicit in release notes/evidence.
5. **Temporary policy:** revisit this ADR when the owner confirms the test-machine infrastructure is normalized. Restore Apple Silicon as a mandatory gate only through a deliberate policy change, updated workflow/validator/tests/support contract, and hosted evidence on the restored required lane.
6. **No coverage claim by metadata:** the project may continue to list Apple Silicon as an intended compatibility target, but release eligibility does not certify it while the optional lane is not run.

## Alternatives considered

- **Keep Apple Silicon mandatory with serial scheduling:** rejected for the current period because even one hosted M1 allocation remains vulnerable to unavailable test-machine capacity and must not block a release under the owner's stated operational constraints.
- **Remove Apple Silicon testing entirely:** rejected; an opt-in five-version lane retains useful early compatibility evidence.
- **Require only CPython 3.11 on Apple Silicon:** rejected; when the optional lane is run, it should continue to cover the full declared CPython 3.11–3.15 set.
- **Treat absent Apple Silicon results as PASS:** rejected; optional means non-blocking, not passed.

## Consequences

- Major releases have 25 release-blocking platform/interpreter configurations, not 30.
- The 25 required configurations remain strict; any required job failure or unavailability blocks publication.
- Apple Silicon tests can be run manually when a suitable runner is available and provide useful evidence without holding up release delivery.
- The package's intended Apple Silicon compatibility is not release-certified for a given commit unless the optional job actually passes for that commit.
- The temporary exception must be reviewed when dedicated/reliable test-machine capacity normalizes.

## Validation history

- Before this policy amendment, hosted PR run `53037621584` passed 25 parallel platform/interpreter jobs and the serial Apple Silicon job for all five CPython versions.
- Hosted run `53059593132` on commit `9d40ec8` also passed the full then-mandatory set. Those results remain valid historical test evidence for that commit; they do not make Apple Silicon mandatory under this amended policy.
- The amended workflow must be validated on the current PR head: 25 required configurations pass; optional Apple Silicon remains manual/non-blocking; the publish dependency graph excludes Apple Silicon.

## Owner risk disposition

On 2027-01-01 the owner explicitly accepted the residual risks listed in `docs/security/THREAT_MODEL.md` as justified for the present InferSeal release scope and operating constraints. The risk register remains published and controls remain in effect; acceptance is not a claim that those risks have been eliminated or independently audited.
