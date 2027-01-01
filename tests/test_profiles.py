"""Tests for strict verification profiles and deterministic suite selection."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from inferseal.application.profile_selection import select_profile_cases
from inferseal.configuration.profile_loader import (
    PROFILE_SCHEMA,
    load_verification_profile,
    profile_from_mapping,
)
from inferseal.domain.errors import ConfigurationError, ValidationError
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as InferenceCase
from inferseal.domain.verification_profile import (
    BUILTIN_PROFILES,
    VerificationProfile,
)


def _case(case_id: str, *labels: str) -> InferenceCase:
    return InferenceCase(
        case_id=case_id,
        inputs=(TensorPayload("features", "FP32", (1,), [1.0]),),
        labels=labels,
    )


class VerificationProfileDomainTests(unittest.TestCase):
    def test_profile_is_frozen_and_normalizes_selector_sequences(self) -> None:
        profile = VerificationProfile(
            "nightly",
            include_labels=["smoke", "nightly"],  # type: ignore[arg-type]
        )
        self.assertEqual(profile.include_labels, ("smoke", "nightly"))
        with self.assertRaises((AttributeError, TypeError)):
            profile.profile_id = "other"  # type: ignore[misc]

    def test_rejects_invalid_profile_ids(self) -> None:
        for profile_id in ("", "Smoke", "1-smoke", "smoke profile", "a" * 65):
            with self.subTest(profile_id=profile_id):
                with self.assertRaises(ValidationError):
                    VerificationProfile(profile_id)

    def test_rejects_invalid_or_duplicate_selectors(self) -> None:
        for field in (
            "include_labels",
            "include_case_ids",
            "exclude_labels",
            "exclude_case_ids",
        ):
            for values in (("smoke", "smoke"), ("",), (" padded ",), ("bad\nlabel",)):
                with self.subTest(field=field, values=values):
                    with self.assertRaises(ValidationError):
                        VerificationProfile("valid", **{field: values})

    def test_rejects_string_instead_of_selector_sequence(self) -> None:
        with self.assertRaises(ValidationError):
            VerificationProfile("valid", include_labels="smoke")  # type: ignore[arg-type]

    def test_rejects_limits_outside_hard_bounds(self) -> None:
        for kwargs in (
            {"max_cases": 0},
            {"max_cases": 10_001},
            {"max_cases": True},
            {"max_requests": 0},
            {"max_requests": 2_001},
            {"max_requests": 1.5},
            {"max_duration_seconds": 0},
            {"max_duration_seconds": 3_601},
            {"max_duration_seconds": float("inf")},
            {"minimum_coverage": -0.01},
            {"minimum_coverage": 1.01},
            {"minimum_coverage": float("nan")},
            {"minimum_gate_coverage": 0.0},
            {"minimum_gate_coverage": 1.01},
            {"minimum_gate_coverage": float("inf")},
            {"minimum_gate_coverage": True},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValidationError):
                    VerificationProfile("valid", **kwargs)

    def test_builtin_profiles_have_expected_selector_and_budget_semantics(self) -> None:
        self.assertEqual(set(BUILTIN_PROFILES), {"smoke", "standard", "deep"})
        self.assertEqual(BUILTIN_PROFILES["smoke"].include_labels, ("smoke",))
        self.assertEqual(
            BUILTIN_PROFILES["standard"].include_labels, ("smoke", "standard")
        )
        self.assertEqual(BUILTIN_PROFILES["deep"].include_labels, ())
        self.assertEqual(BUILTIN_PROFILES["smoke"].max_requests, 100)
        self.assertEqual(BUILTIN_PROFILES["standard"].max_cases, 250)
        self.assertEqual(BUILTIN_PROFILES["deep"].minimum_coverage, 1.0)
        self.assertEqual(BUILTIN_PROFILES["smoke"].minimum_gate_coverage, 0.1)
        self.assertEqual(BUILTIN_PROFILES["standard"].minimum_gate_coverage, 0.5)
        self.assertEqual(BUILTIN_PROFILES["deep"].minimum_gate_coverage, 1.0)
        self.assertEqual(BUILTIN_PROFILES["deep"].max_duration_seconds, 1800.0)


class VerificationProfileLoaderTests(unittest.TestCase):
    def test_loads_builtin_profiles(self) -> None:
        for name in ("smoke", "standard", "deep"):
            with self.subTest(name=name):
                loaded = load_verification_profile(name)
                self.assertEqual(loaded, BUILTIN_PROFILES[name])

    def test_loads_valid_custom_profile_file(self) -> None:
        document = {
            "schema_version": PROFILE_SCHEMA,
            "profile_id": "nightly",
            "include_labels": ["nightly", "smoke"],
            "exclude_case_ids": ["known-flaky"],
            "max_cases": 25,
            "max_requests": 50,
            "max_duration_seconds": 90,
            "minimum_coverage": 0.25,
            "minimum_gate_coverage": 0.4,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            profile = load_verification_profile(path)
        self.assertEqual(profile.profile_id, "nightly")
        self.assertEqual(profile.include_labels, ("nightly", "smoke"))
        self.assertEqual(profile.exclude_case_ids, ("known-flaky",))
        self.assertEqual(profile.max_cases, 25)
        self.assertEqual(profile.max_requests, 50)
        self.assertEqual(profile.max_duration_seconds, 90.0)
        self.assertEqual(profile.minimum_coverage, 0.25)
        self.assertEqual(profile.minimum_gate_coverage, 0.4)

    def test_profile_from_mapping_rejects_unknown_fields_and_versions(self) -> None:
        base = {"schema_version": PROFILE_SCHEMA, "profile_id": "smoke"}
        with self.assertRaises(ConfigurationError):
            profile_from_mapping({**base, "random_sampling": True})
        with self.assertRaises(ConfigurationError):
            profile_from_mapping(
                {**base, "schema_version": "inferseal.verification-profile.v2"}
            )

    def test_loader_rejects_duplicate_keys_non_finite_numbers_and_bom(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            for content in (
                '{"schema_version":"inferseal.verification-profile.v1","profile_id":"one","profile_id":"two"}',
                '{"schema_version":"inferseal.verification-profile.v1","profile_id":"one","minimum_coverage":NaN}',
                '\ufeff{"schema_version":"inferseal.verification-profile.v1","profile_id":"one"}',
            ):
                path.write_text(content, encoding="utf-8")
                with (
                    self.subTest(content=content),
                    self.assertRaises(ConfigurationError),
                ):
                    load_verification_profile(path)

    def test_loader_rejects_invalid_utf8_and_oversized_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            path.write_bytes(b"\xff")
            with self.assertRaises(ConfigurationError):
                load_verification_profile(path)
            path.write_bytes(b" " * 65_537)
            with self.assertRaises(ConfigurationError):
                load_verification_profile(path)

    def test_loader_rejects_explicit_null_and_wrong_numeric_types(self) -> None:
        base = {"schema_version": PROFILE_SCHEMA, "profile_id": "custom"}
        for change in (
            {"max_cases": None},
            {"max_requests": None},
            {"max_duration_seconds": None},
            {"minimum_coverage": None},
            {"minimum_gate_coverage": None},
            {"max_duration_seconds": 10**10_000},
            {"minimum_coverage": 10**10_000},
            {"max_cases": 2.5},
            {"max_requests": True},
        ):
            with self.subTest(change=change), self.assertRaises(ConfigurationError):
                profile_from_mapping({**base, **change})

    def test_unknown_builtin_name_does_not_fall_back_to_a_default(self) -> None:
        with self.assertRaises(ConfigurationError):
            load_verification_profile("smok")


class ProfileSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.suite = (
            _case("case-01", "smoke"),
            _case("case-02", "standard"),
            _case("case-03", "deep"),
            _case("case-04", "smoke", "nightly"),
            _case("case-05"),
        )

    def test_smoke_standard_and_deep_preserve_suite_order(self) -> None:
        smoke = select_profile_cases(self.suite, BUILTIN_PROFILES["smoke"])
        standard = select_profile_cases(self.suite, BUILTIN_PROFILES["standard"])
        deep = select_profile_cases(self.suite, BUILTIN_PROFILES["deep"])
        self.assertEqual(smoke.selected_case_ids, ("case-01", "case-04"))
        self.assertEqual(standard.selected_case_ids, ("case-01", "case-02", "case-04"))
        self.assertEqual(
            deep.selected_case_ids, tuple(case.case_id for case in self.suite)
        )
        self.assertEqual(smoke.coverage_ratio, 0.4)

    def test_include_case_ids_and_labels_use_union_semantics(self) -> None:
        profile = VerificationProfile(
            "union", include_labels=("nightly",), include_case_ids=("case-02",)
        )
        selection = select_profile_cases(self.suite, profile)
        self.assertEqual(selection.selected_case_ids, ("case-02", "case-04"))

    def test_exclusions_take_precedence_over_inclusions(self) -> None:
        profile = VerificationProfile(
            "exclude",
            include_labels=("smoke",),
            exclude_labels=("nightly",),
            exclude_case_ids=("case-01",),
        )
        with self.assertRaises(ConfigurationError):
            select_profile_cases(self.suite, profile)

    def test_omission_reasons_distinguish_selector_and_exclusion(self) -> None:
        profile = VerificationProfile(
            "limited",
            include_labels=("smoke",),
            exclude_case_ids=("case-04",),
        )
        selection = select_profile_cases(self.suite, profile)
        reasons = {item.case_id: item.reason for item in selection.omitted_cases}
        self.assertEqual(reasons["case-04"], "EXCLUDED_BY_CASE_ID")
        self.assertEqual(reasons["case-02"], "NOT_SELECTED_BY_PROFILE")
        self.assertEqual(reasons["case-03"], "NOT_SELECTED_BY_PROFILE")
        self.assertEqual(reasons["case-05"], "NOT_SELECTED_BY_PROFILE")

    def test_case_budget_truncates_in_original_order_and_records_omissions(
        self,
    ) -> None:
        profile = VerificationProfile("limit", max_cases=2)
        selection = select_profile_cases(self.suite, profile)
        self.assertEqual(selection.selected_case_ids, ("case-01", "case-02"))
        self.assertEqual(
            [item.reason for item in selection.omitted_cases],
            ["MAX_CASES_LIMIT"] * 3,
        )

    def test_request_budget_accounts_for_endpoint_multiplicity(self) -> None:
        profile = VerificationProfile("fleet", max_requests=5)
        selection = select_profile_cases(self.suite, profile, request_multiplier=2)
        self.assertEqual(selection.selected_case_ids, ("case-01", "case-02"))
        self.assertEqual(selection.planned_request_count, 4)
        self.assertEqual(selection.effective_max_requests, 5)
        self.assertEqual(selection.omitted_cases[-1].reason, "MAX_REQUESTS_LIMIT")

    def test_request_budget_rejects_less_than_one_case(self) -> None:
        profile = VerificationProfile("too-small", max_requests=1)
        with self.assertRaises(ConfigurationError):
            select_profile_cases(self.suite, profile, request_multiplier=2)

    def test_minimum_coverage_fails_before_network_work(self) -> None:
        profile = VerificationProfile(
            "floor", include_labels=("smoke",), minimum_coverage=0.5
        )
        with self.assertRaisesRegex(
            ConfigurationError, "no inference requests were sent"
        ):
            select_profile_cases(self.suite, profile)

    def test_empty_eligibility_and_duplicate_case_ids_fail_closed(self) -> None:
        with self.assertRaises(ConfigurationError):
            select_profile_cases(
                self.suite, VerificationProfile("none", include_labels=("missing",))
            )
        duplicated = (self.suite[0], self.suite[0])
        with self.assertRaises(ValidationError):
            select_profile_cases(duplicated, BUILTIN_PROFILES["deep"])

    def test_rejects_python_api_suite_larger_than_hard_case_limit(self) -> None:
        oversized = (self.suite[0],) * 10_001
        with self.assertRaisesRegex(ValidationError, "hard limit"):
            select_profile_cases(oversized, BUILTIN_PROFILES["deep"])

    def test_rejects_invalid_request_multiplier_and_non_tuple_suite(self) -> None:
        for multiplier in (0, 9, True, 1.5):
            with (
                self.subTest(multiplier=multiplier),
                self.assertRaises(ValidationError),
            ):
                select_profile_cases(
                    self.suite, BUILTIN_PROFILES["deep"], request_multiplier=multiplier
                )  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            select_profile_cases(list(self.suite), BUILTIN_PROFILES["deep"])  # type: ignore[arg-type]

    def test_effective_gate_coverage_floor_is_checked_before_network_and_does_not_mutate_profile(
        self,
    ) -> None:
        profile = VerificationProfile(
            "gate-floor", include_labels=("smoke",), minimum_gate_coverage=0.6
        )
        with self.assertRaisesRegex(
            ConfigurationError, "no inference requests were sent"
        ):
            select_profile_cases(
                self.suite,
                profile,
                minimum_coverage_floor=profile.minimum_gate_coverage,
            )
        selection = select_profile_cases(
            self.suite,
            profile,
            minimum_coverage_floor=0.2,
        )
        self.assertEqual(selection.profile, profile)
        self.assertEqual(
            selection.profile_sha256,
            select_profile_cases(self.suite, profile).profile_sha256,
        )

    def test_profile_fingerprint_and_report_are_deterministic(self) -> None:
        profile = BUILTIN_PROFILES["standard"]
        first = select_profile_cases(self.suite, profile)
        second = select_profile_cases(self.suite, profile)
        self.assertEqual(first.profile_sha256, second.profile_sha256)
        self.assertEqual(first.to_dict(), second.to_dict())
        self.assertEqual(len(first.profile_sha256), 64)


if __name__ == "__main__":
    unittest.main()
