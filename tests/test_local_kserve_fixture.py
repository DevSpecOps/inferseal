"""Tests proving the local HTTP fixture server is deterministic and isolated."""

from __future__ import annotations

import json
import unittest
from urllib.request import Request, urlopen

from tests.helpers.kserve_server import FixtureResponse, LocalKServeFixture


class LocalKServeFixtureTests(unittest.TestCase):
    def test_records_get_and_post_without_external_network(self) -> None:
        with LocalKServeFixture(
            {
                ("GET", "/v2/health/ready"): FixtureResponse(body={"ready": True}),
                ("POST", "/v2/models/demo/infer"): FixtureResponse(
                    body={"model_name": "demo"}
                ),
            }
        ) as server:
            with urlopen(f"{server.base_url}/v2/health/ready", timeout=2) as response:
                self.assertEqual(json.loads(response.read()), {"ready": True})
            request = Request(
                f"{server.base_url}/v2/models/demo/infer",
                data=b'{"inputs":[]}',
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=2) as response:
                self.assertEqual(json.loads(response.read()), {"model_name": "demo"})
            self.assertEqual(
                [(item.method, item.path) for item in server.requests],
                [("GET", "/v2/health/ready"), ("POST", "/v2/models/demo/infer")],
            )
            self.assertEqual(server.requests[1].body, b'{"inputs":[]}')


if __name__ == "__main__":
    unittest.main()
