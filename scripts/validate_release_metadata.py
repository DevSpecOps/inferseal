"""Validate InferSeal's project metadata against a GitHub release tag."""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

EXPECTED_NAME = "inferseal"
EXPECTED_REQUIRES_PYTHON = ">=3.11"


def validate(project_file: Path, release_tag: str) -> list[str]:
    errors: list[str] = []
    if not project_file.is_file():
        return [f"Project metadata file not found: {project_file}"]

    try:
        data = tomllib.loads(project_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        return [f"Could not parse {project_file}: {exc}"]

    project = data.get("project")
    if not isinstance(project, dict):
        return ["pyproject.toml must contain a [project] table"]

    name = project.get("name")
    if name != EXPECTED_NAME:
        errors.append(f"[project].name must be {EXPECTED_NAME!r}, got {name!r}")

    version = project.get("version")
    expected_version = release_tag.removeprefix("v")
    if not re.fullmatch(r"v[0-9][A-Za-z0-9.!+_-]*", release_tag):
        errors.append(
            f"Release tag must begin with 'v' and contain a version: {release_tag!r}"
        )
    if not isinstance(version, str) or not version:
        errors.append("[project].version must be a static non-empty string")
    elif version != expected_version:
        errors.append(
            f"Project version {version!r} does not match release tag {release_tag!r}"
        )

    dynamic = project.get("dynamic", [])
    if not isinstance(dynamic, list):
        errors.append("[project].dynamic must be an array when present")
    elif "name" in dynamic or "version" in dynamic or "dependencies" in dynamic:
        errors.append("name, version and dependencies must be static project metadata")

    requires_python = project.get("requires-python")
    if requires_python != EXPECTED_REQUIRES_PYTHON:
        errors.append(
            f"[project].requires-python must be {EXPECTED_REQUIRES_PYTHON!r}, "
            f"got {requires_python!r}"
        )

    dependencies = project.get("dependencies", [])
    if dependencies != []:
        errors.append(
            "[project].dependencies must be an empty array to preserve zero runtime dependencies"
        )

    package_init = Path("src/inferseal/__init__.py")
    if not package_init.is_file():
        errors.append(f"Expected import package file is missing: {package_init}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-file", type=Path, default=Path("pyproject.toml"))
    parser.add_argument("--release-tag", required=True)
    args = parser.parse_args()

    errors = validate(args.project_file, args.release_tag)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(
        f"Release metadata PASS: distribution={EXPECTED_NAME}, "
        f"version={args.release_tag.removeprefix('v')}, "
        f"requires-python={EXPECTED_REQUIRES_PYTHON}, runtime-dependencies=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
