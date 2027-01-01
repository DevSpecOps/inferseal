"""Validate required major-release coverage and the optional Apple Silicon lane."""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

EXPECTED_PYTHON_VERSIONS = ("3.11", "3.12", "3.13", "3.14", "3.15")
EXPECTED_MATRIX_PLATFORMS = (
    ("Linux x86_64", "ubuntu-24.04"),
    ("Linux ARM64", "ubuntu-24.04-arm"),
    ("Windows x86_64", "windows-2025"),
    ("Windows ARM64", "windows-11-arm"),
    ("macOS Intel x86_64", "macos-26-intel"),
)
EXPECTED_MATRIX_JOB_COUNT = len(EXPECTED_PYTHON_VERSIONS) * len(
    EXPECTED_MATRIX_PLATFORMS
)
EXPECTED_GRPC_MATRIX_PLATFORMS = (
    ("Linux x86_64", "ubuntu-24.04"),
    ("Linux ARM64", "ubuntu-24.04-arm"),
    ("Windows x86_64", "windows-2025"),
    ("macOS Intel x86_64", "macos-26-intel"),
)
EXPECTED_GRPC_MATRIX_JOB_COUNT = len(EXPECTED_PYTHON_VERSIONS) * len(
    EXPECTED_GRPC_MATRIX_PLATFORMS
)
EXPECTED_SIGNING_MATRIX_PLATFORMS = (
    ("Linux x86_64", "ubuntu-24.04"),
    ("Linux ARM64", "ubuntu-24.04-arm"),
    ("Windows x86_64", "windows-2025"),
    ("Windows ARM64", "windows-11-arm"),
)
EXPECTED_SIGNING_MATRIX_JOB_COUNT = len(EXPECTED_PYTHON_VERSIONS) * len(
    EXPECTED_SIGNING_MATRIX_PLATFORMS
)
EXPECTED_APPLE_SILICON_RUN_COUNT = len(EXPECTED_PYTHON_VERSIONS)
# Total potential coverage includes the optional lane, but only the 25 matrix
# configurations are release-blocking until Apple Silicon infrastructure recovers.
EXPECTED_TOTAL_CONFIGURATIONS = (
    EXPECTED_MATRIX_JOB_COUNT + EXPECTED_APPLE_SILICON_RUN_COUNT
)


def _job_lines(source: str, job_id: str) -> list[str] | None:
    """Return one top-level GitHub Actions job section without the next job."""
    lines = source.splitlines()
    start = next(
        (index for index, line in enumerate(lines) if line == f"  {job_id}:"),
        None,
    )
    if start is None:
        return None
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[index])
        ),
        len(lines),
    )
    return lines[start:end]


def _validate_optional_apple_silicon_job(source: str) -> list[str]:
    """Require a manual, non-blocking native ARM64 lane with full Python coverage."""
    errors: list[str] = []
    lines = _job_lines(source, "apple_silicon_optional")
    if lines is None:
        return ["ci.yml: missing manually-dispatched optional Apple Silicon job"]
    job_text = "\n".join(lines)

    if not any(line.strip() == "runs-on: macos-26" for line in lines):
        errors.append(
            "ci.yml: optional Apple Silicon job must use native macOS 26 ARM64"
        )
    if any(line.strip() in {"strategy:", "matrix:"} for line in lines):
        errors.append(
            "ci.yml: optional Apple Silicon job must use one runner allocation"
        )
    if any(line.strip().startswith("continue-on-error:") for line in lines):
        errors.append(
            "ci.yml: optional Apple Silicon lane must expose genuine failures; "
            "non-blocking behavior comes from manual-only execution and no release dependency"
        )
    if not any(line.strip() == "timeout-minutes: 90" for line in lines):
        errors.append("ci.yml: optional Apple Silicon timeout must be 90 minutes")

    condition = next(
        (line.strip() for line in lines if line.strip().startswith("if:")), ""
    )
    for required in (
        "github.event_name == 'workflow_dispatch'",
        "inputs.run_apple_silicon_optional",
        "!inputs.run_full_gate",
    ):
        if required not in condition:
            errors.append(
                "ci.yml: Apple Silicon lane must be opt-in only through its manual workflow input"
            )
            break
    if "pull_request" in condition:
        errors.append("ci.yml: Apple Silicon must not be a pull-request gate")

    if not any(line.strip() == "concurrency:" for line in lines):
        errors.append(
            "ci.yml: optional Apple Silicon job must isolate its concurrency group"
        )
    if not any("cancel-in-progress: true" in line for line in lines):
        errors.append(
            "ci.yml: superseded optional ARM runs must not accumulate in the queue"
        )

    setup_count = job_text.count("uses: actions/setup-python@")
    if setup_count != EXPECTED_APPLE_SILICON_RUN_COUNT:
        errors.append(
            "ci.yml: optional Apple Silicon job must set up each CPython version exactly "
            f"once; expected {EXPECTED_APPLE_SILICON_RUN_COUNT}, got {setup_count}"
        )
    setup_versions = tuple(
        re.findall(r'^\s*python-version:\s*"([0-9]+\.[0-9]+)"\s*$', job_text, re.M)
    )
    if setup_versions != EXPECTED_PYTHON_VERSIONS:
        errors.append(
            f"ci.yml: optional Apple Silicon job must cover {EXPECTED_PYTHON_VERSIONS}; "
            f"got {setup_versions}"
        )

    command_checks = (
        "python -m pip install --require-hashes -r requirements-test.lock",
        "pip-audit --requirement requirements-test.lock --require-hashes",
        "python -m pytest -q",
    )
    for command in command_checks:
        if job_text.count(command) != EXPECTED_APPLE_SILICON_RUN_COUNT:
            errors.append(
                "ci.yml: optional Apple Silicon lane must install/audit/run the full suite "
                f"for all five Python versions; command {command!r} has the wrong count"
            )
    if "platform.system()" not in job_text or "platform.machine()" not in job_text:
        errors.append("ci.yml: optional lane must assert native Darwin/ARM64 execution")
    return errors


def validate_workflow_text(source: str, workflow_name: str) -> list[str]:
    """Return release matrix configuration errors for a CI or publish workflow."""
    errors: list[str] = []
    job_lines = _job_lines(source, "major_matrix")
    if job_lines is None:
        return [f"{workflow_name}: missing major_matrix job"]
    job_text = "\n".join(job_lines)

    matrix_index = next(
        (i for i, line in enumerate(job_lines) if line == "      matrix:"), None
    )
    if matrix_index is None:
        return [f"{workflow_name}: major_matrix has no strategy.matrix"]
    steps_index = next(
        (
            i
            for i in range(matrix_index + 1, len(job_lines))
            if job_lines[i] == "    steps:"
        ),
        None,
    )
    if steps_index is None:
        return [f"{workflow_name}: could not delimit major_matrix configuration"]
    matrix_lines = job_lines[matrix_index + 1 : steps_index]

    python_values: tuple[str, ...] | None = None
    for line in matrix_lines:
        match = re.fullmatch(r"\s{8}python-version:\s*(\[.*\])", line)
        if match is not None:
            try:
                parsed = ast.literal_eval(match.group(1))
            except (SyntaxError, ValueError):
                errors.append(f"{workflow_name}: python-version must be a literal list")
                break
            if not isinstance(parsed, list) or not all(
                isinstance(item, str) for item in parsed
            ):
                errors.append(f"{workflow_name}: python-version must be a string list")
            else:
                python_values = tuple(parsed)
            break
    if python_values is None:
        errors.append(f"{workflow_name}: missing python-version matrix axis")
    elif python_values != EXPECTED_PYTHON_VERSIONS:
        errors.append(
            f"{workflow_name}: Python matrix must be {EXPECTED_PYTHON_VERSIONS}, "
            f"got {python_values}"
        )

    platform_start = next(
        (i for i, line in enumerate(matrix_lines) if line == "        platform:"),
        None,
    )
    python_index = next(
        (
            i
            for i, line in enumerate(matrix_lines)
            if re.fullmatch(r"\s{8}python-version:\s*\[.*\]", line)
        ),
        len(matrix_lines),
    )
    if platform_start is None:
        errors.append(f"{workflow_name}: missing explicit platform matrix axis")
        platform_values: tuple[tuple[str, str], ...] = ()
    else:
        entries: list[tuple[str, str]] = []
        current_name: str | None = None
        current_runner: str | None = None
        for line in matrix_lines[platform_start + 1 : python_index]:
            name_match = re.fullmatch(r"\s{10}- name:\s*(.+?)\s*", line)
            runner_match = re.fullmatch(r"\s{12}runner:\s*(\S+)\s*", line)
            if name_match is not None:
                if current_name is not None:
                    if current_runner is None:
                        errors.append(
                            f"{workflow_name}: platform {current_name!r} has no runner"
                        )
                    else:
                        entries.append((current_name, current_runner))
                current_name = name_match.group(1)
                current_runner = None
            elif runner_match is not None:
                if current_name is None or current_runner is not None:
                    errors.append(f"{workflow_name}: malformed platform runner entry")
                else:
                    current_runner = runner_match.group(1)
        if current_name is not None:
            if current_runner is None:
                errors.append(
                    f"{workflow_name}: platform {current_name!r} has no runner"
                )
            else:
                entries.append((current_name, current_runner))
        platform_values = tuple(entries)

    if platform_values != EXPECTED_MATRIX_PLATFORMS:
        errors.append(
            f"{workflow_name}: mandatory platform axis must contain exactly the five "
            f"non-Apple-Silicon name/runner pairs in order; got {platform_values}"
        )
    if any(line.strip() == "include:" for line in matrix_lines):
        errors.append(
            f"{workflow_name}: use independent platform and python-version axes; "
            "do not use include to overwrite platform entries"
        )
    if "${{ matrix.platform.runner }}" not in job_text:
        errors.append(f"{workflow_name}: runs-on must use matrix.platform.runner")
    if "${{ matrix.platform.name }}" not in job_text:
        errors.append(
            f"{workflow_name}: matrix job name must display matrix.platform.name"
        )
    if (
        "pip-audit --requirement requirements-test.lock --require-hashes"
        not in job_text
    ):
        errors.append(
            f"{workflow_name}: every required matrix leg must audit its hash-locked test set"
        )
    if "python -m pytest -q" not in job_text:
        errors.append(
            f"{workflow_name}: every required matrix leg must run the full pytest suite"
        )

    if not errors:
        count = len(platform_values) * len(python_values or ())
        if count != EXPECTED_MATRIX_JOB_COUNT:
            errors.append(
                f"{workflow_name}: expected {EXPECTED_MATRIX_JOB_COUNT} mandatory jobs, got {count}"
            )

    if workflow_name == "ci.yml":
        if _job_lines(source, "apple_silicon") is not None:
            errors.append("ci.yml: Apple Silicon must not exist as a mandatory job")
        errors.extend(_validate_optional_apple_silicon_job(source))
    elif workflow_name == "publish.yml":
        if _job_lines(source, "apple_silicon") is not None:
            errors.append(
                "publish.yml: Apple Silicon must not be a release-blocking job"
            )
        if _job_lines(source, "apple_silicon_optional") is not None:
            errors.append(
                "publish.yml: optional Apple Silicon checks belong in manual CI only"
            )
    return errors


def validate_optional_grpc_matrix(source: str, workflow_name: str) -> list[str]:
    """Validate the separate 20-cell opt-in gRPC dependency support matrix."""
    errors: list[str] = []
    job_lines = _job_lines(source, "grpc_matrix")
    if job_lines is None:
        return [f"{workflow_name}: missing separate grpc_matrix job"]
    job_text = "\n".join(job_lines)
    platform_values = tuple(
        re.findall(
            r"^[ \t]*- name:[ \t]*(.+?)[ \t]*\r?\n^[ \t]+runner:[ \t]*(\S+)[ \t]*$",
            job_text,
            re.M,
        )
    )
    if platform_values != EXPECTED_GRPC_MATRIX_PLATFORMS:
        errors.append(
            f"{workflow_name}: optional gRPC platform axis must equal "
            f"{EXPECTED_GRPC_MATRIX_PLATFORMS}; got {platform_values}"
        )
    version_match = re.search(r"python-version:[ \t]*\[([^]]+)\]", job_text)
    versions = (
        ()
        if version_match is None
        else tuple(re.findall(r"[\"]([0-9]+\.[0-9]+)[\"]", version_match.group(1)))
    )
    if versions != EXPECTED_PYTHON_VERSIONS:
        errors.append(
            f"{workflow_name}: optional gRPC matrix must cover Python "
            f"{EXPECTED_PYTHON_VERSIONS}; got {versions}"
        )
    if "${{ matrix.platform.runner }}" not in job_text:
        errors.append(
            f"{workflow_name}: gRPC matrix runs-on must use matrix.platform.runner"
        )
    if "${{ matrix.platform.name }}" not in job_text:
        errors.append(
            f"{workflow_name}: gRPC matrix job name must display the platform"
        )
    if "windows-11-arm" in job_text or "Windows ARM64" in job_text:
        errors.append(
            f"{workflow_name}: Windows ARM64 is not in the optional gRPC support contract"
        )
    for command in (
        "pip-audit --requirement requirements-grpc.lock --require-hashes",
        "python -m pytest -q",
    ):
        if command not in job_text:
            errors.append(
                f"{workflow_name}: optional gRPC matrix is missing {command!r}"
            )
    if (
        not errors
        and len(platform_values) * len(versions) != EXPECTED_GRPC_MATRIX_JOB_COUNT
    ):
        errors.append(
            f"{workflow_name}: expected {EXPECTED_GRPC_MATRIX_JOB_COUNT} optional gRPC jobs"
        )

    if workflow_name == "ci.yml":
        condition = next(
            (line.strip() for line in job_lines if line.strip().startswith("if:")), ""
        )
        if (
            "grpc-support-release" not in condition
            or "inputs.run_grpc_matrix" not in condition
        ):
            errors.append(
                "ci.yml: grpc_matrix must require the grpc-support-release PR label "
                "or manual run_grpc_matrix input"
            )
        grpc_tests = _job_lines(source, "grpc_tests")
        if grpc_tests is None or "requirements-grpc.lock" not in "\n".join(grpc_tests):
            errors.append(
                "ci.yml: baseline PR validation must run tests with the gRPC extra"
            )
    elif workflow_name == "publish.yml":
        condition = next(
            (line.strip() for line in job_lines if line.strip().startswith("if:")), ""
        )
        if "needs.build.outputs.release_channel != 'patch-milestone'" not in condition:
            errors.append(
                "publish.yml: optional gRPC matrix must gate every non-patch release"
            )
    return errors


def validate_optional_signing_matrix(source: str, workflow_name: str) -> list[str]:
    """Validate the separate 20-cell Ed25519 signing support matrix and manual Mac lane."""
    errors: list[str] = []
    job_lines = _job_lines(source, "signing_matrix")
    if job_lines is None:
        return [f"{workflow_name}: missing separate signing_matrix job"]
    job_text = "\n".join(job_lines)
    platform_values = tuple(
        re.findall(
            r"^[ \t]*- name:[ \t]*(.+?)[ \t]*\r?\n^[ \t]+runner:[ \t]*(\S+)[ \t]*$",
            job_text,
            re.M,
        )
    )
    if platform_values != EXPECTED_SIGNING_MATRIX_PLATFORMS:
        errors.append(
            f"{workflow_name}: signing platform axis must equal "
            f"{EXPECTED_SIGNING_MATRIX_PLATFORMS}; got {platform_values}"
        )
    version_match = re.search(r"python-version:[ \t]*\[([^]]+)\]", job_text)
    versions = (
        ()
        if version_match is None
        else tuple(re.findall(r"[\"]([0-9]+\.[0-9]+)[\"]", version_match.group(1)))
    )
    if versions != EXPECTED_PYTHON_VERSIONS:
        errors.append(
            f"{workflow_name}: signing matrix must cover Python "
            f"{EXPECTED_PYTHON_VERSIONS}; got {versions}"
        )
    if "${{ matrix.platform.runner }}" not in job_text:
        errors.append(
            f"{workflow_name}: signing matrix runs-on must use matrix.platform.runner"
        )
    if "${{ matrix.platform.name }}" not in job_text:
        errors.append(
            f"{workflow_name}: signing matrix job name must display the platform"
        )
    for command in (
        "pip-audit --requirement requirements-signing.lock --require-hashes",
        "python -m pytest -q",
    ):
        if command not in job_text:
            errors.append(f"{workflow_name}: signing matrix is missing {command!r}")
    if (
        not errors
        and len(platform_values) * len(versions) != EXPECTED_SIGNING_MATRIX_JOB_COUNT
    ):
        errors.append(
            f"{workflow_name}: expected {EXPECTED_SIGNING_MATRIX_JOB_COUNT} signing configurations"
        )

    if workflow_name == "ci.yml":
        condition = next(
            (line.strip() for line in job_lines if line.strip().startswith("if:")), ""
        )
        if (
            "signing-support-release" not in condition
            or "inputs.run_signing_matrix" not in condition
        ):
            errors.append(
                "ci.yml: signing_matrix must require signing-support-release PR label "
                "or manual run_signing_matrix input"
            )
        baseline = _job_lines(source, "signing_tests")
        if baseline is None or "requirements-signing.lock" not in "\n".join(baseline):
            errors.append(
                "ci.yml: every PR must run baseline tests with the signing extra"
            )
        apple = _job_lines(source, "signing_apple_silicon_optional")
        if apple is None:
            errors.append("ci.yml: missing manual Apple Silicon signing lane")
        else:
            apple_text = "\n".join(apple)
            if (
                "runs-on: macos-26" not in apple_text
                or "inputs.run_signing_apple_silicon_optional" not in apple_text
            ):
                errors.append(
                    "ci.yml: Apple Silicon signing lane must be manual on macos-26"
                )
            if (
                "platform.machine()" not in apple_text
                or "requirements-signing.lock" not in apple_text
            ):
                errors.append(
                    "ci.yml: Apple Silicon signing lane must assert native ARM64 and install the signing lock"
                )
            apple_versions = re.search(r"python-version:[ \t]*\[([^]]+)\]", apple_text)
            if (
                apple_versions is None
                or tuple(
                    re.findall(r"[\"]([0-9]+\.[0-9]+)[\"]", apple_versions.group(1))
                )
                != EXPECTED_PYTHON_VERSIONS
            ):
                errors.append(
                    "ci.yml: Apple Silicon signing lane must cover all five CPython versions"
                )
    elif workflow_name == "publish.yml":
        condition = next(
            (line.strip() for line in job_lines if line.strip().startswith("if:")), ""
        )
        if "needs.build.outputs.release_channel != 'patch-milestone'" not in condition:
            errors.append(
                "publish.yml: signing matrix must gate every non-patch release"
            )
        build = _job_lines(source, "build") or []
        build_text = "\n".join(build)
        if (
            "requirements-signing.lock" not in build_text
            or "inferseal-signing-venv" not in build_text
        ):
            errors.append(
                "publish.yml: build job must audit and clean-install the signing extra"
            )
    return errors


def validate_pull_request_trigger(source: str) -> list[str]:
    """Ensure adding the major-release label triggers the required 25-job matrix."""
    errors: list[str] = []
    lines = source.splitlines()
    try:
        pull_request_index = lines.index("  pull_request:")
    except ValueError:
        return ["ci.yml: missing pull_request trigger"]
    pull_request_lines = lines[pull_request_index : pull_request_index + 4]
    if not any(
        re.search(r"(?<![A-Za-z])labeled(?![A-Za-z])", line)
        for line in pull_request_lines
    ):
        errors.append(
            "ci.yml: pull_request.types must include 'labeled' to start the major matrix"
        )
    if not any(
        re.search(r"(?<![A-Za-z])unlabeled(?![A-Za-z])", line)
        for line in pull_request_lines
    ):
        errors.append(
            "ci.yml: pull_request.types must include 'unlabeled' to reflect label removal"
        )
    job_lines = _job_lines(source, "major_matrix") or []
    if not any(
        "contains(github.event.pull_request.labels.*.name, 'major-release')" in line
        for line in job_lines
    ):
        errors.append("ci.yml: major_matrix must require the major-release PR label")
    return errors


def validate_major_publish_gate(source: str) -> list[str]:
    """Require the mandatory 25-job matrix for major publication; no ARM dependency."""
    errors: list[str] = []
    lines = source.splitlines()
    try:
        publish_index = lines.index("  publish:")
    except ValueError:
        return ["publish.yml: missing publish job"]
    end = next(
        (
            index
            for index in range(publish_index + 1, len(lines))
            if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[index])
        ),
        len(lines),
    )
    publish_text = "\n".join(lines[publish_index:end])
    if "needs: [build, major_matrix, grpc_matrix, signing_matrix]" not in publish_text:
        errors.append(
            "publish.yml: publish job must depend on build and all three release support matrices"
        )
    if "needs.build.result == 'success'" not in publish_text:
        errors.append("publish.yml: publish job must require successful build result")
    if "needs.major_matrix.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: major channel must require major_matrix.result == success"
        )
    if (
        "needs.build.outputs.release_channel == 'major'" not in publish_text
        or "needs.build.outputs.release_channel == 'cumulative-feature'"
        not in publish_text
    ):
        errors.append(
            "publish.yml: major and cumulative-feature channels must be classified before matrix-gated publish"
        )
    if "needs.grpc_matrix.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: gRPC-enabled release channels must require grpc_matrix success"
        )
    if "needs.grpc_matrix.result == 'skipped'" not in publish_text:
        errors.append(
            "publish.yml: patch milestones must skip the optional gRPC matrix"
        )
    if "needs.signing_matrix.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: signing-enabled releases must require signing_matrix success"
        )
    if "needs.signing_matrix.result == 'skipped'" not in publish_text:
        errors.append("publish.yml: patch milestones must skip the signing matrix")
    if "needs.major_matrix.result == 'skipped'" not in publish_text:
        errors.append("publish.yml: non-major channels must skip the major matrix")
    if "apple_silicon" in publish_text:
        errors.append("publish.yml: no Apple Silicon result may gate PyPI publication")
    return errors


def validate_workflow(path: Path) -> list[str]:
    """Validate one workflow file by its repository-relative name."""
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"{path}: could not read workflow: {exc}"]
    errors = validate_workflow_text(source, path.name)
    errors.extend(validate_optional_grpc_matrix(source, path.name))
    errors.extend(validate_optional_signing_matrix(source, path.name))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", action="append", type=Path, dest="workflows")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    workflows = args.workflows or [
        root / ".github/workflows/ci.yml",
        root / ".github/workflows/publish.yml",
    ]
    errors = [error for workflow in workflows for error in validate_workflow(workflow)]
    if not args.workflows:
        try:
            ci_source = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"ci.yml: could not read pull-request trigger: {exc}")
        else:
            errors.extend(validate_pull_request_trigger(ci_source))
        try:
            publish_source = (root / ".github/workflows/publish.yml").read_text(
                encoding="utf-8"
            )
        except (OSError, UnicodeError) as exc:
            errors.append(f"publish.yml: could not read publish gate: {exc}")
        else:
            errors.extend(validate_major_publish_gate(publish_source))
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(
        "Release matrix validation PASS: base matrix covers "
        f"{EXPECTED_MATRIX_JOB_COUNT} mandatory configurations; Apple Silicon remains an "
        f"opt-in, non-blocking lane covering {EXPECTED_APPLE_SILICON_RUN_COUNT} Python "
        f"versions ({EXPECTED_TOTAL_CONFIGURATIONS} base configurations if it runs); "
        f"separate optional gRPC matrix covers {EXPECTED_GRPC_MATRIX_JOB_COUNT} configurations; "
        f"separate optional signing matrix covers {EXPECTED_SIGNING_MATRIX_JOB_COUNT} configurations; "
        "signing Apple Silicon lane is a separate manual five-version check"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
