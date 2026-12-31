"""Regression tests for the exact major-release hosted platform coverage."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.validate_release_matrix import (
    EXPECTED_APPLE_SILICON_RUN_COUNT,
    EXPECTED_MATRIX_JOB_COUNT,
    EXPECTED_TOTAL_CONFIGURATIONS,
    validate_major_publish_gate,
    validate_pull_request_trigger,
    validate_workflow_text,
)

ROOT = Path(__file__).resolve().parents[1]


def _workflow_source(name: str) -> str:
    return (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")


class ReleaseMatrixTests(unittest.TestCase):
    def test_ci_and_publish_workflows_cover_all_thirty_configurations(self) -> None:
        self.assertEqual(EXPECTED_MATRIX_JOB_COUNT, 25)
        self.assertEqual(EXPECTED_APPLE_SILICON_RUN_COUNT, 5)
        self.assertEqual(EXPECTED_TOTAL_CONFIGURATIONS, 30)
        for workflow in ("ci.yml", "publish.yml"):
            with self.subTest(workflow=workflow):
                self.assertEqual(
                    validate_workflow_text(_workflow_source(workflow), workflow), []
                )

    def test_validator_rejects_dropped_parallel_platform(self) -> None:
        source = _workflow_source("ci.yml")
        mutated = source.replace(
            "          - name: Windows ARM64\n            runner: windows-11-arm\n",
            "",
            1,
        )
        errors = validate_workflow_text(mutated, "ci.yml")
        self.assertTrue(
            any("five non-Apple-Silicon name/runner pairs" in x for x in errors)
        )

    def test_validator_rejects_missing_python_minor_from_parallel_matrix(self) -> None:
        source = _workflow_source("publish.yml")
        mutated = source.replace(
            '["3.11", "3.12", "3.13", "3.14", "3.15"]',
            '["3.11", "3.12", "3.13", "3.14"]',
            1,
        )
        errors = validate_workflow_text(mutated, "publish.yml")
        self.assertTrue(any("Python matrix must be" in x for x in errors))

    def test_validator_rejects_missing_python_minor_from_serial_apple_silicon_job(
        self,
    ) -> None:
        source = _workflow_source("ci.yml")
        head, apple_section = source.split("  apple_silicon:\n", 1)
        apple_section = apple_section.replace(
            'python-version: "3.15"', 'python-version: "3.14"', 1
        )
        errors = validate_workflow_text(
            head + "  apple_silicon:\n" + apple_section, "ci.yml"
        )
        self.assertTrue(
            any("serial Apple Silicon job must test CPython" in x for x in errors)
        )

    def test_validator_rejects_missing_arm_audit_or_full_test_run(self) -> None:
        source = _workflow_source("publish.yml")
        head, apple_section = source.split("  apple_silicon:\n", 1)
        apple_section = apple_section.replace(
            "        run: pip-audit --requirement requirements-test.lock --require-hashes --progress-spinner off\n",
            "        run: echo audit omitted\n",
            1,
        )
        errors = validate_workflow_text(
            head + "  apple_silicon:\n" + apple_section, "publish.yml"
        )
        self.assertTrue(any("hash-locked pip-audit" in x for x in errors))

    def test_validator_rejects_expanding_apple_silicon_to_several_runner_allocations(
        self,
    ) -> None:
        source = _workflow_source("ci.yml")
        head, apple_section = source.split("  apple_silicon:\n", 1)
        apple_section = apple_section.replace(
            "    timeout-minutes: 90\n",
            "    strategy:\n      matrix:\n        python-version: [3.11]\n    timeout-minutes: 90\n",
            1,
        )
        errors = validate_workflow_text(
            head + "  apple_silicon:\n" + apple_section, "ci.yml"
        )
        self.assertTrue(any("one runner allocation" in x for x in errors))

    def test_ci_trigger_runs_again_when_major_release_label_is_added(self) -> None:
        self.assertEqual(validate_pull_request_trigger(_workflow_source("ci.yml")), [])

    def test_validator_rejects_ci_trigger_without_labeled_event(self) -> None:
        source = _workflow_source("ci.yml")
        mutated = source.replace(
            "reopened, labeled, unlabeled", "reopened, unlabeled", 1
        )
        errors = validate_pull_request_trigger(mutated)
        self.assertTrue(any("include 'labeled'" in item for item in errors))

    def test_major_publish_job_requires_both_matrix_gates(self) -> None:
        self.assertEqual(
            validate_major_publish_gate(_workflow_source("publish.yml")), []
        )

    def test_validator_rejects_publish_gate_without_apple_silicon_success(self) -> None:
        source = _workflow_source("publish.yml")
        mutated = source.replace(
            "needs.apple_silicon.result == 'success'",
            "needs.apple_silicon.result == 'skipped'",
            1,
        )
        errors = validate_major_publish_gate(mutated)
        self.assertTrue(
            any("apple_silicon.result == success" in item for item in errors)
        )

    def test_validator_rejects_publish_gate_that_does_not_depend_on_arm_job(
        self,
    ) -> None:
        source = _workflow_source("publish.yml")
        mutated = source.replace(
            "needs: [build, major_matrix, apple_silicon]",
            "needs: [build, major_matrix]",
            1,
        )
        errors = validate_major_publish_gate(mutated)
        self.assertTrue(
            any(
                "depend on build, major_matrix and apple_silicon" in item
                for item in errors
            )
        )

    def test_validator_rejects_single_axis_include_overwrite_pattern(self) -> None:
        source = _workflow_source("ci.yml")
        mutated = source.replace("        platform:\n", "        include:\n", 1)
        errors = validate_workflow_text(mutated, "ci.yml")
        self.assertTrue(
            any("missing explicit platform matrix axis" in x for x in errors)
        )
        self.assertTrue(any("do not use include" in x for x in errors))


if __name__ == "__main__":
    unittest.main()
