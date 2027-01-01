"""Static guard that production imports stay within the standard library."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "inferseal"


class RuntimeDependencyBoundaryTests(unittest.TestCase):
    def test_production_imports_are_stdlib_or_inferseal(self) -> None:
        allowed = set(sys.stdlib_module_names) | {"inferseal"}
        optional_import_owners = {
            "grpc": {
                Path("protocols/kserve_v2_grpc.py"),
                Path("protocols/_generated/open_inference_grpc_pb2_grpc.py"),
            },
            "google": {Path("protocols/_generated/open_inference_grpc_pb2.py")},
            "cryptography": {Path("evidence/signatures.py")},
        }
        violations: list[str] = []
        for path in PACKAGE.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                imported: list[str] = []
                if isinstance(node, ast.Import):
                    imported.extend(
                        alias.name.split(".", maxsplit=1)[0] for alias in node.names
                    )
                elif (
                    isinstance(node, ast.ImportFrom) and node.level == 0 and node.module
                ):
                    imported.append(node.module.split(".", maxsplit=1)[0])
                relative = path.relative_to(PACKAGE)
                for module in imported:
                    if (
                        module not in allowed
                        and relative not in optional_import_owners.get(module, set())
                    ):
                        violations.append(f"{path.relative_to(ROOT)} imports {module}")
        self.assertEqual(violations, [])

    def test_base_import_and_rest_factory_do_not_load_optional_grpc_modules(
        self,
    ) -> None:
        code = (
            "import sys; import inferseal; "
            "from inferseal.public_api import sign_evidence_artifact, verify_evidence_signature; "
            "from inferseal.configuration.target import TargetConfig; "
            "from inferseal.protocols.client import create_inference_client; "
            "target=TargetConfig(base_url='http://127.0.0.1:9000', model_name='m'); "
            "create_inference_client(target); "
            "assert 'grpc' not in sys.modules; "
            "assert 'google.protobuf' not in sys.modules; "
            "assert 'cryptography' not in sys.modules"
        )
        completed = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
