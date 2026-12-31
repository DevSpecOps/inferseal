"""Public API exposure checks for the Phase 4 application services."""

from __future__ import annotations

import unittest

from inferseal.public_api import (
    BenchmarkReport,
    CaseComparison,
    ComparisonReport,
    DifferenceClass,
    TensorDifference,
    compare_suite,
    nearest_rank_percentile,
    run_benchmark,
)


class Phase4PublicApiTests(unittest.TestCase):
    def test_benchmark_and_comparison_services_are_exported(self) -> None:
        self.assertTrue(callable(run_benchmark))
        self.assertTrue(callable(nearest_rank_percentile))
        self.assertTrue(callable(compare_suite))
        self.assertEqual(DifferenceClass.IDENTICAL.value, "identical")
        self.assertTrue(BenchmarkReport)
        self.assertTrue(ComparisonReport)
        self.assertTrue(CaseComparison)
        self.assertTrue(TensorDifference)


if __name__ == "__main__":
    unittest.main()
