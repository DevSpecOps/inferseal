"""Tests for the standard-library-only release validation helpers."""

from __future__ import annotations

import io
import os
import subprocess
import sys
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
requires-python = ">=3.11,<3.16"
dependencies = []
classifiers = [
  "Development Status :: 5 - Production/Stable",
  "Programming Language :: Python :: 3",
  "Programming Language :: Python :: 3 :: Only",
  "Programming Language :: Python :: Implementation :: CPython",
  "Programming Language :: Python :: 3.11",
  "Programming Language :: Python :: 3.12",
  "Programming Language :: Python :: 3.13",
  "Programming Language :: Python :: 3.14",
  "Programming Language :: Python :: 3.15",
]

[project.optional-dependencies]
grpc = ["grpcio==1.86.1", "protobuf==7.37.1", "typing-extensions==4.16.0"]
signing = ["cryptography==51.0.1"]
"""


def wheel_metadata(*, requires_dist: str | None = None) -> str:
    lines = [
        "Metadata-Version: 2.4",
        "Name: inferseal",
        "Version: 1.2.3",
        "Requires-Python: >=3.11,<3.16",
        "Classifier: Development Status :: 5 - Production/Stable",
        "Classifier: Programming Language :: Python :: 3",
        "Classifier: Programming Language :: Python :: 3 :: Only",
        "Classifier: Programming Language :: Python :: Implementation :: CPython",
        "Classifier: Programming Language :: Python :: 3.11",
        "Classifier: Programming Language :: Python :: 3.12",
        "Classifier: Programming Language :: Python :: 3.13",
        "Classifier: Programming Language :: Python :: 3.14",
        "Classifier: Programming Language :: Python :: 3.15",
    ]
    lines.extend(
        [
            'Requires-Dist: grpcio==1.86.1; extra == "grpc"',
            'Requires-Dist: protobuf==7.37.1; extra == "grpc"',
            'Requires-Dist: typing-extensions==4.16.0; extra == "grpc"',
            'Requires-Dist: cryptography==51.0.1; extra == "signing"',
        ]
    )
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

    def test_rejects_untested_python_trove_classifier(self) -> None:
        project = VALID_PROJECT.replace(
            '"Programming Language :: Python :: 3.15",',
            '"Programming Language :: Python :: 3.15",\n  "Programming Language :: Python :: 3.16",',
        )
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.0.0")
        self.assertTrue(
            any("Python Trove classifiers" in error for error in errors), errors
        )

    def test_rejects_non_stable_development_status_for_major_release(self) -> None:
        project = VALID_PROJECT.replace(
            "Development Status :: 5 - Production/Stable",
            "Development Status :: 4 - Beta",
        )
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.0.0")
        self.assertTrue(any("Development Status" in error for error in errors), errors)

    def test_rejects_unbounded_python_range_outside_tested_matrix(self) -> None:
        project = VALID_PROJECT.replace(
            'requires-python = ">=3.11,<3.16"',
            'requires-python = ">=3.11"',
        )
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(
            any("requires-python must be '>=3.11,<3.16'" in error for error in errors),
            errors,
        )

    def test_classifies_exact_first_public_major_and_fifth_patch_tags(self) -> None:
        cases = {
            "v0.5.0": "first-public",
            "v1.0.0": "major",
            "v2.0.0": "major",
            "v1.0.5": "patch-milestone",
            "v1.2.10": "patch-milestone",
            "v3.7.25": "patch-milestone",
            "v0.1.5": None,
            "v0.4.5": None,
            "v0.5.1": None,
            "v0.5.5": None,
            "v0.6.5": None,
            "v1.2.3": None,
            "v1.2.0": None,
            "v2.1.0": None,
            "v1.0.4": None,
            "v1.0.5rc1": None,
            "v01.0.5": None,
            "v1.0.05": None,
        }
        for tag, expected in cases.items():
            with self.subTest(tag=tag):
                self.assertEqual(
                    validate_release_metadata.classify_release_tag(tag), expected
                )

    def test_accepts_exact_first_public_release_when_required(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "0.5.0"')
        project = project.replace(
            "Development Status :: 5 - Production/Stable",
            "Development Status :: 4 - Beta",
        )
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "0.5.0"\n')
        self.assertEqual(
            validate_release_metadata.validate(
                Path("pyproject.toml"),
                "v0.5.0",
                require_publishable_release=True,
            ),
            [],
        )

    def test_accepts_stable_major_release_when_required(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "2.0.0"')
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "2.0.0"\n')
        self.assertEqual(
            validate_release_metadata.validate(
                Path("pyproject.toml"),
                "v2.0.0",
                require_publishable_release=True,
            ),
            [],
        )

    def test_accepts_fifth_patch_milestone_when_required(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "1.2.10"')
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "1.2.10"\n')
        self.assertEqual(
            validate_release_metadata.validate(
                Path("pyproject.toml"),
                "v1.2.10",
                require_publishable_release=True,
            ),
            [],
        )

    def test_rejects_non_milestone_and_prerelease_versions_for_publication(
        self,
    ) -> None:
        versions = (
            "1.2.3",
            "1.0.1",
            "1.0.4",
            "1.2.0",
            "0.0.0",
            "0.1.5",
            "0.4.5",
            "0.5.1",
            "0.5.5",
            "0.6.5",
            "2.0.0rc1",
        )
        for version in versions:
            with self.subTest(version=version):
                project = VALID_PROJECT.replace("1.2.3", version)
                Path("pyproject.toml").write_text(project, encoding="utf-8")
                Path("src/inferseal/__init__.py").write_text(
                    f'__version__ = "{version}"\n', encoding="utf-8"
                )
                errors = validate_release_metadata.validate(
                    Path("pyproject.toml"),
                    f"v{version}",
                    require_publishable_release=True,
                )
                self.assertTrue(errors)
                self.assertTrue(
                    any(
                        "fifth-patch milestone" in error
                        or "stable semantic version" in error
                        for error in errors
                    )
                )

    def test_github_output_contains_first_public_release_channel(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "0.5.0"')
        project = project.replace(
            "Development Status :: 5 - Production/Stable",
            "Development Status :: 4 - Beta",
        )
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "0.5.0"\n')
        output = Path("github-output.txt")
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "validate_release_metadata.py"),
                "--project-file",
                "pyproject.toml",
                "--release-tag",
                "v0.5.0",
                "--require-publishable-release",
                "--github-output",
                str(output),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("release-channel=first-public", completed.stdout)
        self.assertEqual(
            output.read_text(encoding="utf-8"), "release_channel=first-public\n"
        )

    def test_github_output_contains_classified_release_channel(self) -> None:
        project = VALID_PROJECT.replace('version = "1.2.3"', 'version = "1.0.5"')
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        Path("src/inferseal/__init__.py").write_text('__version__ = "1.0.5"\n')
        output = Path("github-output.txt")
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "validate_release_metadata.py"),
                "--project-file",
                "pyproject.toml",
                "--release-tag",
                "v1.0.5",
                "--require-publishable-release",
                "--github-output",
                str(output),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            output.read_text(encoding="utf-8"), "release_channel=patch-milestone\n"
        )

    def test_rejects_tag_version_mismatch(self) -> None:
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.4")
        self.assertTrue(any("does not match release tag" in error for error in errors))

    def test_rejects_invalid_optional_grpc_dependency_set(self) -> None:
        project = VALID_PROJECT.replace("protobuf==7.37.1", "protobuf>=7.0")
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(
            any("reviewed opt-in grpc and signing extras" in error for error in errors),
            errors,
        )

    def test_rejects_invalid_optional_signing_dependency_pin(self) -> None:
        project = VALID_PROJECT.replace("cryptography==51.0.1", "cryptography>=50")
        Path("pyproject.toml").write_text(project, encoding="utf-8")
        errors = validate_release_metadata.validate(Path("pyproject.toml"), "v1.2.3")
        self.assertTrue(any("reviewed opt-in" in error for error in errors), errors)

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

    def make_wheel(
        self, *, requires_dist: str | None = None, metadata: str | None = None
    ) -> Path:
        wheel = self.root / "inferseal-1.2.3-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("inferseal/__init__.py", "__version__ = '1.2.3'\n")
            archive.writestr(
                "inferseal-1.2.3.dist-info/METADATA",
                metadata
                if metadata is not None
                else wheel_metadata(requires_dist=requires_dist),
            )
            archive.writestr(
                "inferseal-1.2.3.dist-info/WHEEL",
                "Wheel-Version: 1.0\nGenerator: tests\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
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

    def test_accepts_wheel_with_only_explicitly_optional_grpc_dependencies(
        self,
    ) -> None:
        errors = validate_distributions.validate_wheel(self.make_wheel(), "1.2.3")
        self.assertEqual(errors, [])

    def test_accepts_equivalent_requires_python_specifier_order(self) -> None:
        metadata = wheel_metadata().replace(
            "Requires-Python: >=3.11,<3.16",
            "Requires-Python: <3.16,>=3.11",
        )
        self.assertEqual(
            validate_distributions.validate_wheel(
                self.make_wheel(metadata=metadata), "1.2.3"
            ),
            [],
        )

    def test_rejects_wheel_with_unbounded_or_unsupported_requires_python(self) -> None:
        metadata = wheel_metadata().replace(
            "Requires-Python: >=3.11,<3.16", "Requires-Python: >=3.11"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inferseal.whl"
            path = self.make_wheel(metadata=metadata)
            errors = validate_distributions.validate_wheel(path, "1.2.3")
            self.assertTrue(any("Requires-Python" in error for error in errors), errors)

    def test_rejects_wheel_with_uncovered_python_classifier(self) -> None:
        metadata = wheel_metadata().replace(
            "Classifier: Programming Language :: Python :: 3.15\n",
            "Classifier: Programming Language :: Python :: 3.15\nClassifier: Programming Language :: Python :: 3.16\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inferseal.whl"
            path = self.make_wheel(metadata=metadata)
            errors = validate_distributions.validate_wheel(path, "1.2.3")
            self.assertTrue(
                any("Trove classifiers" in error for error in errors), errors
            )

    def test_rejects_wheel_with_runtime_dependency(self) -> None:
        errors = validate_distributions.validate_wheel(
            self.make_wheel(requires_dist="numpy>=2"), "1.2.3"
        )
        self.assertTrue(
            any(
                "Requires-Dist must contain only the exact approved optional extras"
                in error
                for error in errors
            )
        )

    def test_accepts_sdist_without_runtime_dependencies(self) -> None:
        errors = validate_distributions.validate_sdist(self.make_sdist(), "1.2.3")
        self.assertEqual(errors, [])

    def test_rejects_sdist_with_runtime_dependency(self) -> None:
        errors = validate_distributions.validate_sdist(
            self.make_sdist(requires_dist="requests"), "1.2.3"
        )
        self.assertTrue(
            any(
                "Requires-Dist must contain only the exact approved optional extras"
                in error
                for error in errors
            )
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
