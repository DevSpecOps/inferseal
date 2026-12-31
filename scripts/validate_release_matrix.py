"""Validate complete major-release platform × CPython coverage and CI gates."""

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
EXPECTED_APPLE_SILICON_RUN_COUNT = len(EXPECTED_PYTHON_VERSIONS)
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


def _major_job_lines(source: str) -> list[str] | None:
    return _job_lines(source, "major_matrix")


def _validate_apple_silicon_job(source: str, workflow_name: str) -> list[str]:
    """Require one independent native ARM64 runner to test all supported minors."""
    errors: list[str] = []
    lines = _job_lines(source, "apple_silicon")
    if lines is None:
        return [f"{workflow_name}: missing mandatory apple_silicon job"]
    job_text = "\n".join(lines)

    if not any(line.strip() == "runs-on: macos-26" for line in lines):
        errors.append(
            f"{workflow_name}: apple_silicon must use the native macOS 26 ARM64 runner"
        )
    if any(line.strip() in {"strategy:", "matrix:"} for line in lines):
        errors.append(
            f"{workflow_name}: apple_silicon must use one runner allocation, not a job matrix"
        )
    if not any(line.strip() == "timeout-minutes: 90" for line in lines):
        errors.append(f"{workflow_name}: apple_silicon timeout must be 90 minutes")

    setup_action_count = job_text.count("uses: actions/setup-python@")
    if setup_action_count != EXPECTED_APPLE_SILICON_RUN_COUNT:
        errors.append(
            f"{workflow_name}: apple_silicon must set up Python exactly "
            f"{EXPECTED_APPLE_SILICON_RUN_COUNT} times; got {setup_action_count}"
        )

    setup_versions = tuple(
        re.findall(r'^\s*python-version:\s*"([0-9]+\.[0-9]+)"\s*$', job_text, re.M)
    )
    if setup_versions != EXPECTED_PYTHON_VERSIONS:
        errors.append(
            f"{workflow_name}: serial Apple Silicon job must test CPython "
            f"{EXPECTED_PYTHON_VERSIONS} in order; got {setup_versions}"
        )

    command_checks = (
        (
            "python -m pip install --require-hashes -r requirements-test.lock",
            "locked test dependency install",
        ),
        (
            "pip-audit --requirement requirements-test.lock --require-hashes",
            "hash-locked pip-audit",
        ),
        ("python -m pytest -q", "complete pytest suite"),
    )
    for command, label in command_checks:
        count = job_text.count(command)
        if count != EXPECTED_APPLE_SILICON_RUN_COUNT:
            errors.append(
                f"{workflow_name}: apple_silicon must perform {label} once for "
                f"each Python minor ({EXPECTED_APPLE_SILICON_RUN_COUNT}); got {count}"
            )

    if "platform.system()" not in job_text or "platform.machine()" not in job_text:
        errors.append(
            f"{workflow_name}: apple_silicon must assert native Darwin/ARM64 execution"
        )
    if any("continue-on-error:" in line for line in lines):
        errors.append(
            f"{workflow_name}: mandatory apple_silicon job must not continue on error"
        )

    if workflow_name == "ci.yml":
        if any(line.startswith("    needs:") for line in lines):
            errors.append(
                "ci.yml: apple_silicon must have no job dependencies so it can be "
                "re-run without re-running other platform jobs"
            )
        if not any(
            "contains(github.event.pull_request.labels.*.name, 'major-release')" in line
            for line in lines
        ):
            errors.append(
                "ci.yml: apple_silicon must require the major-release PR label"
            )
        if not any("concurrency:" == line.strip() for line in lines):
            errors.append(
                "ci.yml: apple_silicon must declare an isolated concurrency group"
            )
        if not any("cancel-in-progress: true" in line for line in lines):
            errors.append(
                "ci.yml: superseded Apple Silicon runs must not accumulate in the runner queue"
            )
    elif workflow_name == "publish.yml":
        if "    needs: build" not in lines:
            errors.append(
                "publish.yml: apple_silicon may depend on build metadata only, "
                "not on the 25-platform matrix"
            )
        if not any(
            "needs.build.outputs.release_channel == 'major'" in line for line in lines
        ):
            errors.append("publish.yml: apple_silicon must run only for major releases")

    return errors


def validate_workflow_text(source: str, workflow_name: str) -> list[str]:
    """Return release-matrix configuration errors for a CI or publish workflow."""
    errors: list[str] = []
    job_lines = _major_job_lines(source)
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
            f"{workflow_name}: parallel platform axis must contain exactly the five "
            f"non-Apple-Silicon name/runner pairs in order; got {platform_values}"
        )

    if any(line.strip() == "include:" for line in matrix_lines):
        errors.append(
            f"{workflow_name}: use independent platform and python-version axes; "
            "do not use include to overwrite platform entries"
        )

    if "${{ matrix.platform.runner }}" not in job_text:
        errors.append(
            f"{workflow_name}: runs-on must use the explicit matrix.platform.runner axis"
        )
    if "${{ matrix.platform.name }}" not in job_text:
        errors.append(
            f"{workflow_name}: matrix job name must display matrix.platform.name"
        )
    if (
        "pip-audit --requirement requirements-test.lock --require-hashes"
        not in job_text
    ):
        errors.append(
            f"{workflow_name}: every parallel matrix leg must audit its hash-locked test set"
        )
    if "python -m pytest -q" not in job_text:
        errors.append(
            f"{workflow_name}: every parallel matrix leg must run the full pytest suite"
        )

    if not errors:
        count = len(platform_values) * len(python_values or ())
        if count != EXPECTED_MATRIX_JOB_COUNT:
            errors.append(
                f"{workflow_name}: expected {EXPECTED_MATRIX_JOB_COUNT} parallel jobs, got {count}"
            )

    errors.extend(_validate_apple_silicon_job(source, workflow_name))
    return errors


def validate_pull_request_trigger(source: str) -> list[str]:
    """Ensure adding the major-release label triggers both required ARM and x86 CI."""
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
            "ci.yml: pull_request.types must include 'labeled' so adding major-release launches the matrix"
        )
    if not any(
        re.search(r"(?<![A-Za-z])unlabeled(?![A-Za-z])", line)
        for line in pull_request_lines
    ):
        errors.append(
            "ci.yml: pull_request.types must include 'unlabeled' so label removal is reflected"
        )
    job_lines = _major_job_lines(source) or []
    if not any(
        "contains(github.event.pull_request.labels.*.name, 'major-release')" in line
        for line in job_lines
    ):
        errors.append("ci.yml: major_matrix must require the major-release PR label")
    return errors


def validate_major_publish_gate(source: str) -> list[str]:
    """Require both the 25-job matrix and serial Apple Silicon job for major publish."""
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
    if "needs: [build, major_matrix, apple_silicon]" not in publish_text:
        errors.append(
            "publish.yml: publish job must depend on build, major_matrix and apple_silicon"
        )
    if "needs.build.result == 'success'" not in publish_text:
        errors.append("publish.yml: publish job must require successful build result")
    if "needs.major_matrix.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: major channel must require major_matrix.result == success"
        )
    if "needs.apple_silicon.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: major channel must require apple_silicon.result == success"
        )
    if "needs.build.outputs.release_channel == 'major'" not in publish_text:
        errors.append(
            "publish.yml: major channel must be explicitly classified before matrix-gated publish"
        )
    if "needs.apple_silicon.result == 'skipped'" not in publish_text:
        errors.append(
            "publish.yml: non-major channels must skip Apple Silicon and keep their existing release policy"
        )
    return errors


def validate_workflow(path: Path) -> list[str]:
    """Validate one workflow file by its repository-relative name."""
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"{path}: could not read workflow: {exc}"]
    return validate_workflow_text(source, path.name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workflow",
        action="append",
        type=Path,
        dest="workflows",
        help="workflow path; defaults to both release workflows",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    workflows = args.workflows or [
        root / ".github/workflows/ci.yml",
        root / ".github/workflows/publish.yml",
    ]
    errors = [error for workflow in workflows for error in validate_workflow(workflow)]
    if not args.workflows:
        ci_path = root / ".github/workflows/ci.yml"
        publish_path = root / ".github/workflows/publish.yml"
        try:
            ci_source = ci_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{ci_path}: could not read workflow: {exc}")
        else:
            errors.extend(validate_pull_request_trigger(ci_source))
        try:
            publish_source = publish_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{publish_path}: could not read workflow: {exc}")
        else:
            errors.extend(validate_major_publish_gate(publish_source))
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(
        "Release matrix validation PASS: five parallel platforms × five CPython versions "
        f"= {EXPECTED_MATRIX_JOB_COUNT} matrix jobs; the serial native Apple Silicon job "
        f"covers {EXPECTED_APPLE_SILICON_RUN_COUNT} Python versions; total "
        f"{EXPECTED_TOTAL_CONFIGURATIONS} platform/interpreter configurations in each workflow"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
