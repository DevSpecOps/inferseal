"""Deterministic, local-only HTTP fixture server for protocol tests."""

from __future__ import annotations

import json
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass(frozen=True, slots=True)
class FixtureResponse:
    status: int = 200
    body: bytes | dict[str, object] | None = None
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RecordedRequest:
    method: str
    path: str
    body: bytes


class LocalKServeFixture:
    """Serve configured responses on an ephemeral 127.0.0.1 port.

    This helper is test-only. It never binds to a public interface and records
    request bodies only in the isolated test process.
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
        return f"http://{host}:{port}"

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
                with lock:
                    records.append(RecordedRequest(self.command, self.path, body))
                response = routes.get((self.command, self.path))
                if response is None:
                    response = FixtureResponse(
                        status=404, body={"error": "fixture route not found"}
                    )
                if isinstance(response.body, bytes):
                    payload = response.body
                elif response.body is None:
                    payload = b""
                else:
                    payload = json.dumps(response.body, separators=(",", ":")).encode(
                        "utf-8"
                    )
                self.send_response(response.status)
                self.send_header("Content-Length", str(len(payload)))
                if response.body is not None and not isinstance(response.body, bytes):
                    self.send_header("Content-Type", "application/json")
                for name, value in response.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                if payload:
                    self.wfile.write(payload)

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
