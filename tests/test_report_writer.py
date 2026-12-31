"""Safety and serialization tests for explicit report writes."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from inferseal.domain.errors import ConfigurationError
from inferseal.evidence.report_writer import write_json_report


class ReportWriterTests(unittest.TestCase):
    def test_writes_json_once_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            write_json_report(path, {"schema_version": "test.v1", "count": 1})
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                '{\n  "count": 1,\n  "schema_version": "test.v1"\n}\n',
            )
            with self.assertRaisesRegex(ConfigurationError, "refusing to overwrite"):
                write_json_report(path, {"count": 2})
            self.assertIn('"count": 1', path.read_text(encoding="utf-8"))

    def test_rejects_non_finite_json_before_creating_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with self.assertRaisesRegex(ConfigurationError, "strict UTF-8 JSON"):
                write_json_report(path, {"not_finite": float("nan")})
            self.assertFalse(path.exists())

    def test_requires_existing_parent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing" / "report.json"
            with self.assertRaisesRegex(ConfigurationError, "parent directory"):
                write_json_report(path, {"count": 1})
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
