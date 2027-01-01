"""Validate InferSeal metadata and classify supported PyPI release milestones."""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

EXPECTED_NAME = "inferseal"
EXPECTED_REQUIRES_PYTHON = ">=3.11,<3.16"
EXPECTED_PYTHON_CLASSIFIERS = {
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3 :: Only",
    "Programming Language :: Python :: Implementation :: CPython",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Programming Language :: Python :: 3.14",
    "Programming Language :: Python :: 3.15",
}
BETA_STATUS_CLASSIFIER = "Development Status :: 4 - Beta"
STABLE_STATUS_CLASSIFIER = "Development Status :: 5 - Production/Stable"
_STABLE_TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")


def classify_release_tag(release_tag: str) -> str | None:
    """Classify the exact first-public tag and subsequent stable release milestones.

    ``v0.5.0`` is the only eligible 0.x tag. Major releases use ``vX.0.0``
    for X >= 1. Subsequent fifth-patch milestones use ``vX.Y.5``,
    ``vX.Y.10`` and so on, also with X >= 1. Other tags are rejected.
    """
    if release_tag == "v0.5.0":
        return "first-public"
    match = _STABLE_TAG.fullmatch(release_tag)
    if match is None:
        return None
    major, minor, patch = (int(part) for part in match.groups())
    if major == 0:
        return None
    if minor == 0 and patch == 0:
        return "major"
    if patch > 0 and patch % 5 == 0:
        return "patch-milestone"
    return None


def validate(
    project_file: Path,
    release_tag: str,
    *,
    require_publishable_release: bool = False,
) -> list[str]:
    """Check project name/version/Python support range and dependency-free base/optional-extra invariants."""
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
    tag_match = _STABLE_TAG.fullmatch(release_tag)
    if tag_match is None:
        errors.append(
            "Release tag must be a stable semantic version in vMAJOR.MINOR.PATCH form"
        )
    elif require_publishable_release and classify_release_tag(release_tag) is None:
        errors.append(
            "PyPI publication requires the exact first-public tag v0.5.0, a "
            "major tag vX.0.0 (X >= 1), or a fifth-patch milestone vX.Y.Z "
            "(X >= 1, Z a positive multiple of 5)"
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

    classifiers = project.get("classifiers", [])
    if not isinstance(classifiers, list) or any(
        not isinstance(item, str) for item in classifiers
    ):
        errors.append("[project].classifiers must be an array of strings")
    else:
        actual_python_classifiers = {
            item
            for item in classifiers
            if item.startswith("Programming Language :: Python ::")
        }
        if actual_python_classifiers != EXPECTED_PYTHON_CLASSIFIERS:
            missing = sorted(EXPECTED_PYTHON_CLASSIFIERS - actual_python_classifiers)
            unexpected = sorted(actual_python_classifiers - EXPECTED_PYTHON_CLASSIFIERS)
            errors.append(
                "Python Trove classifiers must match CPython 3.11–3.15 exactly "
                f"(missing={missing}, unexpected={unexpected})"
            )
        expected_status = (
            BETA_STATUS_CLASSIFIER
            if tag_match is not None and int(tag_match.group(1)) == 0
            else STABLE_STATUS_CLASSIFIER
        )
        actual_status = {
            item for item in classifiers if item.startswith("Development Status ::")
        }
        if actual_status != {expected_status}:
            errors.append(
                f"[project].classifiers must contain only {expected_status!r} "
                f"for release channel {release_tag!r}; got {sorted(actual_status)}"
            )

    dependencies = project.get("dependencies", [])
    if dependencies != []:
        errors.append(
            "[project].dependencies must be an empty array to preserve zero runtime dependencies"
        )

    optional_dependencies = project.get("optional-dependencies", {})
    expected_optional_dependencies = {
        "grpc": [
            "grpcio==1.86.1",
            "protobuf==7.37.1",
            "typing-extensions==4.16.0",
        ],
        "signing": ["cryptography==51.0.1"],
    }
    if optional_dependencies != expected_optional_dependencies:
        errors.append(
            "[project.optional-dependencies] must declare exactly the reviewed opt-in "
            "grpc and signing extras (grpcio/protobuf/typing-extensions pinned, "
            "cryptography==51.0.1)"
        )

    package_init = Path("src/inferseal/__init__.py")
    if not package_init.is_file():
        errors.append(f"Expected import package file is missing: {package_init}")
    else:
        try:
            package_source = package_init.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"Could not read package version from {package_init}: {exc}")
        else:
            source_version = re.search(
                r"^__version__\s*=\s*['\"]([^'\"]+)['\"]\s*$",
                package_source,
                flags=re.MULTILINE,
            )
            if source_version is None:
                errors.append(
                    f"Package source must define a static __version__: {package_init}"
                )
            elif isinstance(version, str) and source_version.group(1) != version:
                errors.append(
                    f"Package __version__ {source_version.group(1)!r} does not match "
                    f"[project].version {version!r}"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-file", type=Path, default=Path("pyproject.toml"))
    parser.add_argument("--release-tag", required=True)
    parser.add_argument(
        "--require-publishable-release",
        action="store_true",
        help="require v0.5.0, vX.0.0 (X >= 1), or vX.Y.(5n) (X >= 1)",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        help="append the release_channel output to a GitHub Actions output file",
    )
    args = parser.parse_args()

    errors = validate(
        args.project_file,
        args.release_tag,
        require_publishable_release=args.require_publishable_release,
    )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    channel = classify_release_tag(args.release_tag)
    if args.github_output is not None:
        try:
            with args.github_output.open("a", encoding="utf-8") as output:
                output.write(f"release_channel={channel or 'development'}\n")
        except OSError as exc:
            print(
                f"ERROR: could not write GitHub Actions output: {exc}", file=sys.stderr
            )
            return 1

    print(
        f"Release metadata PASS: distribution={EXPECTED_NAME}, "
        f"version={args.release_tag.removeprefix('v')}, "
        f"requires-python={EXPECTED_REQUIRES_PYTHON}, mandatory-runtime-dependencies=0, "
        "optional-extras=grpc,signing, "
        f"release-channel={channel or 'development'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
