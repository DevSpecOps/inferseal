"""Verify built InferSeal wheel and sdist metadata before PyPI upload."""

from __future__ import annotations

import argparse
import email.parser
import sys
import tarfile
import zipfile
from pathlib import Path

EXPECTED_NAME = "inferseal"
EXPECTED_REQUIRES_PYTHON = ">=3.11,<3.16"
EXPECTED_REQUIRES_PYTHON_PARTS = frozenset({">=3.11", "<3.16"})
EXPECTED_OPTIONAL_REQUIREMENTS = {
    'grpcio==1.86.1; extra == "grpc"',
    'protobuf==7.37.1; extra == "grpc"',
    'typing-extensions==4.16.0; extra == "grpc"',
    'cryptography==51.0.1; extra == "signing"',
}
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


def parse_metadata(raw: str, artifact: Path, expected_version: str) -> list[str]:
    message = email.parser.Parser().parsestr(raw)
    errors: list[str] = []
    if message.get("Name", "").lower().replace("_", "-") != EXPECTED_NAME:
        errors.append(f"{artifact.name}: package Name must be {EXPECTED_NAME!r}")
    if message.get("Version") != expected_version:
        errors.append(
            f"{artifact.name}: Version must match {expected_version!r}, "
            f"got {message.get('Version')!r}"
        )
    actual_requires_python = message.get("Requires-Python", "")
    actual_requires_python_parts = frozenset(
        part.strip() for part in actual_requires_python.split(",") if part.strip()
    )
    if actual_requires_python_parts != EXPECTED_REQUIRES_PYTHON_PARTS:
        errors.append(
            f"{artifact.name}: Requires-Python must be semantically "
            f"{EXPECTED_REQUIRES_PYTHON!r}, got {actual_requires_python!r}"
        )
    classifiers = set(message.get_all("Classifier", []))
    python_classifiers = {
        item
        for item in classifiers
        if item.startswith("Programming Language :: Python ::")
    }
    if python_classifiers != EXPECTED_PYTHON_CLASSIFIERS:
        errors.append(
            f"{artifact.name}: Python Trove classifiers do not match CPython 3.11–3.15 "
            f"(missing={sorted(EXPECTED_PYTHON_CLASSIFIERS - python_classifiers)}, "
            f"unexpected={sorted(python_classifiers - EXPECTED_PYTHON_CLASSIFIERS)})"
        )
    expected_status = (
        "Development Status :: 4 - Beta"
        if expected_version.startswith("0.")
        else "Development Status :: 5 - Production/Stable"
    )
    statuses = {
        item for item in classifiers if item.startswith("Development Status ::")
    }
    if statuses != {expected_status}:
        errors.append(
            f"{artifact.name}: Development Status classifier must be {expected_status!r}; "
            f"got {sorted(statuses)}"
        )

    requirements = set(message.get_all("Requires-Dist", []))
    if requirements != EXPECTED_OPTIONAL_REQUIREMENTS:
        errors.append(
            f"{artifact.name}: Requires-Dist must contain only the exact approved optional extras "
            f"(missing={sorted(EXPECTED_OPTIONAL_REQUIREMENTS - requirements)}, "
            f"unexpected={sorted(requirements - EXPECTED_OPTIONAL_REQUIREMENTS)})"
        )
    return errors


def validate_wheel(path: Path, expected_version: str) -> list[str]:
    errors: list[str] = []
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            metadata_paths = [
                name for name in names if name.endswith(".dist-info/METADATA")
            ]
            if len(metadata_paths) != 1:
                return [f"{path.name}: expected exactly one .dist-info/METADATA file"]
            if "inferseal/__init__.py" not in names:
                errors.append(
                    f"{path.name}: wheel does not contain inferseal/__init__.py"
                )
            raw = archive.read(metadata_paths[0]).decode("utf-8")
            errors.extend(parse_metadata(raw, path, expected_version))
    except (OSError, zipfile.BadZipFile, UnicodeError) as exc:
        errors.append(f"{path.name}: invalid wheel: {exc}")
    return errors


def validate_sdist(path: Path, expected_version: str) -> list[str]:
    try:
        with tarfile.open(path, "r:gz") as archive:
            root_metadata = f"{path.name.removesuffix('.tar.gz')}/PKG-INFO"
            members = [
                member
                for member in archive.getmembers()
                if member.name == root_metadata
            ]
            if len(members) != 1 or not members[0].isfile():
                return [f"{path.name}: expected exactly one regular root PKG-INFO file"]
            if members[0].size > 1024 * 1024:
                return [f"{path.name}: root PKG-INFO exceeds the 1 MiB size limit"]
            stream = archive.extractfile(members[0])
            if stream is None:
                return [f"{path.name}: root PKG-INFO is not readable"]
            raw = stream.read(1024 * 1024 + 1).decode("utf-8")
            return parse_metadata(raw, path, expected_version)
    except (OSError, tarfile.TarError, UnicodeError) as exc:
        return [f"{path.name}: invalid source distribution: {exc}"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    parser.add_argument("--expected-version", required=True)
    args = parser.parse_args()

    wheels = sorted(args.dist_dir.glob("*.whl"))
    sdists = sorted(args.dist_dir.glob("*.tar.gz"))
    errors: list[str] = []
    if len(wheels) != 1:
        errors.append(f"Expected exactly one wheel, found {len(wheels)}")
    if len(sdists) != 1:
        errors.append(f"Expected exactly one .tar.gz sdist, found {len(sdists)}")

    for wheel in wheels:
        errors.extend(validate_wheel(wheel, args.expected_version))
    for sdist in sdists:
        errors.extend(validate_sdist(sdist, args.expected_version))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(
        f"Distribution validation PASS: {wheels[0].name}, {sdists[0].name}; "
        "name/version match; only explicitly marked optional grpc and signing dependencies are present"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
