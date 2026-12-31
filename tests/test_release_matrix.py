"""Regression tests for the exact major-release hosted matrix definition."""

from __future__ import annotations

from pathlib import Path
import unittest

from scripts.validate_release_matrix import validate_workflow_text

ROOT = Path(__file__).resolve().parents[1]


class ReleaseMatrixTests(unittest.TestCase):
    def test_ci_and_publish_workflows_define_all_thirty_matrix_jobs(self) -> None:
        for workflow in ("ci.yml", "publish.yml"):
            with self.subTest(workflow=workflow):
                source = (ROOT / ".github" / "workflows" / workflow).read_text(
                    encoding="utf-8"
                )
                self.assertEqual(validate_workflow_text(source, workflow), [])

    def test_validator_rejects_dropped_platform(self) -> None:
        path = ROOT / ".github" / "workflows" / "ci.yml"
        source = path.read_text(encoding="utf-8")
        mutated = source.replace(
            "          - name: Windows ARM64\n            runner: windows-11-arm\n",
            "",
            1,
        )
        errors = validate_workflow_text(mutated, "ci.yml")
        self.assertTrue(any("six supported name/runner pairs" in x for x in errors))

    def test_validator_rejects_missing_python_minor(self) -> None:
        path = ROOT / ".github" / "workflows" / "publish.yml"
        source = path.read_text(encoding="utf-8")
        mutated = source.replace('"3.14", ', "", 1)
        errors = validate_workflow_text(mutated, "publish.yml")
        self.assertTrue(any("Python matrix must be" in x for x in errors))

    def test_validator_rejects_single_axis_include_overwrite_pattern(self) -> None:
        path = ROOT / ".github" / "workflows" / "ci.yml"
        source = path.read_text(encoding="utf-8")
        mutated = source.replace("        platform:\n", "        include:\n", 1)
        errors = validate_workflow_text(mutated, "ci.yml")
        self.assertTrue(
            any("missing explicit platform matrix axis" in x for x in errors)
        )
        self.assertTrue(any("do not use include" in x for x in errors))


if __name__ == "__main__":
    unittest.main()
