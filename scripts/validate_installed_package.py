"""Validate the installed InferSeal wheel against the source-tree package inventory."""

from __future__ import annotations

import argparse
import sys
from importlib.metadata import PackageNotFoundError, distribution
from importlib.resources import files
from pathlib import Path

EXPECTED_OPTIONAL_REQUIREMENTS = {
    'grpcio==1.86.1; extra == "grpc"',
    'protobuf==7.37.1; extra == "grpc"',
    'typing-extensions==4.16.0; extra == "grpc"',
    'cryptography==51.0.1; extra == "signing"',
}


def expected_schema_names(schema_dir: Path) -> set[str]:
    if not schema_dir.is_dir():
        raise ValueError(f"Schema source directory does not exist: {schema_dir}")
    entries = list(schema_dir.iterdir())
    unexpected = [
        item.name for item in entries if not item.is_file() or item.suffix != ".json"
    ]
    if unexpected:
        raise ValueError(
            f"Unexpected non-schema entries in {schema_dir}: {sorted(unexpected)}"
        )
    names = {item.name for item in entries}
    if not names:
        raise ValueError(f"No JSON Schema resources found in {schema_dir}")
    return names


def validate_installed_package(*, schema_dir: Path, expected_version: str) -> list[str]:
    errors: list[str] = []
    try:
        installed = distribution("inferseal")
    except PackageNotFoundError:
        return ["Installed distribution metadata for 'inferseal' was not found"]

    if installed.version != expected_version:
        errors.append(
            f"Installed version must be {expected_version!r}, got {installed.version!r}"
        )
    requirements = set(installed.requires or [])
    if requirements != EXPECTED_OPTIONAL_REQUIREMENTS:
        errors.append(
            "Installed distribution Requires-Dist must contain only the explicit approved optional extras "
            f"(missing={sorted(EXPECTED_OPTIONAL_REQUIREMENTS - requirements)}, "
            f"unexpected={sorted(requirements - EXPECTED_OPTIONAL_REQUIREMENTS)})"
        )

    try:
        package = files("inferseal")
        if not package.joinpath("py.typed").is_file():
            errors.append("Installed package is missing the PEP 561 py.typed marker")
        schema_package = package.joinpath("schemas")
        if not schema_package.is_dir():
            errors.append("Installed package is missing the schemas resource directory")
            return errors
        actual = {item.name for item in schema_package.iterdir() if item.is_file()}
        expected = expected_schema_names(schema_dir)
    except (OSError, ValueError, ModuleNotFoundError) as exc:
        errors.append(f"Unable to inspect installed package resources: {exc}")
        return errors

    if actual != expected:
        errors.append(
            "Installed schema inventory does not match the source tree "
            f"(missing={sorted(expected - actual)}, unexpected={sorted(actual - expected)})"
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--schema-dir", type=Path, default=Path("src/inferseal/schemas")
    )
    parser.add_argument("--expected-version", required=True)
    args = parser.parse_args()

    try:
        errors = validate_installed_package(
            schema_dir=args.schema_dir,
            expected_version=args.expected_version,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    count = len(expected_schema_names(args.schema_dir))
    print(
        f"Installed package validation PASS: inferseal {args.expected_version}; "
        f"{count} schema resources; PEP 561 marker present; no mandatory runtime dependencies; "
        "three grpc dependencies and one signing dependency are marked optional"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
