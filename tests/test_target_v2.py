"""Strict transport-target v2 configuration tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from inferseal.configuration.target import (
    BinaryTargetConfig,
    GrpcTargetConfig,
    TargetConfig,
    load_target_config,
    load_transport_target_config,
    transport_target_config_from_mapping,
)
from inferseal.domain.errors import ConfigurationError
from inferseal.evidence.input_fingerprints import redacted_target_document


class BinaryTargetConfigTests(unittest.TestCase):
    def test_binary_target_v2_round_trips_and_is_explicit(self) -> None:
        target = BinaryTargetConfig(
            base_url="https://inference.example", model_name="model"
        )
        self.assertEqual(target.to_dict()["schema_version"], "inferseal.target.v2")
        self.assertEqual(target.to_dict()["tensor_data_format"], "binary")
        self.assertEqual(transport_target_config_from_mapping(target.to_dict()), target)

    def test_binary_target_fingerprint_binds_transport_format_without_changing_v1(
        self,
    ) -> None:
        json_target = TargetConfig(
            base_url="https://inference.example", model_name="model"
        )
        binary_target = BinaryTargetConfig(
            base_url="https://inference.example", model_name="model"
        )
        json_document = redacted_target_document(json_target)
        binary_document = redacted_target_document(binary_target)
        self.assertEqual(
            json_document["schema_version"], "inferseal.target-fingerprint.v1"
        )
        self.assertEqual(
            binary_document["schema_version"], "inferseal.target-fingerprint.v2"
        )
        self.assertNotIn("tensor_data_format", json_document)
        self.assertEqual(binary_document["tensor_data_format"], "binary")
        from inferseal.evidence.canonical_json import canonical_sha256

        self.assertNotEqual(
            canonical_sha256(json_document), canonical_sha256(binary_document)
        )

    def test_transport_mapping_requires_a_json_object(self) -> None:
        from inferseal.configuration.target import transport_target_config_from_mapping

        with self.assertRaisesRegex(ConfigurationError, "must be a JSON object"):
            transport_target_config_from_mapping(None)  # type: ignore[arg-type]

    def test_json_v1_remains_default_and_unchanged(self) -> None:
        value = {
            "schema_version": "inferseal.target.v1",
            "protocol": "kserve-v2-rest",
            "base_url": "https://inference.example",
            "model_name": "model",
        }
        loaded = transport_target_config_from_mapping(value)
        self.assertIs(type(loaded), TargetConfig)
        serialized = loaded.to_dict()
        self.assertEqual(serialized["schema_version"], "inferseal.target.v1")
        self.assertEqual(serialized["base_url"], value["base_url"])
        self.assertEqual(serialized["model_name"], value["model_name"])
        self.assertNotIn("tensor_data_format", serialized)
        self.assertEqual(
            load_target_config_from_mapping(value).to_dict()["schema_version"],
            "inferseal.target.v1",
        )

    def test_v2_requires_binary_format_and_rejects_unknown_fields(self) -> None:
        base = {
            "schema_version": "inferseal.target.v2",
            "protocol": "kserve-v2-rest",
            "base_url": "https://inference.example",
            "model_name": "model",
            "tensor_data_format": "binary",
        }
        with self.assertRaises(ConfigurationError):
            transport_target_config_from_mapping({**base, "tensor_data_format": "json"})
        with self.assertRaises(ConfigurationError):
            transport_target_config_from_mapping({**base, "unexpected": True})
        with self.assertRaises(ConfigurationError):
            transport_target_config_from_mapping(
                {**base, "schema_version": "inferseal.target.v3"}
            )

    def test_loads_target_v2_from_file_but_legacy_loader_stays_v1_only(self) -> None:
        target = BinaryTargetConfig(
            base_url="https://inference.example", model_name="model"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "target.json"
            path.write_text(json.dumps(target.to_dict()), encoding="utf-8")
            self.assertEqual(load_transport_target_config(path), target)
            with self.assertRaises(ConfigurationError):
                load_target_config(path)


def load_target_config_from_mapping(value: dict[str, object]) -> TargetConfig:
    """Use the historical v1 mapper to prove that it remains v1-only."""
    from inferseal.configuration.target import target_config_from_mapping

    return target_config_from_mapping(value)


if __name__ == "__main__":
    unittest.main()


class GrpcTargetFingerprintTests(unittest.TestCase):
    def test_v3_fingerprint_records_configuration_without_exposing_paths(self) -> None:
        target = GrpcTargetConfig(
            base_url="https://inference.example:9001",
            model_name="model",
            auth_env="INFERSEAL_AUTH",
            ca_bundle="/private/ca.pem",
            client_certificate="/private/client.crt",
            client_key="/private/client.key",
        )
        document = redacted_target_document(target)
        self.assertEqual(document["schema_version"], "inferseal.target-fingerprint.v3")
        self.assertTrue(document["authentication_configured"])
        self.assertTrue(document["custom_ca_bundle_configured"])
        self.assertTrue(document["client_certificate_configured"])
        self.assertTrue(document["client_key_configured"])
        self.assertEqual(
            document["client_certificate_path_sha256"],
            hashlib.sha256(b"/private/client.crt").hexdigest(),
        )
        serialized = json.dumps(document, sort_keys=True)
        for path in (
            "/private/ca.pem",
            "/private/client.crt",
            "/private/client.key",
            "INFERSEAL_AUTH",
        ):
            self.assertNotIn(path, serialized)
