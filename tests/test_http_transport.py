"""Security and bounded-I/O tests for the direct Standard Library transport."""

from __future__ import annotations

import ssl
import unittest
from unittest.mock import patch

from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ConfigurationError, ProtocolError, TransportError
from inferseal.transport.http_client import HttpTransport
from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture


class _FakeSocket:
    def __init__(self) -> None:
        self.timeouts: list[float] = []

    def settimeout(self, value: float) -> None:
        self.timeouts.append(value)


class _FakeResponse:
    def __init__(
        self,
        status: int = 200,
        headers: list[tuple[str, str]] | None = None,
        body: bytes = b"",
    ) -> None:
        self.status = status
        self._headers = headers or [("Content-Length", str(len(body)))]
        self._body = body
        self._read = False

    def getheaders(self) -> list[tuple[str, str]]:
        return self._headers

    def read(self, amount: int = -1) -> bytes:
        if self._read:
            return b""
        self._read = True
        return self._body[:amount]


class _FakeHttpsConnection:
    instances: list[_FakeHttpsConnection] = []
    responses: list[_FakeResponse] = []

    def __init__(
        self,
        host: str,
        port: int,
        *,
        timeout: float,
        context: ssl.SSLContext,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.context = context
        self.sock = _FakeSocket()
        self.requests: list[tuple[str, str, dict[str, str], bytes | None]] = []
        self.closed = False
        self.__class__.instances.append(self)

    def request(
        self,
        method: str,
        target: str,
        *,
        headers: dict[str, str],
        body: bytes | None = None,
    ) -> None:
        self.requests.append((method, target, headers, body))

    def getresponse(self) -> _FakeResponse:
        if self.sock.timeouts != [7.5] and self.port == 9443:
            raise AssertionError(
                "Read timeout must be applied before response headers are read"
            )
        if not self.__class__.responses:
            raise AssertionError("No fake response configured")
        return self.__class__.responses.pop(0)

    def close(self) -> None:
        self.closed = True


class HttpTransportTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeHttpsConnection.instances = []
        _FakeHttpsConnection.responses = []

    @staticmethod
    def target(base_url: str, **kwargs: object) -> TargetConfig:
        return TargetConfig(base_url=base_url, model_name="demo-model", **kwargs)

    def test_get_uses_base_path_prefix_and_never_sends_a_body(self) -> None:
        with LocalKServeFixture(
            {("GET", "/gateway/v2"): FixtureResponse(body={"ok": True})}
        ) as server:
            target = self.target(f"{server.base_url}/gateway")
            response = HttpTransport(target).get("/v2")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.body, b'{"ok":true}')
            self.assertEqual(len(server.requests), 1)
            self.assertEqual(server.requests[0].method, "GET")
            self.assertEqual(server.requests[0].path, "/gateway/v2")
            self.assertEqual(server.requests[0].body, b"")

    def test_post_json_sends_one_bounded_request_with_json_content_type(self) -> None:
        payload = {"id": "case-1", "inputs": []}
        with LocalKServeFixture(
            {
                ("POST", "/v2/models/demo-model/infer"): FixtureResponse(
                    body={"ok": True}
                )
            }
        ) as server:
            target = self.target(server.base_url)
            result = HttpTransport(target).post_json(
                "/v2/models/demo-model/infer", payload
            )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(server.requests), 1)
        request = server.requests[0]
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.headers["content-type"], "application/json")
        self.assertEqual(request.body, b'{"id":"case-1","inputs":[]}')

    def test_post_json_rejects_oversized_body_before_network(self) -> None:
        with LocalKServeFixture({}) as server:
            target = self.target(server.base_url, max_request_bytes=8)
            with self.assertRaisesRegex(ConfigurationError, "request-byte limit"):
                HttpTransport(target).post_json("/infer", {"payload": "too large"})
            self.assertEqual(server.requests, ())

    def test_post_redirect_is_returned_once_and_never_followed(self) -> None:
        with LocalKServeFixture(
            {
                ("POST", "/infer"): FixtureResponse(
                    status=307, headers={"Location": "/other"}
                ),
                ("POST", "/other"): FixtureResponse(body={"unexpected": True}),
            }
        ) as server:
            response = HttpTransport(self.target(server.base_url)).post_json(
                "/infer", {"inputs": []}
            )
        self.assertEqual(response.status_code, 307)
        self.assertEqual([item.path for item in server.requests], ["/infer"])

    def test_same_origin_redirect_is_followed(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/start"): FixtureResponse(
                    status=307, headers={"Location": "/finish"}
                ),
                ("GET", "/finish"): FixtureResponse(body={"ok": True}),
            }
        ) as server:
            response = HttpTransport(self.target(server.base_url)).get("/start")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                [item.path for item in server.requests], ["/start", "/finish"]
            )

    def test_cross_origin_redirect_is_rejected_before_following(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/start"): FixtureResponse(
                    status=302, headers={"Location": "https://evil.example/steal"}
                )
            }
        ) as server:
            transport = HttpTransport(self.target(server.base_url))
            with self.assertRaisesRegex(ProtocolError, "Cross-origin"):
                transport.get("/start")
            self.assertEqual(len(server.requests), 1)

    def test_redirect_without_location_and_redirect_loop_are_rejected(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/no-location"): FixtureResponse(status=302),
                ("GET", "/loop"): FixtureResponse(
                    status=302, headers={"Location": "/loop"}
                ),
            }
        ) as server:
            transport = HttpTransport(self.target(server.base_url))
            with self.assertRaisesRegex(ProtocolError, "missing Location"):
                transport.get("/no-location")
            with self.assertRaisesRegex(ProtocolError, "loop"):
                transport.get("/loop")

    def test_path_traversal_and_invalid_paths_are_rejected_before_network(self) -> None:
        with LocalKServeFixture({}) as server:
            transport = HttpTransport(self.target(server.base_url))
            for path in (
                "../v2",
                "/%2e%2e/v2",
                "/%252e%252e/v2",
                "/v2?x=1",
                "//evil.example",
            ):
                with self.subTest(path=path), self.assertRaises(ConfigurationError):
                    transport.get(path)
            self.assertEqual(server.requests, ())

    def test_content_length_response_limit_is_enforced_before_read(self) -> None:
        with LocalKServeFixture(
            {("GET", "/large"): FixtureResponse(body=b"0123456789")}
        ) as server:
            target = self.target(server.base_url, max_response_bytes=8)
            with self.assertRaisesRegex(TransportError, "response-byte limit"):
                HttpTransport(target).get("/large")

    def test_streamed_response_limit_is_enforced_without_content_length(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/large"): FixtureResponse(
                    body=b"0123456789", omit_content_length=True
                )
            }
        ) as server:
            target = self.target(server.base_url, max_response_bytes=8)
            with self.assertRaisesRegex(TransportError, "response-byte limit"):
                HttpTransport(target).get("/large")

    def test_read_timeout_is_enforced(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/slow"): FixtureResponse(
                    body={"ready": True}, delay_seconds=0.15
                )
            }
        ) as server:
            target = self.target(server.base_url, read_timeout_seconds=0.03)
            with self.assertRaisesRegex(TransportError, "timeout"):
                HttpTransport(target).get("/slow")

    def test_compressed_response_is_rejected(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/compressed"): FixtureResponse(
                    body=b"compressed", headers={"Content-Encoding": "gzip"}
                )
            }
        ) as server:
            with self.assertRaisesRegex(ProtocolError, "Compressed"):
                HttpTransport(self.target(server.base_url)).get("/compressed")

    def test_rejects_non_decimal_content_length(self) -> None:
        _FakeHttpsConnection.responses = [
            _FakeResponse(status=200, headers=[("Content-Length", "+2")], body=b"{}")
        ]
        with patch("http.client.HTTPSConnection", _FakeHttpsConnection):
            with self.assertRaisesRegex(ProtocolError, "invalid Content-Length"):
                HttpTransport(self.target("https://example.invalid")).get("/v2")

    def test_rejects_ambiguous_transfer_framing(self) -> None:
        _FakeHttpsConnection.responses = [
            _FakeResponse(
                status=200,
                headers=[("Content-Length", "2"), ("Transfer-Encoding", "chunked")],
                body=b"{}",
            )
        ]
        with patch("http.client.HTTPSConnection", _FakeHttpsConnection):
            with self.assertRaisesRegex(ProtocolError, "ambiguous"):
                HttpTransport(self.target("https://example.invalid")).get("/v2")

    def test_truncated_content_length_response_is_rejected(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/truncated"): FixtureResponse(
                    body=b"{}", declared_content_length="100"
                )
            }
        ) as server:
            with self.assertRaisesRegex(ProtocolError, "does not match Content-Length"):
                HttpTransport(self.target(server.base_url)).get("/truncated")

    def test_conflicting_content_length_headers_are_rejected(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/headers"): FixtureResponse(
                    body=b"{}", headers={"Content-Length": "99"}
                )
            }
        ) as server:
            with self.assertRaisesRegex(ProtocolError, "conflicting Content-Length"):
                HttpTransport(self.target(server.base_url)).get("/headers")

    def test_https_uses_verified_tls_and_distinct_connect_and_read_timeouts(
        self,
    ) -> None:
        _FakeHttpsConnection.responses = [_FakeResponse()]
        target = self.target(
            "https://example.invalid:9443/root",
            ca_bundle="/tmp/custom-ca.pem",
            connect_timeout_seconds=2.5,
            read_timeout_seconds=7.5,
        )
        ssl_context = ssl.create_default_context()
        with (
            patch("http.client.HTTPSConnection", _FakeHttpsConnection),
            patch(
                "ssl.create_default_context", return_value=ssl_context
            ) as create_context,
        ):
            response = HttpTransport(target).get("/v2")
        self.assertEqual(response.status_code, 200)
        create_context.assert_called_once_with(cafile="/tmp/custom-ca.pem")
        connection = _FakeHttpsConnection.instances[0]
        self.assertEqual(connection.timeout, 2.5)
        self.assertEqual(connection.sock.timeouts, [7.5])
        self.assertTrue(connection.context.check_hostname)
        self.assertEqual(connection.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(connection.requests[0][0], "GET")
        self.assertEqual(connection.requests[0][1], "/root/v2")

    def test_authorization_value_is_attached_but_never_reflected(self) -> None:
        _FakeHttpsConnection.responses = [_FakeResponse()]
        secret = "Bearer very-secret-value"
        target = self.target("https://example.invalid", auth_env="INFERSEAL_AUTH")
        with patch("http.client.HTTPSConnection", _FakeHttpsConnection):
            HttpTransport(target, environ={"INFERSEAL_AUTH": secret}).get("/v2")
        headers = _FakeHttpsConnection.instances[0].requests[0][2]
        self.assertEqual(headers["Authorization"], secret)
        self.assertNotIn(
            secret, repr(HttpTransport(target, environ={"INFERSEAL_AUTH": secret}))
        )

    def test_missing_and_invalid_authorization_values_are_rejected_before_network(
        self,
    ) -> None:
        target = self.target("https://example.invalid", auth_env="INFERSEAL_AUTH")
        for environment in (
            {},
            {"INFERSEAL_AUTH": "Bearer bad\r\nInjected: yes"},
            {"INFERSEAL_AUTH": "Bearer café"},
            {"INFERSEAL_AUTH": 123},  # type: ignore[dict-item]
        ):
            with (
                self.subTest(environment=environment),
                self.assertRaises(ConfigurationError),
            ):
                HttpTransport(target, environ=environment).get("/v2")
        self.assertEqual(_FakeHttpsConnection.instances, [])

    def test_authorization_length_and_outer_whitespace_are_rejected(self) -> None:
        target = self.target("https://example.invalid", auth_env="INFERSEAL_AUTH")
        for value in (" " + "a" * 10, "a" * 8193, "a" + "\t"):
            with (
                self.subTest(value_length=len(value)),
                self.assertRaises(ConfigurationError),
            ):
                HttpTransport(target, environ={"INFERSEAL_AUTH": value}).get("/v2")
        self.assertEqual(_FakeHttpsConnection.instances, [])

    def test_cross_origin_redirect_never_receives_authorization(self) -> None:
        _FakeHttpsConnection.responses = [
            _FakeResponse(
                status=302,
                headers=[("Location", "https://attacker.invalid/collect")],
            )
        ]
        target = self.target("https://example.invalid", auth_env="INFERSEAL_AUTH")
        with patch("http.client.HTTPSConnection", _FakeHttpsConnection):
            with self.assertRaisesRegex(ProtocolError, "Cross-origin"):
                HttpTransport(target, environ={"INFERSEAL_AUTH": "Bearer secret"}).get(
                    "/v2"
                )
        self.assertEqual(len(_FakeHttpsConnection.instances), 1)
        self.assertEqual(
            _FakeHttpsConnection.instances[0].requests[0][2]["Authorization"],
            "Bearer secret",
        )

    def test_same_origin_redirect_retains_authorization(self) -> None:
        _FakeHttpsConnection.responses = [
            _FakeResponse(status=307, headers=[("Location", "/next")]),
            _FakeResponse(),
        ]
        target = self.target("https://example.invalid", auth_env="INFERSEAL_AUTH")
        with patch("http.client.HTTPSConnection", _FakeHttpsConnection):
            response = HttpTransport(
                target, environ={"INFERSEAL_AUTH": "Bearer secret"}
            ).get("/start")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(_FakeHttpsConnection.instances), 2)
        for instance in _FakeHttpsConnection.instances:
            self.assertEqual(instance.requests[0][2]["Authorization"], "Bearer secret")

    def test_redirect_limit_is_three(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/0"): FixtureResponse(status=302, headers={"Location": "/1"}),
                ("GET", "/1"): FixtureResponse(status=302, headers={"Location": "/2"}),
                ("GET", "/2"): FixtureResponse(status=302, headers={"Location": "/3"}),
                ("GET", "/3"): FixtureResponse(status=302, headers={"Location": "/4"}),
                ("GET", "/4"): FixtureResponse(body={"ok": True}),
            }
        ) as server:
            with self.assertRaisesRegex(ProtocolError, "maximum of three"):
                HttpTransport(self.target(server.base_url)).get("/0")
            self.assertEqual(len(server.requests), 4)

    def test_rejects_more_than_three_redirects_in_configuration(self) -> None:
        with self.assertRaises(ConfigurationError):
            HttpTransport(self.target("http://127.0.0.1"), max_redirects=4)


if __name__ == "__main__":
    unittest.main()
