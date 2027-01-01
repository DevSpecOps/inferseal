"""Direct, bounded HTTP(S) transport for InferSeal.

GET metadata requests may follow bounded same-origin redirects. JSON inference
POSTs are sent once and never follow redirects or retry. The transport does not
inherit ambient proxy settings or log request headers/bodies; credentials stay
bound to the configured HTTPS origin.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import os
import re
import ssl
import time
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from urllib.parse import SplitResult, unquote, urljoin, urlsplit, urlunsplit

from inferseal import __version__
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import ConfigurationError, ProtocolError, TransportError

_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_MAX_AUTHORIZATION_BYTES = 8192
_READ_CHUNK_BYTES = 64 * 1024


def _reject_duplicate_json_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_non_finite_json(value: str) -> object:
    raise ValueError(f"non-finite JSON number is not permitted: {value}")


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """A bounded HTTP response without any request credentials."""

    status_code: int
    headers: Mapping[str, str]
    body: bytes
    elapsed_seconds: float
    url_path: str


class HttpTransport:
    """Make direct, bounded GET requests against one configured target origin."""

    def __init__(
        self,
        target: TargetConfig,
        *,
        environ: Mapping[str, str] | None = None,
        max_redirects: int = 3,
    ) -> None:
        if type(max_redirects) is not int or not 0 <= max_redirects <= 3:
            raise ConfigurationError("max_redirects must be an integer between 0 and 3")
        self._target = target
        self._environment = os.environ if environ is None else environ
        self._max_redirects = max_redirects
        self._base = urlsplit(target.base_url)
        self._base_origin = self._origin(self._base)

    @staticmethod
    def _origin(parsed: SplitResult) -> tuple[str, str, int]:
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname
        try:
            port = parsed.port
        except ValueError as exc:
            raise ProtocolError("HTTP URL contains an invalid port") from exc
        if not hostname:
            raise ProtocolError("HTTP URL does not contain a valid host")
        default_port = 443 if scheme == "https" else 80
        return scheme, hostname.lower(), default_port if port is None else port

    def _authorization_header(self) -> str | None:
        variable_name = self._target.auth_env
        if variable_name is None:
            return None
        value = self._environment.get(variable_name)
        if not isinstance(value, str) or not value:
            raise ConfigurationError(
                f"Authorization environment variable {variable_name!r} is not set"
            )
        try:
            encoded = value.encode("ascii", errors="strict")
        except UnicodeEncodeError as exc:
            raise ConfigurationError(
                "Authorization environment variable must contain printable ASCII only"
            ) from exc
        if len(encoded) > _MAX_AUTHORIZATION_BYTES:
            raise ConfigurationError(
                "Authorization environment value exceeds 8192 bytes"
            )
        if value != value.strip() or any(
            ord(char) < 32 or ord(char) > 126 for char in value
        ):
            raise ConfigurationError(
                "Authorization environment value contains invalid header characters"
            )
        return value

    def _request_url(self, path: str) -> str:
        if (
            not isinstance(path, str)
            or not path.startswith("/")
            or path.startswith("//")
            or "?" in path
            or "#" in path
            or "\\" in path
            or any(ord(char) < 33 or ord(char) == 127 for char in path)
        ):
            raise ConfigurationError(
                "HTTP request path must be an absolute path without query or fragment"
            )
        decoded_path = path
        for _ in range(16):
            next_path = unquote(decoded_path)
            if next_path == decoded_path:
                break
            decoded_path = next_path
        if unquote(decoded_path) != decoded_path or "\\" in decoded_path:
            raise ConfigurationError("HTTP request path contains unsafe encoding")
        if any(ord(char) < 32 or ord(char) == 127 for char in decoded_path):
            raise ConfigurationError(
                "HTTP request path contains encoded control characters"
            )
        if any(segment in {".", ".."} for segment in decoded_path.split("/")):
            raise ConfigurationError("HTTP request path contains a dot segment")
        prefix = self._base.path.rstrip("/")
        combined_path = f"{prefix}{path}"
        return urlunsplit((self._base.scheme, self._base.netloc, combined_path, "", ""))

    def get(self, path: str) -> HttpResponse:
        """GET one absolute API path; only same-origin redirects are followed."""
        current_url = self._request_url(path)
        authorization = self._authorization_header()
        visited: set[str] = set()
        started = time.monotonic()

        for redirect_number in range(self._max_redirects + 1):
            if current_url in visited:
                raise ProtocolError("HTTP GET redirect loop detected")
            visited.add(current_url)
            response = self._request_once(current_url, authorization)
            if response.status_code not in _REDIRECT_STATUSES:
                return HttpResponse(
                    status_code=response.status_code,
                    headers=response.headers,
                    body=response.body,
                    elapsed_seconds=time.monotonic() - started,
                    url_path=response.url_path,
                )
            location = response.headers.get("location")
            if not location:
                raise ProtocolError("HTTP GET redirect response is missing Location")
            if redirect_number >= self._max_redirects:
                raise ProtocolError(
                    "HTTP GET exceeded the maximum of three same-origin redirects"
                )
            current_url = self._validate_redirect(current_url, location)

        raise ProtocolError("HTTP GET redirect processing did not terminate")

    def post_json(self, path: str, payload: object) -> HttpResponse:
        """POST one bounded JSON request exactly once; redirects are never followed."""
        request_url = self._request_url(path)
        try:
            body = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8", errors="strict")
        except (TypeError, ValueError, UnicodeEncodeError) as exc:
            raise ConfigurationError("Inference request is not strict JSON") from exc
        if len(body) > self._target.max_request_bytes:
            raise ConfigurationError(
                "Inference request exceeds the configured request-byte limit"
            )
        authorization = self._authorization_header()
        # A POST redirect may change method semantics or replay a live inference
        # request. Return the single response for protocol-level rejection.
        return self._request_once(
            request_url,
            authorization,
            method="POST",
            body=body,
            content_type="application/json",
        )

    def post_binary(
        self,
        path: str,
        json_header: bytes,
        binary_segments: tuple[bytes, ...],
    ) -> HttpResponse:
        """POST one bounded KServe Binary Tensor Data request exactly once."""
        if not isinstance(json_header, bytes) or not json_header:
            raise ConfigurationError(
                "Binary inference JSON header must be non-empty bytes"
            )
        if not isinstance(binary_segments, tuple) or any(
            not isinstance(segment, bytes) for segment in binary_segments
        ):
            raise ConfigurationError(
                "Binary inference segments must be a tuple of bytes"
            )
        try:
            header_value = json.loads(
                json_header.decode("utf-8", errors="strict"),
                object_pairs_hook=_reject_duplicate_json_keys,
                parse_constant=_reject_non_finite_json,
            )
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise ConfigurationError(
                "Binary inference header must be strict UTF-8 JSON"
            ) from exc
        if not isinstance(header_value, dict):
            raise ConfigurationError("Binary inference header must be a JSON object")
        total_size = len(json_header) + sum(len(segment) for segment in binary_segments)
        if total_size > self._target.max_request_bytes:
            raise ConfigurationError(
                "Binary inference request exceeds the configured request-byte limit"
            )
        body = json_header + b"".join(binary_segments)
        return self._request_once(
            self._request_url(path),
            self._authorization_header(),
            method="POST",
            body=body,
            content_type="application/octet-stream",
            accept="application/octet-stream, application/json",
            extra_headers={"Inference-Header-Content-Length": str(len(json_header))},
        )

    def _validate_redirect(self, current_url: str, location: str) -> str:
        try:
            candidate = urljoin(current_url, location)
            parsed = urlsplit(candidate)
        except ValueError as exc:
            raise ProtocolError("HTTP GET redirect target is malformed") from exc
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ProtocolError(
                "HTTP GET redirect target is not an absolute HTTP(S) URL"
            )
        if parsed.username is not None or parsed.password is not None:
            raise ProtocolError("HTTP GET redirect target must not contain credentials")
        if parsed.query or parsed.fragment or "?" in location or "#" in location:
            raise ProtocolError(
                "HTTP GET redirect target must not contain a query or fragment"
            )
        try:
            candidate_origin = self._origin(parsed)
        except (ValueError, ProtocolError) as exc:
            raise ProtocolError(
                "HTTP GET redirect target has an invalid origin"
            ) from exc
        if candidate_origin != self._base_origin:
            raise ProtocolError(
                "Cross-origin or scheme-changing HTTP GET redirect rejected"
            )
        decoded_path = parsed.path
        for _ in range(16):
            next_path = unquote(decoded_path)
            if next_path == decoded_path:
                break
            decoded_path = next_path
        if unquote(decoded_path) != decoded_path or "\\" in decoded_path:
            raise ProtocolError("HTTP GET redirect target contains an unsafe path")
        if any(ord(char) < 32 or ord(char) == 127 for char in decoded_path):
            raise ProtocolError(
                "HTTP GET redirect target contains encoded control characters"
            )
        if any(segment in {".", ".."} for segment in decoded_path.split("/")):
            raise ProtocolError("HTTP GET redirect target contains a dot segment")
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))

    def _request_once(
        self,
        url: str,
        authorization: str | None,
        *,
        method: str = "GET",
        body: bytes | None = None,
        content_type: str | None = None,
        accept: str = "application/json",
        extra_headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        parsed = urlsplit(url)
        try:
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise ProtocolError("HTTP request URL contains an invalid port") from exc
        if not hostname:
            raise ProtocolError("HTTP request URL does not contain a hostname")
        effective_port = port or (443 if parsed.scheme == "https" else 80)
        request_target = parsed.path or "/"
        if parsed.query:
            request_target = f"{request_target}?{parsed.query}"

        connection: http.client.HTTPConnection | None = None
        try:
            if parsed.scheme == "https":
                try:
                    context = ssl.create_default_context(cafile=self._target.ca_bundle)
                except (OSError, ssl.SSLError, ValueError) as exc:
                    raise ConfigurationError(
                        "Configured CA bundle could not be loaded"
                    ) from exc
                connection = http.client.HTTPSConnection(
                    hostname,
                    effective_port,
                    timeout=self._target.connect_timeout_seconds,
                    context=context,
                )
            elif parsed.scheme == "http" and self._is_literal_loopback(hostname):
                connection = http.client.HTTPConnection(
                    hostname,
                    effective_port,
                    timeout=self._target.connect_timeout_seconds,
                )
            else:
                raise ConfigurationError(
                    "HTTP transport permits cleartext only for literal loopback targets"
                )

            headers = {
                "Accept": accept,
                "Accept-Encoding": "identity",
                "Connection": "close",
                "User-Agent": f"InferSeal/{__version__}",
            }
            if content_type is not None:
                headers["Content-Type"] = content_type
            if extra_headers is not None:
                for name, value in extra_headers.items():
                    if name != "Inference-Header-Content-Length":
                        raise ConfigurationError(
                            "HTTP transport received an unsupported custom header"
                        )
                    if (
                        not isinstance(value, str)
                        or re.fullmatch(r"[0-9]{1,20}", value) is None
                    ):
                        raise ConfigurationError(
                            "HTTP binary framing header has an invalid value"
                        )
                    headers[name] = value
            if authorization is not None:
                if (
                    parsed.scheme != "https"
                    or self._origin(parsed) != self._base_origin
                ):
                    raise ProtocolError(
                        "Authorization may only be sent to its configured HTTPS origin"
                    )
                headers["Authorization"] = authorization

            started = time.monotonic()
            if body is None:
                connection.request(method, request_target, headers=headers)
            else:
                connection.request(method, request_target, body=body, headers=headers)
            if connection.sock is None:
                raise TransportError(
                    "HTTP connection closed before response headers were received"
                )
            # The connect timeout governs DNS/connect and request transmission.
            # Once the request is sent, response headers and body use the
            # separately configured read timeout.
            connection.sock.settimeout(self._target.read_timeout_seconds)
            response = connection.getresponse()
            header_pairs = response.getheaders()
            response_headers: dict[str, str] = {}
            for name, value in header_pairs:
                key = name.lower()
                if key in response_headers:
                    if key in {"content-length", "content-encoding", "location"}:
                        if response_headers[key].strip() != value.strip():
                            raise ProtocolError(
                                f"HTTP response contains conflicting {name} headers"
                            )
                    else:
                        response_headers[key] = f"{response_headers[key]}, {value}"
                else:
                    response_headers[key] = value.strip()

            content_length = response_headers.get("content-length")
            expected_content_length: int | None = None
            transfer_encoding = response_headers.get("transfer-encoding", "").lower()
            if transfer_encoding:
                if content_length is not None or transfer_encoding != "chunked":
                    raise ProtocolError(
                        "HTTP response uses ambiguous or unsupported transfer framing"
                    )
            content_encoding = response_headers.get(
                "content-encoding", "identity"
            ).lower()
            if content_encoding not in {"", "identity"}:
                raise ProtocolError("Compressed HTTP response bodies are not supported")
            if content_length is not None:
                if (
                    len(content_length) > 20
                    or re.fullmatch(r"[0-9]+", content_length) is None
                ):
                    raise ProtocolError("HTTP response has an invalid Content-Length")
                declared_length = int(content_length)
                expected_content_length = declared_length
                if declared_length > self._target.max_response_bytes:
                    raise TransportError(
                        "HTTP response exceeds the configured response-byte limit"
                    )

            body_parts: list[bytes] = []
            total_bytes = 0
            while True:
                remaining = self._target.max_response_bytes + 1 - total_bytes
                chunk = response.read(min(_READ_CHUNK_BYTES, remaining))
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > self._target.max_response_bytes:
                    raise TransportError(
                        "HTTP response exceeds the configured response-byte limit"
                    )
                body_parts.append(chunk)

            body = b"".join(body_parts)
            if (
                expected_content_length is not None
                and total_bytes != expected_content_length
            ):
                raise ProtocolError(
                    "HTTP response body length does not match Content-Length"
                )
            return HttpResponse(
                status_code=response.status,
                headers=MappingProxyType(response_headers),
                body=body,
                elapsed_seconds=time.monotonic() - started,
                url_path=parsed.path,
            )
        except (ConfigurationError, ProtocolError, TransportError):
            raise
        except TimeoutError as exc:
            raise TransportError(
                "HTTP request exceeded its configured connect/read timeout"
            ) from exc
        except ssl.SSLError as exc:
            raise TransportError(
                "HTTPS connection failed TLS certificate or handshake validation"
            ) from exc
        except (OSError, http.client.HTTPException, UnicodeError) as exc:
            raise TransportError(
                "HTTP connection or response processing failed"
            ) from exc
        finally:
            if connection is not None:
                try:
                    connection.close()
                except OSError:
                    # Do not let a close failure mask the actual request result.
                    pass

    @staticmethod
    def _is_literal_loopback(hostname: str) -> bool:
        if hostname.lower() == "localhost":
            return True
        try:
            return ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            return False
