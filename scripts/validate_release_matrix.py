"""Validate the exact supported-platform × CPython major-release matrix."""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

EXPECTED_PYTHON_VERSIONS = ("3.11", "3.12", "3.13", "3.14", "3.15")
EXPECTED_PLATFORMS = (
    ("Linux x86_64", "ubuntu-24.04"),
    ("Linux ARM64", "ubuntu-24.04-arm"),
    ("Windows x86_64", "windows-2025"),
    ("Windows ARM64", "windows-11-arm"),
    ("macOS Intel x86_64", "macos-26-intel"),
    ("macOS Apple Silicon ARM64", "macos-26"),
)
EXPECTED_JOB_COUNT = len(EXPECTED_PYTHON_VERSIONS) * len(EXPECTED_PLATFORMS)


def _major_job_lines(source: str) -> list[str] | None:
    lines = source.splitlines()
    start = next(
        (index for index, line in enumerate(lines) if line == "  major_matrix:"),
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

    if platform_values != EXPECTED_PLATFORMS:
        errors.append(
            f"{workflow_name}: platform axis must be the six supported name/runner "
            f"pairs in order; got {platform_values}"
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
            f"{workflow_name}: each matrix leg must audit its hash-locked test set"
        )
    if "python -m pytest -q" not in job_text:
        errors.append(
            f"{workflow_name}: each matrix leg must run the full pytest suite"
        )

    if not errors:
        count = len(platform_values) * len(python_values or ())
        if count != EXPECTED_JOB_COUNT:
            errors.append(
                f"{workflow_name}: expected {EXPECTED_JOB_COUNT} matrix jobs, got {count}"
            )
    return errors


def validate_pull_request_trigger(source: str) -> list[str]:
    """Ensure adding the major-release label triggers a fresh CI matrix run."""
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
    """Ensure PyPI publication for a major tag requires every matrix leg to succeed."""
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
    if "needs: [build, major_matrix]" not in publish_text:
        errors.append(
            "publish.yml: publish job must depend on both build and major_matrix"
        )
    if "needs.build.result == 'success'" not in publish_text:
        errors.append("publish.yml: publish job must require successful build result")
    if "needs.major_matrix.result == 'success'" not in publish_text:
        errors.append(
            "publish.yml: major channel must require major_matrix.result == success"
        )
    if "needs.build.outputs.release_channel == 'major'" not in publish_text:
        errors.append(
            "publish.yml: major channel must be explicitly classified before matrix-gated publish"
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
        f"Release matrix validation PASS: {len(EXPECTED_PLATFORMS)} platform/architecture "
        f"pairs × {len(EXPECTED_PYTHON_VERSIONS)} CPython minors = "
        f"{EXPECTED_JOB_COUNT} jobs in each workflow"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
