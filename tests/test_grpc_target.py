"""Strict target-v3 parsing and TLS configuration validation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from inferseal.configuration.target import (
    TARGET_SCHEMA_V3,
    GrpcTargetConfig,
    transport_target_config_from_mapping,
)
from inferseal.domain.errors import ConfigurationError, ValidationError


class GrpcTargetConfigTests(unittest.TestCase):
    def target(self, **updates: object) -> dict[str, object]:
        return {
            "schema_version": TARGET_SCHEMA_V3,
            "protocol": "kserve-v2-grpc",
            "base_url": "https://inference.example:9001",
            "model_name": "demo-model",
            **updates,
        }

    def test_loads_documented_target_v3_example(self) -> None:
        example = (
            Path(__file__).resolve().parents[1]
            / "docs"
            / "examples"
            / "target-grpc.json"
        )
        target = transport_target_config_from_mapping(
            json.loads(example.read_text(encoding="utf-8"))
        )
        self.assertIsInstance(target, GrpcTargetConfig)
        self.assertEqual(target.model_name, "credit-scoring")
        self.assertEqual(target.model_version, "7")

    def test_loads_https_target_and_round_trips_v3(self) -> None:
        target = transport_target_config_from_mapping(self.target())
        self.assertIsInstance(target, GrpcTargetConfig)
        self.assertEqual(target.protocol, "kserve-v2-grpc")
        self.assertEqual(target.base_url, "https://inference.example:9001")
        self.assertEqual(target.to_dict()["schema_version"], TARGET_SCHEMA_V3)

    def test_allows_plaintext_only_for_loopback(self) -> None:
        target = transport_target_config_from_mapping(
            self.target(base_url="http://127.0.0.1:9001")
        )
        self.assertEqual(target.base_url, "http://127.0.0.1:9001")
        for host in ("http://inference.example:9001", "http://192.0.2.2:9001"):
            with self.subTest(host=host), self.assertRaises(ValidationError):
                transport_target_config_from_mapping(self.target(base_url=host))

    def test_custom_ca_and_authorization_require_tls(self) -> None:
        for updates in (
            {"base_url": "http://127.0.0.1:9001", "ca_bundle": "ca.pem"},
            {"base_url": "http://127.0.0.1:9001", "auth_env": "INFERSEAL_AUTH"},
        ):
            with self.subTest(updates=updates), self.assertRaises(ValidationError):
                transport_target_config_from_mapping(self.target(**updates))

    def test_requires_explicit_port_and_no_path(self) -> None:
        for base_url in (
            "https://inference.example",
            "https://inference.example:9001/v2",
        ):
            with self.subTest(base_url=base_url), self.assertRaises(ValidationError):
                transport_target_config_from_mapping(self.target(base_url=base_url))

    def test_mtls_paths_must_be_paired_and_secure(self) -> None:
        with self.assertRaises(ValidationError):
            transport_target_config_from_mapping(
                self.target(client_certificate="client.crt")
            )
        with self.assertRaises(ValidationError):
            transport_target_config_from_mapping(
                self.target(
                    base_url="http://127.0.0.1:9001",
                    client_certificate="client.crt",
                    client_key="client.key",
                )
            )
        target = transport_target_config_from_mapping(
            self.target(client_certificate="client.crt", client_key="client.key")
        )
        self.assertEqual(target.client_certificate, "client.crt")

    def test_rejects_unknown_fields_and_wrong_protocol(self) -> None:
        with self.assertRaises(ConfigurationError):
            transport_target_config_from_mapping(self.target(token="secret"))
        with self.assertRaises(ConfigurationError):
            transport_target_config_from_mapping(self.target(protocol="kserve-v2-rest"))


if __name__ == "__main__":
    unittest.main()
