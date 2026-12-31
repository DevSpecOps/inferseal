"""Tests for the standard-library-only release validation helpers."""

from __future__ import annotations

import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import validate_distributions, validate_release_metadata

ROOT = Path(__file__).resolve().parents[1]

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

    def test_accepts_stable_major_release_when_required(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "2.0.0"')
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "2.0.0"\n')
        self.assertEqual(
            validate_release_metadata.validate(
                Path("pyproject.toml"), "v2.0.0", require_major_release=True
            ),
            [],
        )

    def test_rejects_intermediate_versions_for_pypi_publication(self) -> None:
        for version in ("1.2.3", "1.0.1", "0.0.0", "2.0.0rc1"):
            with self.subTest(version=version):
                project = VALID_PROJECT.replace("1.2.3", version)
                Path("pyproject.toml").write_text(project, encoding="utf-8")
                errors = validate_release_metadata.validate(
                    Path("pyproject.toml"), f"v{version}", require_major_release=True
                )
                self.assertTrue(
                    any(
                        "restricted to stable major release" in error
                        for error in errors
                    )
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

    def test_rejects_package_source_version_mismatch(self) -> None:
        Path("src/inferseal/__init__.py").write_text('__version__ = "9.9.9"\n')
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(any("Package __version__" in error for error in errors))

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

    def test_accepts_backend_egg_info_copy_of_pkg_info(self) -> None:
        sdist = self.root / "inferseal-1.2.3.tar.gz"
        data = wheel_metadata().encode("utf-8")
        with tarfile.open(sdist, "w:gz") as archive:
            for member_name in (
                "inferseal-1.2.3/PKG-INFO",
                "inferseal-1.2.3/src/inferseal.egg-info/PKG-INFO",
            ):
                info = tarfile.TarInfo(member_name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        errors = validate_distributions.validate_sdist(sdist, "1.2.3")
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
