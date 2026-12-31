"""Tests for the standard-library-only release validation helpers."""

from __future__ import annotations

import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from scripts import validate_distributions, validate_release_metadata

VALID_PROJECT = """\
[project]
name = "inferseal"
version = "1.2.3"
requires-python = ">=3.11"
dependencies = []
"""


def wheel_metadata(*, requires_dist: str | None = None) -> str:
    lines = [
        "Metadata-Version: 2.4",
        "Name: inferseal",
        "Version: 1.2.3",
    ]
    if requires_dist:
        lines.append(f"Requires-Dist: {requires_dist}")
    return "\n".join(lines) + "\n\n"


class ReleaseMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_cwd = Path.cwd()
        os.chdir(self.temp.name)
        Path("src/inferseal").mkdir(parents=True)
        Path("src/inferseal/__init__.py").write_text('__version__ = "1.2.3"\n')
        Path("pyproject.toml").write_text(VALID_PROJECT, encoding="utf-8")

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        self.temp.cleanup()

    def test_accepts_matching_zero_dependency_project(self) -> None:
        self.assertEqual(
            validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3"),
            [],
        )

    def test_rejects_tag_version_mismatch(self) -> None:
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.4")
        self.assertTrue(any("does not match release tag" in error for error in errors))

    def test_rejects_runtime_dependencies(self) -> None:
        Path("pyproject.toml").write_text(
            VALID_PROJECT.replace("dependencies = []", 'dependencies = ["numpy"]'),
            encoding="utf-8",
        )
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(any("zero runtime dependencies" in error for error in errors))

    def test_rejects_wrong_distribution_name(self) -> None:
        Path("pyproject.toml").write_text(
            VALID_PROJECT.replace('name = "inferseal"', 'name = "other-name"'),
            encoding="utf-8",
        )
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(any("project].name" in error for error in errors))

    def test_rejects_missing_package_source(self) -> None:
        Path("src/inferseal/__init__.py").unlink()
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(any("package file is missing" in error for error in errors))


class DistributionMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def make_wheel(self, *, requires_dist: str | None = None) -> Path:
        wheel = self.root / "inferseal-1.2.3-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("inferseal/__init__.py", "__version__ = '1.2.3'\n")
            archive.writestr(
                "inferseal-1.2.3.dist-info/METADATA",
                wheel_metadata(requires_dist=requires_dist),
            )
        return wheel

    def make_sdist(self, *, requires_dist: str | None = None) -> Path:
        sdist = self.root / "inferseal-1.2.3.tar.gz"
        data = wheel_metadata(requires_dist=requires_dist).encode("utf-8")
        with tarfile.open(sdist, "w:gz") as archive:
            info = tarfile.TarInfo("inferseal-1.2.3/PKG-INFO")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        return sdist

    def test_accepts_wheel_without_runtime_dependencies(self) -> None:
        errors = validate_distributions.validate_wheel(self.make_wheel(), "1.2.3")
        self.assertEqual(errors, [])

    def test_rejects_wheel_with_runtime_dependency(self) -> None:
        errors = validate_distributions.validate_wheel(
            self.make_wheel(requires_dist="numpy>=2"), "1.2.3"
        )
        self.assertTrue(
            any("runtime dependencies are forbidden" in error for error in errors)
        )

    def test_accepts_sdist_without_runtime_dependencies(self) -> None:
        errors = validate_distributions.validate_sdist(self.make_sdist(), "1.2.3")
        self.assertEqual(errors, [])

    def test_rejects_sdist_with_runtime_dependency(self) -> None:
        errors = validate_distributions.validate_sdist(
            self.make_sdist(requires_dist="requests"), "1.2.3"
        )
        self.assertTrue(
            any("runtime dependencies are forbidden" in error for error in errors)
        )


if __name__ == "__main__":
    unittest.main()
