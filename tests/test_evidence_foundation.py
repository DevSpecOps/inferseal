"""Tests for canonical JSON and evidence hash primitives."""

from __future__ import annotations

import unittest

from inferseal.domain.errors import ValidationError
from inferseal.evidence.canonical_json import (
    CANONICALIZATION_ID,
    canonical_json_bytes,
    canonical_sha256,
)


class CanonicalJsonTests(unittest.TestCase):
    def test_object_order_and_whitespace_do_not_change_canonical_bytes(self) -> None:
        left = {"z": [1, 2], "a": {"second": 2, "first": 1}}
        right = {"a": {"first": 1, "second": 2}, "z": [1, 2]}
        self.assertEqual(canonical_json_bytes(left), canonical_json_bytes(right))
        self.assertEqual(canonical_sha256(left), canonical_sha256(right))

    def test_array_order_is_semantically_preserved(self) -> None:
        self.assertNotEqual(canonical_sha256([1, 2]), canonical_sha256([2, 1]))

    def test_canonicalization_id_is_versioned(self) -> None:
        self.assertEqual(CANONICALIZATION_ID, "inferseal.canonical-json.v1")

    def test_rejects_non_finite_values_and_non_string_keys(self) -> None:
        with self.assertRaises(ValidationError):
            canonical_json_bytes({"value": float("nan")})
        with self.assertRaises(ValidationError):
            canonical_json_bytes({1: "not a JSON object key"})


if __name__ == "__main__":
    unittest.main()
