"""Regression tests for mandatory release coverage and optional Apple Silicon CI."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.validate_release_matrix import (
    EXPECTED_APPLE_SILICON_RUN_COUNT,
    EXPECTED_MATRIX_JOB_COUNT,
    EXPECTED_TOTAL_CONFIGURATIONS,
    validate_major_publish_gate,
    validate_optional_grpc_matrix,
    validate_optional_signing_matrix,
    validate_pull_request_trigger,
    validate_workflow_text,
)

ROOT = Path(__file__).resolve().parents[1]


def _workflow_source(name: str) -> str:
    return (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")


class ReleaseMatrixTests(unittest.TestCase):
    def test_release_gate_requires_25_and_tracks_arm_as_optional(self) -> None:
        self.assertEqual(EXPECTED_MATRIX_JOB_COUNT, 25)
        self.assertEqual(EXPECTED_APPLE_SILICON_RUN_COUNT, 5)
        self.assertEqual(EXPECTED_TOTAL_CONFIGURATIONS, 30)
        for workflow in ("ci.yml", "publish.yml"):
            with self.subTest(workflow=workflow):
                self.assertEqual(
                    validate_workflow_text(_workflow_source(workflow), workflow), []
                )

    def test_validator_rejects_dropped_mandatory_platform(self) -> None:
        source = _workflow_source("ci.yml")
        marker = "  major_matrix:\n"
        start = source.index(marker)
        head, base_matrix = source[:start], source[start:]
        base_matrix = base_matrix.replace(
            "          - name: Windows ARM64\n            runner: windows-11-arm\n",
            "",
            1,
        )
        errors = validate_workflow_text(head + base_matrix, "ci.yml")
        self.assertTrue(
            any("five non-Apple-Silicon name/runner pairs" in x for x in errors)
        )

    def test_validator_rejects_missing_python_minor_from_mandatory_matrix(self) -> None:
        source = _workflow_source("publish.yml")
        mutated = source.replace(
            '["3.11", "3.12", "3.13", "3.14", "3.15"]',
            '["3.11", "3.12", "3.13", "3.14"]',
            1,
        )
        errors = validate_workflow_text(mutated, "publish.yml")
        self.assertTrue(any("Python matrix must be" in x for x in errors))

    def test_optional_apple_silicon_lane_covers_all_five_python_minors(self) -> None:
        source = _workflow_source("ci.yml")
        head, apple_section = source.split("  apple_silicon_optional:\n", 1)
        apple_section = apple_section.replace(
            'python-version: "3.15"', 'python-version: "3.14"', 1
        )
        errors = validate_workflow_text(
            head + "  apple_silicon_optional:\n" + apple_section, "ci.yml"
        )
        self.assertTrue(
            any("optional Apple Silicon job must cover" in x for x in errors)
        )

    def test_validator_rejects_masking_optional_apple_silicon_failures(self) -> None:
        source = _workflow_source("ci.yml")
        marker = "  apple_silicon_optional:\n"
        start = source.index(marker)
        head, apple_section = source[:start], source[start:]
        apple_section = apple_section.replace(
            "    runs-on: macos-26\n",
            "    runs-on: macos-26\n    continue-on-error: true\n",
            1,
        )
        source = head + apple_section
        errors = validate_workflow_text(source, "ci.yml")
        self.assertTrue(any("must expose genuine failures" in x for x in errors))

    def test_validator_rejects_running_optional_apple_silicon_on_pull_requests(
        self,
    ) -> None:
        source = _workflow_source("ci.yml").replace(
            "github.event_name == 'workflow_dispatch' && inputs.run_apple_silicon_optional",
            "github.event_name == 'pull_request' || inputs.run_apple_silicon_optional",
            1,
        )
        errors = validate_workflow_text(source, "ci.yml")
        self.assertTrue(
            any(
                "manual workflow input" in x or "must not be a pull-request gate" in x
                for x in errors
            )
        )

    def test_validator_rejects_missing_optional_arm_audit_or_full_test(self) -> None:
        source = _workflow_source("ci.yml")
        head, apple_section = source.split("  apple_silicon_optional:\n", 1)
        apple_section = apple_section.replace(
            "run: pip-audit --requirement requirements-test.lock --require-hashes --progress-spinner off",
            "run: echo audit omitted",
            1,
        )
        errors = validate_workflow_text(
            head + "  apple_silicon_optional:\n" + apple_section, "ci.yml"
        )
        self.assertTrue(any("install/audit/run the full suite" in x for x in errors))

    def test_validator_rejects_mandatory_apple_silicon_job_in_ci(self) -> None:
        source = _workflow_source("ci.yml").replace(
            "  apple_silicon_optional:\n",
            "  apple_silicon:\n    runs-on: macos-26\n\n  apple_silicon_optional:\n",
            1,
        )
        errors = validate_workflow_text(source, "ci.yml")
        self.assertTrue(any("must not exist as a mandatory job" in x for x in errors))

    def test_ci_trigger_runs_again_when_major_release_label_is_added(self) -> None:
        self.assertEqual(validate_pull_request_trigger(_workflow_source("ci.yml")), [])

    def test_validator_rejects_ci_trigger_without_labeled_event(self) -> None:
        source = _workflow_source("ci.yml").replace(
            "reopened, labeled, unlabeled", "reopened, unlabeled", 1
        )
        errors = validate_pull_request_trigger(source)
        self.assertTrue(any("include 'labeled'" in item for item in errors))

    def test_major_publish_job_requires_base_and_grpc_matrices(self) -> None:
        self.assertEqual(
            validate_major_publish_gate(_workflow_source("publish.yml")), []
        )

    def test_validator_rejects_publish_that_depends_on_apple_silicon(self) -> None:
        source = _workflow_source("publish.yml").replace(
            "needs: [build, major_matrix, grpc_matrix, signing_matrix]",
            "needs: [build, major_matrix, grpc_matrix, signing_matrix, apple_silicon]",
            1,
        )
        errors = validate_major_publish_gate(source)
        self.assertTrue(
            any(
                "depend on build and all three release support matrices" in x
                for x in errors
            )
        )

    def test_validator_rejects_publish_gate_that_requires_apple_silicon_success(
        self,
    ) -> None:
        source = _workflow_source("publish.yml").replace(
            "needs.major_matrix.result == 'success'",
            "needs.major_matrix.result == 'success' && needs.apple_silicon.result == 'success'",
            1,
        )
        errors = validate_major_publish_gate(source)
        self.assertTrue(any("no Apple Silicon result may gate" in x for x in errors))

    def test_validator_rejects_publish_missing_grpc_matrix_dependency(self) -> None:
        source = _workflow_source("publish.yml").replace(
            "needs: [build, major_matrix, grpc_matrix, signing_matrix]",
            "needs: [build, major_matrix, grpc_matrix]",
            1,
        )
        errors = validate_major_publish_gate(source)
        self.assertTrue(
            any(
                "depend on build and all three release support matrices" in x
                for x in errors
            )
        )

    def test_optional_signing_matrices_are_exactly_20_cells(self) -> None:
        self.assertEqual(
            validate_optional_signing_matrix(_workflow_source("ci.yml"), "ci.yml"), []
        )
        self.assertEqual(
            validate_optional_signing_matrix(
                _workflow_source("publish.yml"), "publish.yml"
            ),
            [],
        )

    def test_optional_signing_matrix_rejects_missing_windows_arm64(self) -> None:
        source = _workflow_source("ci.yml").replace(
            "          - name: Windows ARM64\n            runner: windows-11-arm\n",
            "",
            1,
        )
        errors = validate_optional_signing_matrix(source, "ci.yml")
        self.assertTrue(any("signing platform axis" in item for item in errors))

    def test_optional_grpc_matrices_are_exactly_20_cells(self) -> None:
        self.assertEqual(
            validate_optional_grpc_matrix(_workflow_source("ci.yml"), "ci.yml"), []
        )
        self.assertEqual(
            validate_optional_grpc_matrix(
                _workflow_source("publish.yml"), "publish.yml"
            ),
            [],
        )

    def test_optional_grpc_matrix_rejects_windows_arm64(self) -> None:
        source = (
            _workflow_source("ci.yml")
            .replace("Windows x86_64", "Windows ARM64", 1)
            .replace("runner: windows-2025", "runner: windows-11-arm", 1)
        )
        errors = validate_optional_grpc_matrix(source, "ci.yml")
        self.assertTrue(any("Windows ARM64" in item for item in errors))

    def test_validator_rejects_single_axis_include_overwrite_pattern(self) -> None:
        source = _workflow_source("ci.yml")
        marker = "  major_matrix:\n"
        start = source.index(marker)
        head, base_matrix = source[:start], source[start:]
        base_matrix = base_matrix.replace(
            "        platform:\n", "        include:\n", 1
        )
        source = head + base_matrix
        errors = validate_workflow_text(source, "ci.yml")
        self.assertTrue(
            any("missing explicit platform matrix axis" in x for x in errors)
        )
        self.assertTrue(any("do not use include" in x for x in errors))


if __name__ == "__main__":
    unittest.main()
