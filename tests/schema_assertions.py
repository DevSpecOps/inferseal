"""Helpers for asserting serialized application outputs against packaged schemas."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "src" / "inferseal" / "schemas"


def assert_schema_valid(
    test_case: unittest.TestCase, schema_name: str, document: dict[str, Any]
) -> None:
    """Assert a real serialized result conforms to its packaged v1 schema."""
    schema_path = SCHEMA_DIR / schema_name
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(document)
