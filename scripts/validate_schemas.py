"""Meta-validate packaged JSON Schemas and representative output fixtures."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]
from jsonschema.exceptions import SchemaError, ValidationError  # type: ignore[import-untyped]

SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID_PREFIX = "urn:inferseal:schema:"
DEFAULT_SCHEMA_DIR = Path("src/inferseal/schemas")
DEFAULT_FIXTURE_DIR = Path("tests/fixtures/schema_outputs")
DEFAULT_EXAMPLE_DIR = Path("docs/examples")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: could not read valid UTF-8 JSON: {exc}") from exc


def validate_schemas(
    schema_dir: Path, fixture_dir: Path, example_dir: Path
) -> list[str]:
    """Return all schema and fixture errors without stopping at first failure."""
    errors: list[str] = []
    schema_paths = sorted(schema_dir.glob("*.json"))
    if not schema_paths:
        return [f"No JSON Schema resources found in {schema_dir}"]

    schemas: dict[str, dict[str, Any]] = {}
    for path in schema_paths:
        try:
            schema = _read_json(path)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(schema, dict):
            errors.append(f"{path}: JSON Schema document must be an object")
            continue
        if schema.get("$schema") != SCHEMA_DIALECT:
            errors.append(f"{path}: $schema must identify Draft 2020-12")
        schema_id = schema.get("$id")
        if not isinstance(schema_id, str) or not schema_id.startswith(SCHEMA_ID_PREFIX):
            errors.append(f"{path}: $id must use the {SCHEMA_ID_PREFIX!r} namespace")
        elif schema_id in schemas:
            errors.append(f"{path}: duplicate schema $id {schema_id!r}")
        else:
            schemas[schema_id] = schema
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as exc:
            errors.append(f"{path}: invalid Draft 2020-12 schema: {exc.message}")

    fixture_paths = sorted(fixture_dir.glob("*.json"))
    for path in fixture_paths:
        try:
            fixture = _read_json(path)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not isinstance(fixture, dict):
            errors.append(f"{path}: fixture root must be a JSON object")
            continue
        schema_path = schema_dir / f"{path.stem}.v1.schema.json"
        if not schema_path.is_file():
            errors.append(f"{path}: matching schema resource is missing: {schema_path}")
            continue
        try:
            schema = _read_json(schema_path)
            if not isinstance(schema, dict):
                continue
            Draft202012Validator(schema).validate(fixture)
        except ValidationError as exc:
            location = "/".join(str(item) for item in exc.absolute_path)
            errors.append(
                f"{path}: fixture violates schema at {location or '<root>'}: "
                f"{exc.message}"
            )
        except ValueError as exc:
            errors.append(str(exc))

    # Validate the public input examples. JSONL needs line-aware validation: the
    # first record is the header branch; all later non-empty records are cases.
    for filename, schema_name in (
        ("target.json", "target.v1.schema.json"),
        ("target-grpc.json", "target.v3.schema.json"),
        ("policy.json", "policy.v1.schema.json"),
        ("signature-trust.json", "signature-trust.v1.schema.json"),
    ):
        example_path = example_dir / filename
        if not example_path.is_file():
            errors.append(f"Missing input example: {example_path}")
            continue
        try:
            example = _read_json(example_path)
            schema = _read_json(schema_dir / schema_name)
            if isinstance(schema, dict):
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                    example
                )
        except ValidationError as exc:
            errors.append(
                f"{example_path}: input example violates schema: {exc.message}"
            )
        except ValueError as exc:
            errors.append(str(exc))

    suite_path = example_dir / "golden.jsonl"
    suite_schema_path = schema_dir / "suite.v1.schema.json"
    if not suite_path.is_file():
        errors.append(f"Missing JSONL suite example: {suite_path}")
    else:
        try:
            suite_schema = _read_json(suite_schema_path)
            if isinstance(suite_schema, dict):
                validator = Draft202012Validator(suite_schema)
                lines = suite_path.read_text(encoding="utf-8").splitlines()
                non_empty = [
                    (number, line) for number, line in enumerate(lines, 1) if line
                ]
                if not non_empty:
                    errors.append(f"{suite_path}: JSONL example is empty")
                for index, (line_number, line) in enumerate(non_empty):
                    try:
                        document = json.loads(line)
                        validator.validate(document)
                        expected_header = index == 0
                        is_header = (
                            isinstance(document, dict)
                            and document.get("schema_version") == "inferseal.suite.v1"
                        )
                        if expected_header != is_header:
                            errors.append(
                                f"{suite_path}:{line_number}: expected "
                                f"{'header' if expected_header else 'test-case'} record"
                            )
                    except (json.JSONDecodeError, ValidationError) as exc:
                        errors.append(
                            f"{suite_path}:{line_number}: invalid suite record: {exc}"
                        )
        except ValueError as exc:
            errors.append(str(exc))

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema-dir", type=Path, default=DEFAULT_SCHEMA_DIR)
    parser.add_argument("--fixture-dir", type=Path, default=DEFAULT_FIXTURE_DIR)
    parser.add_argument("--example-dir", type=Path, default=DEFAULT_EXAMPLE_DIR)
    args = parser.parse_args()

    errors = validate_schemas(args.schema_dir, args.fixture_dir, args.example_dir)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    schema_count = len(tuple(args.schema_dir.glob("*.json")))
    fixture_count = len(tuple(args.fixture_dir.glob("*.json")))
    print(
        f"JSON Schema validation PASS: {schema_count} Draft 2020-12 schemas; "
        f"{fixture_count} output fixtures and 5 input examples validated"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
