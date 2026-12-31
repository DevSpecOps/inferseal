"""Protocol contract tests for the KServe/Open Inference V2 REST adapter."""

from __future__ import annotations

import unittest

from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import HttpStatusError, ProtocolError
from inferseal.domain.outcomes import CheckState
from inferseal.protocols.kserve_v2_rest import KServeV2RestClient
from inferseal.transport.http_client import HttpTransport
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture

SERVER_METADATA = {
    "name": "fixture-inference-server",
    "version": "1.2.3",
    "extensions": ["model_repository", "classification"],
}
MODEL_METADATA = {
    "name": "demo-model",
    "versions": ["1", "2"],
    "platform": "onnxruntime_onnx",
    "inputs": [{"name": "input-0", "datatype": "FP32", "shape": [-1, 4]}],
    "outputs": [{"name": "output-0", "datatype": "FP32", "shape": [-1, 2]}],
}


def routes_with_defaults() -> dict[tuple[str, str], FixtureResponse]:
    return {
        ("GET", "/v2/health/live"): FixtureResponse(),
        ("GET", "/v2/health/ready"): FixtureResponse(body={"ready": True}),
        ("GET", "/v2"): FixtureResponse(body=SERVER_METADATA),
        ("GET", "/v2/models/demo-model/ready"): FixtureResponse(
            body={"name": "demo-model", "ready": True}
        ),
        ("GET", "/v2/models/demo-model"): FixtureResponse(body=MODEL_METADATA),
    }


class KServeV2RestTests(unittest.TestCase):
    @staticmethod
    def target(base_url: str, **kwargs: object) -> TargetConfig:
        return TargetConfig(base_url=base_url, model_name="demo-model", **kwargs)

    def test_reads_server_and_model_metadata(self) -> None:
        with LocalKServeFixture(routes_with_defaults()) as server:
            target = self.target(server.base_url)
            client = KServeV2RestClient(target, HttpTransport(target))
            server_metadata = client.server_metadata()
            model_metadata = client.model_metadata()
        self.assertEqual(server_metadata.name, "fixture-inference-server")
        self.assertEqual(
            server_metadata.extensions, ("model_repository", "classification")
        )
        self.assertEqual(model_metadata.versions, ("1", "2"))
        self.assertEqual(model_metadata.signature.inputs[0].shape, (-1, 4))
        self.assertEqual(model_metadata.signature.platform, "onnxruntime_onnx")

    def test_server_liveness_empty_body_uses_http_status(self) -> None:
        with LocalKServeFixture(routes_with_defaults()) as server:
            target = self.target(server.base_url)
            probe = KServeV2RestClient(target, HttpTransport(target)).server_live()
        self.assertEqual(probe.state, CheckState.PASS)
        self.assertEqual(probe.status_code, 200)
        self.assertEqual(probe.source, "http_status")

    def test_server_liveness_validates_live_boolean(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/health/live")] = FixtureResponse(body={"live": True})
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            probe = KServeV2RestClient(target, HttpTransport(target)).server_live()
        self.assertEqual(probe.state, CheckState.PASS)
        self.assertEqual(probe.source, "json_body")

    def test_server_readiness_accepts_current_ready_and_historical_live_fields(
        self,
    ) -> None:
        for body in ({"ready": True}, {"live": True}):
            with self.subTest(body=body):
                routes = routes_with_defaults()
                routes[("GET", "/v2/health/ready")] = FixtureResponse(body=body)
                with LocalKServeFixture(routes) as server:
                    target = self.target(server.base_url)
                    probe = KServeV2RestClient(
                        target, HttpTransport(target)
                    ).server_ready()
                self.assertEqual(probe.state, CheckState.PASS)

    def test_server_readiness_rejects_conflicting_compatibility_fields(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/health/ready")] = FixtureResponse(
            body={"ready": True, "live": False}
        )
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            with self.assertRaisesRegex(ProtocolError, "conflicting"):
                KServeV2RestClient(target, HttpTransport(target)).server_ready()

    def test_health_json_false_is_fail_and_4xx_is_fail(self) -> None:
        for response in (
            FixtureResponse(body={"ready": False}),
            FixtureResponse(status=404),
        ):
            with self.subTest(response=response):
                routes = routes_with_defaults()
                routes[("GET", "/v2/health/ready")] = response
                with LocalKServeFixture(routes) as server:
                    target = self.target(server.base_url)
                    probe = KServeV2RestClient(
                        target, HttpTransport(target)
                    ).server_ready()
                self.assertEqual(probe.state, CheckState.FAIL)

    def test_health_server_error_is_error_not_negative_readiness(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2/health/ready")] = FixtureResponse(status=503)
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            probe = KServeV2RestClient(target, HttpTransport(target)).server_ready()
        self.assertEqual(probe.state, CheckState.ERROR)
        self.assertEqual(probe.status_code, 503)

    def test_model_readiness_accepts_empty_body_or_name_ready_json(self) -> None:
        for response in (
            FixtureResponse(),
            FixtureResponse(body={"name": "demo-model", "ready": True}),
        ):
            with self.subTest(response=response):
                routes = routes_with_defaults()
                routes[("GET", "/v2/models/demo-model/ready")] = response
                with LocalKServeFixture(routes) as server:
                    target = self.target(server.base_url)
                    probe = KServeV2RestClient(
                        target, HttpTransport(target)
                    ).model_ready()
                self.assertEqual(probe.state, CheckState.PASS)

    def test_model_readiness_rejects_name_mismatch_and_false(self) -> None:
        for body in (
            {"name": "other-model", "ready": True},
            {"name": "demo-model", "ready": False},
        ):
            routes = routes_with_defaults()
            routes[("GET", "/v2/models/demo-model/ready")] = FixtureResponse(body=body)
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url)
                client = KServeV2RestClient(target, HttpTransport(target))
                if body["ready"] is False:
                    self.assertEqual(client.model_ready().state, CheckState.FAIL)
                else:
                    with self.assertRaisesRegex(ProtocolError, "name"):
                        client.model_ready()

    def test_versioned_paths_are_encoded_and_signature_keeps_requested_version(
        self,
    ) -> None:
        metadata = {**MODEL_METADATA, "name": "demo model", "versions": ["version 1"]}
        routes = {
            (
                "GET",
                "/v2/models/demo%20model/versions/version%201/ready",
            ): FixtureResponse(),
            ("GET", "/v2/models/demo%20model/versions/version%201"): FixtureResponse(
                body=metadata
            ),
        }
        with LocalKServeFixture(routes) as server:
            target = TargetConfig(
                base_url=server.base_url,
                model_name="demo model",
                model_version="version 1",
            )
            client = KServeV2RestClient(target, HttpTransport(target))
            self.assertEqual(client.model_ready().state, CheckState.PASS)
            model = client.model_metadata()
        self.assertEqual(model.signature.model_version, "version 1")
        self.assertEqual(
            [item.path for item in server.requests],
            [
                "/v2/models/demo%20model/versions/version%201/ready",
                "/v2/models/demo%20model/versions/version%201",
            ],
        )

    def test_server_metadata_requires_all_protocol_fields(self) -> None:
        for body in (
            {"name": "server", "version": "1.0"},
            {"name": "server", "extensions": []},
            {"name": "server", "version": "1.0", "extensions": "unknown"},
        ):
            routes = routes_with_defaults()
            routes[("GET", "/v2")] = FixtureResponse(body=body)
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url)
                with self.assertRaises(ProtocolError):
                    KServeV2RestClient(target, HttpTransport(target)).server_metadata()

    def test_model_metadata_requires_name_platform_inputs_and_outputs(self) -> None:
        bad_values = (
            {**MODEL_METADATA, "name": "another-model"},
            {key: value for key, value in MODEL_METADATA.items() if key != "platform"},
            {**MODEL_METADATA, "inputs": []},
            {**MODEL_METADATA, "outputs": []},
        )
        for body in bad_values:
            routes = routes_with_defaults()
            routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=body)
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url)
                with self.assertRaises(ProtocolError):
                    KServeV2RestClient(target, HttpTransport(target)).model_metadata()

    def test_model_metadata_rejects_bad_tensor_shapes_and_duplicate_names(self) -> None:
        bad_metadata = (
            {
                **MODEL_METADATA,
                "inputs": [{"name": "x", "datatype": "FP32", "shape": [-2]}],
            },
            {
                **MODEL_METADATA,
                "inputs": [{"name": "x", "datatype": "FP32", "shape": [True]}],
            },
            {
                **MODEL_METADATA,
                "inputs": [{"name": "x", "datatype": "FP32", "shape": [1] * 65}],
            },
            {
                **MODEL_METADATA,
                "inputs": [
                    {"name": "x", "datatype": "FP32", "shape": [1]},
                    {"name": "x", "datatype": "FP32", "shape": [2]},
                ],
            },
        )
        for body in bad_metadata:
            routes = routes_with_defaults()
            routes[("GET", "/v2/models/demo-model")] = FixtureResponse(body=body)
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url)
                with self.assertRaises(ProtocolError):
                    KServeV2RestClient(target, HttpTransport(target)).model_metadata()

    def test_model_metadata_rejects_unknown_requested_version_and_null_versions(
        self,
    ) -> None:
        for metadata in (
            {**MODEL_METADATA, "versions": ["other"]},
            {**MODEL_METADATA, "versions": None},
        ):
            routes = routes_with_defaults()
            routes[("GET", "/v2/models/demo-model/versions/missing")] = FixtureResponse(
                body=metadata
            )
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url, model_version="missing")
                with self.assertRaises(ProtocolError):
                    KServeV2RestClient(target, HttpTransport(target)).model_metadata()

    def test_metadata_rejects_duplicate_keys_non_finite_numbers_and_non_utf8(
        self,
    ) -> None:
        bodies = (
            b'{"name":"server","name":"attacker","version":"1","extensions":[]}',
            b'{"name":"server","version":NaN,"extensions":[]}',
            b"\xff\xfe",
        )
        for body in bodies:
            routes = routes_with_defaults()
            routes[("GET", "/v2")] = FixtureResponse(
                body=body, headers={"Content-Type": "application/json"}
            )
            with LocalKServeFixture(routes) as server:
                target = self.target(server.base_url)
                with self.assertRaises(ProtocolError):
                    KServeV2RestClient(target, HttpTransport(target)).server_metadata()

    def test_metadata_rejects_unpaired_unicode_surrogates(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2")] = FixtureResponse(
            body={"name": "\ud800", "version": "1.0", "extensions": []}
        )
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            with self.assertRaisesRegex(ProtocolError, "invalid Unicode"):
                KServeV2RestClient(target, HttpTransport(target)).server_metadata()

    def test_metadata_rejects_non_json_content_type(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2")] = FixtureResponse(
            body=b'{"name":"server"}', headers={"Content-Type": "text/plain"}
        )
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            with self.assertRaisesRegex(ProtocolError, "non-JSON"):
                KServeV2RestClient(target, HttpTransport(target)).server_metadata()

    def test_metadata_http_status_is_preserved_in_typed_error(self) -> None:
        routes = routes_with_defaults()
        routes[("GET", "/v2")] = FixtureResponse(status=404, body={"error": "missing"})
        with LocalKServeFixture(routes) as server:
            target = self.target(server.base_url)
            with self.assertRaises(HttpStatusError) as raised:
                KServeV2RestClient(target, HttpTransport(target)).server_metadata()
        self.assertEqual(raised.exception.status_code, 404)
        self.assertNotIn("missing", str(raised.exception))

    def test_discovery_endpoints_are_get_only_and_metadata_values_are_inert(
        self,
    ) -> None:
        with LocalKServeFixture(routes_with_defaults()) as server:
            target = self.target(server.base_url)
            client = KServeV2RestClient(target, HttpTransport(target))
            client.server_live()
            client.server_ready()
            client.server_metadata()
            client.model_ready()
            client.model_metadata()
        self.assertEqual(len(server.requests), 5)
        self.assertTrue(all(item.method == "GET" for item in server.requests))
        self.assertTrue(all(item.body == b"" for item in server.requests))


if __name__ == "__main__":
    unittest.main()
