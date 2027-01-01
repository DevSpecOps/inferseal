"""Tests for strict target, policy and JSONL suite loaders."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from inferseal.configuration import load_policy, load_target_config, load_test_suite
from inferseal.configuration.policy_loader import POLICY_SCHEMA, policy_from_mapping
from inferseal.configuration.suite_loader import SUITE_SCHEMA
from inferseal.configuration.target import TARGET_SCHEMA, target_config_from_mapping
from inferseal.domain.errors import ConfigurationError, ValidationError


class TargetConfigurationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = {
            "schema_version": TARGET_SCHEMA,
            "protocol": "kserve-v2-rest",
            "base_url": "http://127.0.0.1:8080/",
            "model_name": "demo-model",
        }

    def test_defaults_and_url_normalization(self) -> None:
        target = target_config_from_mapping(self.base)
        self.assertEqual(target.base_url, "http://127.0.0.1:8080")
        self.assertEqual(target.max_response_bytes, 8_388_608)
        self.assertEqual(target.connect_timeout_seconds, 5.0)
        self.assertNotIn("auth_env", target.to_dict())

    def test_target_mapping_round_trips(self) -> None:
        target = target_config_from_mapping(self.base)
        self.assertEqual(target_config_from_mapping(target.to_dict()), target)

    def test_rejects_remote_cleartext_and_credentials(self) -> None:
        for base_url in ("http://example.com", "https://user:pass@example.com"):
            with self.subTest(base_url=base_url):
                mapping = {**self.base, "base_url": base_url}
                with self.assertRaises(ValidationError):
                    target_config_from_mapping(mapping)

    def test_rejects_query_fragment_and_dot_segments(self) -> None:
        for base_url in (
            "https://example.com/path?token=value",
            "https://example.com/path#fragment",
            "https://example.com/a/%2e%2e/b",
            "https://example.com/a/%252e%252e/b",
            "https://example.com/a/%25252e%25252e/b",
        ):
            with self.subTest(base_url=base_url):
                with self.assertRaises(ValidationError):
                    target_config_from_mapping({**self.base, "base_url": base_url})

    def test_rejects_dot_segment_model_names_and_backslashes(self) -> None:
        for field, value in (
            ("model_name", ".."),
            ("model_version", "."),
            ("model_name", "a\\b"),
        ):
            mapping = {**self.base, field: value}
            if field == "model_version":
                mapping["model_version"] = value
            with (
                self.subTest(field=field, value=value),
                self.assertRaises(ValidationError),
            ):
                target_config_from_mapping(mapping)

    def test_rejects_authentication_over_cleartext_http(self) -> None:
        with self.assertRaises(ValidationError):
            target_config_from_mapping({**self.base, "auth_env": "INFERSEAL_TOKEN"})

    def test_rejects_explicit_null_optional_fields(self) -> None:
        with self.assertRaises(ConfigurationError):
            target_config_from_mapping({**self.base, "auth_env": None})

    def test_rejects_unknown_schema_major_version(self) -> None:
        with self.assertRaisesRegex(ConfigurationError, "schema_version"):
            target_config_from_mapping(
                {**self.base, "schema_version": "inferseal.target.v2"}
            )

    def test_rejects_unknown_literal_secret_field(self) -> None:
        with self.assertRaises(ConfigurationError):
            target_config_from_mapping({**self.base, "token": "do-not-accept"})

    def test_rejects_encoded_path_with_excessive_decode_layers(self) -> None:
        encoded = "%2e%2e"
        for _ in range(20):
            encoded = encoded.replace("%", "%25")
        with self.assertRaises(ValidationError):
            target_config_from_mapping(
                {**self.base, "base_url": f"https://example.com/{encoded}/x"}
            )

    def test_rejects_invalid_env_variable_name_and_timeouts(self) -> None:
        with self.assertRaises(ValidationError):
            target_config_from_mapping({**self.base, "auth_env": "Bearer token"})
        with self.assertRaises(ValidationError):
            target_config_from_mapping({**self.base, "connect_timeout_seconds": 0})

    def test_json_loader_rejects_duplicate_keys_and_invalid_documents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "target.json"
            path.write_text(
                '{"schema_version":"inferseal.target.v1","schema_version":"x"}',
                encoding="utf-8",
            )
            with self.assertRaises(ConfigurationError):
                load_target_config(path)
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                load_target_config(path)

    def test_documented_example_target_loads(self) -> None:
        example = (
            Path(__file__).resolve().parents[1] / "docs" / "examples" / "target.json"
        )
        target = load_target_config(example)
        self.assertEqual(target.model_name, "demo-model")
        self.assertEqual(target.base_url, "http://127.0.0.1:8080")

    def test_json_loader_accepts_valid_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "target.json"
            path.write_text(json.dumps(self.base), encoding="utf-8")
            target = load_target_config(path)
            self.assertEqual(target.model_name, "demo-model")


class PolicyTests(unittest.TestCase):
    def test_loads_explicit_non_vacuous_policy(self) -> None:
        policy = policy_from_mapping(
            {
                "schema_version": POLICY_SCHEMA,
                "policy_id": "ci-gate",
                "required_checks": ["server.ready", "model.ready"],
                "atol": 0.0001,
            }
        )
        self.assertEqual(policy.required_checks, ("server.ready", "model.ready"))
        self.assertEqual(policy.atol, 0.0001)

    def test_rejects_unknown_schema_major_version(self) -> None:
        with self.assertRaisesRegex(ConfigurationError, "schema_version"):
            policy_from_mapping(
                {
                    "schema_version": "inferseal.policy.v2",
                    "policy_id": "ci",
                    "required_checks": ["server.ready"],
                }
            )

    def test_rejects_empty_duplicate_and_invalid_check_ids(self) -> None:
        valid = {
            "schema_version": POLICY_SCHEMA,
            "policy_id": "ci",
            "required_checks": ["server.ready"],
        }
        for checks in ([], ["server.ready", "server.ready"], ["INVALID ID"]):
            with self.subTest(checks=checks), self.assertRaises(ConfigurationError):
                policy_from_mapping({**valid, "required_checks": checks})

    def test_documented_example_policy_loads(self) -> None:
        example = (
            Path(__file__).resolve().parents[1] / "docs" / "examples" / "policy.json"
        )
        policy = load_policy(example)
        self.assertEqual(policy.policy_id, "demo-release-gate")
        self.assertEqual(len(policy.required_checks), 4)

    def test_policy_file_loader(self) -> None:
        value = {
            "schema_version": POLICY_SCHEMA,
            "policy_id": "ci",
            "required_checks": ["server.ready"],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            self.assertEqual(load_policy(path).policy_id, "ci")


class GoldenSuiteTests(unittest.TestCase):
    def _write_suite(self, directory: str, records: list[dict[str, object]]) -> Path:
        path = Path(directory) / "golden.jsonl"
        lines = [json.dumps({"schema_version": SUITE_SCHEMA})]
        lines.extend(json.dumps(record) for record in records)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _case(case_id: str) -> dict[str, object]:
        return {
            "case_id": case_id,
            "inputs": [
                {"name": "x", "datatype": "FP32", "shape": [2], "data": [1.0, 2.0]}
            ],
            "expected_outputs": [
                {"name": "y", "datatype": "FP32", "shape": [1], "data": [3.0]}
            ],
            "labels": ["smoke"],
        }

    def test_documented_example_suite_loads(self) -> None:
        example = (
            Path(__file__).resolve().parents[1] / "docs" / "examples" / "golden.jsonl"
        )
        cases = load_test_suite(example)
        self.assertEqual([case.case_id for case in cases], ["smoke-vector-001"])
        self.assertEqual(cases[0].expected_outputs[0].data, (0.5, 1.0))

    def test_loads_cases_and_preserves_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_suite(
                directory, [self._case("case-a"), self._case("case-b")]
            )
            cases = load_test_suite(path)
            self.assertEqual([case.case_id for case in cases], ["case-a", "case-b"])
            self.assertEqual(cases[0].inputs[0].shape, (2,))

    def test_streaming_loader_accepts_crlf_without_reading_whole_file(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "golden.jsonl"
            records = [self._case("case-crlf-a"), self._case("case-crlf-b")]
            lines = [
                json.dumps({"schema_version": SUITE_SCHEMA}),
                *map(json.dumps, records),
            ]
            path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
            with patch.object(
                Path,
                "read_bytes",
                side_effect=AssertionError(
                    "JSONL loader must not materialize the full file"
                ),
            ):
                loaded = load_test_suite(path)
        self.assertEqual(
            [case.case_id for case in loaded], ["case-crlf-a", "case-crlf-b"]
        )

    def test_streaming_loader_enforces_per_line_limit(self) -> None:
        from inferseal.configuration.suite_loader import MAX_SUITE_LINE_BYTES

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large-line.jsonl"
            header = json.dumps({"schema_version": SUITE_SCHEMA})
            oversized_line = " " * (MAX_SUITE_LINE_BYTES + 1)
            path.write_text(header + "\n" + oversized_line + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "per-line size limit"):
                load_test_suite(path)

    def test_streaming_loader_enforces_file_size_before_parsing(self) -> None:
        from inferseal.configuration.suite_loader import MAX_SUITE_BYTES

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized.jsonl"
            with path.open("wb") as stream:
                stream.truncate(MAX_SUITE_BYTES + 1)
            with self.assertRaisesRegex(ConfigurationError, "exceeds"):
                load_test_suite(path)

    def test_rejects_duplicate_case_ids_and_unknown_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_suite(
                directory, [self._case("same"), self._case("same")]
            )
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)
            path = self._write_suite(directory, [{**self._case("one"), "extra": True}])
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)

    def test_rejects_invalid_tensor_shape_and_data_count(self) -> None:
        record = self._case("bad")
        inputs = record["inputs"]
        assert isinstance(inputs, list)
        inputs[0]["data"] = [1.0]
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_suite(directory, [record])
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)

    def test_rejects_wrong_header_and_empty_suite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "golden.jsonl"
            path.write_text(
                '{"schema_version":"inferseal.suite.v2"}\n', encoding="utf-8"
            )
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)
            path.write_text(
                json.dumps({"schema_version": SUITE_SCHEMA}) + "\n", encoding="utf-8"
            )
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)

    def test_rejects_null_optional_case_fields(self) -> None:
        for field in ("expected_outputs", "atol", "rtol"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                record = self._case("null-field")
                record[field] = None
                path = self._write_suite(directory, [record])
                with self.assertRaises(ConfigurationError):
                    load_test_suite(path)

    def test_rejects_duplicate_keys_and_non_finite_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "golden.jsonl"
            path.write_text(
                json.dumps({"schema_version": SUITE_SCHEMA})
                + '\n{"case_id":"a","case_id":"b","inputs":[]}\n',
                encoding="utf-8",
            )
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)
            path.write_text(
                json.dumps({"schema_version": SUITE_SCHEMA})
                + '\n{"case_id":"a","inputs":[{"name":"x","datatype":"FP32","shape":[1],"data":[NaN]}]}\n',
                encoding="utf-8",
            )
            with self.assertRaises(ConfigurationError):
                load_test_suite(path)


if __name__ == "__main__":
    unittest.main()
