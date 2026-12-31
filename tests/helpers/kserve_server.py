"""Deterministic, local-only HTTP fixture server for protocol tests."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class FixtureResponse:
    status: int = 200
    body: (
        bytes
        | dict[str, object]
        | Callable[[RecordedRequest], dict[str, object]]
        | None
    ) = None
    headers: Mapping[str, str] = field(default_factory=dict)
    delay_seconds: float = 0.0
    omit_content_length: bool = False
    declared_content_length: str | None = None


@dataclass(frozen=True, slots=True)
class RecordedRequest:
    method: str
    path: str
    body: bytes
    headers: Mapping[str, str]


class LocalKServeFixture:
    """Serve configured responses on an ephemeral 127.0.0.1 port.

    This helper is test-only. It never binds to a public interface and records
    request headers/bodies only inside the isolated test process.
    """

    def __init__(self, routes: Mapping[tuple[str, str], FixtureResponse]) -> None:
        self._routes = dict(routes)
        self._requests: list[RecordedRequest] = []
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("Fixture server has not been started")
        host, port = self._server.server_address[:2]
        host_text = host.decode("ascii") if isinstance(host, bytes) else str(host)
        return f"http://{host_text}:{port}"

    @property
    def requests(self) -> tuple[RecordedRequest, ...]:
        with self._lock:
            return tuple(self._requests)

    def __enter__(self) -> LocalKServeFixture:
        routes = self._routes
        records = self._requests
        lock = self._lock

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                self._dispatch(b"")

            def do_POST(self) -> None:
                raw_length = self.headers.get("Content-Length", "0")
                try:
                    length = int(raw_length)
                except ValueError:
                    self.send_error(400)
                    return
                if length < 0 or length > 1_048_576:
                    self.send_error(413)
                    return
                body = self.rfile.read(length)
                if len(body) != length:
                    self.send_error(400)
                    return
                self._dispatch(body)

            def _dispatch(self, body: bytes) -> None:
                request_headers = MappingProxyType(
                    {name.lower(): value for name, value in self.headers.items()}
                )
                recorded_request = RecordedRequest(
                    self.command, self.path, body, request_headers
                )
                with lock:
                    records.append(recorded_request)
                response = routes.get((self.command, self.path))
                if response is None:
                    response = FixtureResponse(
                        status=404, body={"error": "fixture route not found"}
                    )
                if response.delay_seconds > 0:
                    time.sleep(response.delay_seconds)
                response_body = (
                    response.body(recorded_request)
                    if callable(response.body)
                    else response.body
                )
                if isinstance(response_body, bytes):
                    payload = response_body
                elif response_body is None:
                    payload = b""
                else:
                    payload = json.dumps(response_body, separators=(",", ":")).encode(
                        "utf-8"
                    )
                self.send_response(response.status)
                if response.omit_content_length:
                    self.send_header("Connection", "close")
                    self.close_connection = True
                else:
                    self.send_header(
                        "Content-Length",
                        response.declared_content_length or str(len(payload)),
                    )
                if response_body is not None and not isinstance(response_body, bytes):
                    self.send_header("Content-Type", "application/json")
                for name, value in response.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                if payload:
                    try:
                        self.wfile.write(payload)
                    except (BrokenPipeError, ConnectionResetError):
                        return

            def log_message(self, _format: str, *_args: object) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._server = None
        self._thread = None
