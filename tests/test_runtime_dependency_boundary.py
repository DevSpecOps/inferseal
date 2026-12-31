"""Static guard that production imports stay within the standard library."""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "inferseal"


class RuntimeDependencyBoundaryTests(unittest.TestCase):
    def test_production_imports_are_stdlib_or_inferseal(self) -> None:
        allowed = set(sys.stdlib_module_names) | {"inferseal"}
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
                for module in imported:
                    if module not in allowed:
                        violations.append(f"{path.relative_to(ROOT)} imports {module}")
        self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
