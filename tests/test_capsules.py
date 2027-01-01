"""Deterministic capsule round-trip and malicious ZIP archive rejection tests."""

from __future__ import annotations

import json
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from inferseal.application.contract_lock import ContractLock, build_contract_lock
from inferseal.domain.errors import ConfigurationError, IntegrityError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorMetadata, TensorPayload
from inferseal.domain.test_cases import TestCase as GoldenTestCase
from inferseal.evidence.capsule import (
    ARCHIVE_MEMBERS,
    CAPSULE_EXTENSION,
    CONTRACT_MEMBER,
    MANIFEST_MEMBER,
    MAX_CAPSULE_ARCHIVE_BYTES,
    MAX_CAPSULE_MEMBER_BYTES,
    POLICY_MEMBER,
    SUITE_MEMBER,
    export_capsule,
    load_capsule,
    verify_capsule,
)
from tests.schema_assertions import assert_schema_valid


def sample_policy() -> Policy:
    return Policy(
        policy_id="capsule-regression",
        required_checks=("endpoint.discovery", "golden.suite"),
        atol=1e-5,
        rtol=1e-4,
        minimum_benchmark_samples=30,
    )


def sample_lock() -> ContractLock:
    signature = ModelSignature(
        model_name="capsule-model",
        model_version="v1",
        platform="onnxruntime_onnx",
        inputs=(TensorMetadata("features", "FP32", (-1, 2)),),
        outputs=(TensorMetadata("score", "FP32", (-1, 1)),),
    )
    return build_contract_lock(signature)


def sample_suite() -> tuple[GoldenTestCase, ...]:
    return (
        GoldenTestCase(
            case_id="case-alpha",
            inputs=(TensorPayload("features", "FP32", (1, 2), (0.25, 0.75)),),
            expected_outputs=(TensorPayload("score", "FP32", (1, 1), (0.625,)),),
            labels=("smoke",),
        ),
        GoldenTestCase(
            case_id="case-beta",
            inputs=(TensorPayload("features", "FP32", (1, 2), (0.5, 0.5)),),
            expected_outputs=(TensorPayload("score", "FP32", (1, 1), (0.5,)),),
        ),
    )


def export_to(
    path: Path,
    *,
    case_ids: tuple[str, ...] = ("case-alpha", "case-beta"),
) -> dict[str, object]:
    return export_capsule(
        path,
        suite=sample_suite(),
        case_ids=case_ids,
        policy=sample_policy(),
        contract_lock=sample_lock(),
    )


def read_members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path, "r") as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write_malicious_archive(
    path: Path,
    members: dict[str, bytes],
    *,
    rename: dict[str, str] | None = None,
    duplicate: str | None = None,
    symlink: str | None = None,
    compression: int = zipfile.ZIP_STORED,
    extra_member: tuple[str, bytes] | None = None,
) -> None:
    rename = {} if rename is None else rename
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(path, "w", compression=compression) as archive:
            archive.comment = b""
            for name in ARCHIVE_MEMBERS:
                output_name = rename.get(name, name)
                info = zipfile.ZipInfo(output_name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = compression
                info.create_system = 3
                info.external_attr = (
                    (stat.S_IFLNK | 0o777) << 16
                    if name == symlink
                    else (stat.S_IFREG | 0o644) << 16
                )
                info.extra = b""
                info.comment = b""
                archive.writestr(info, members[name])
                if duplicate == name:
                    duplicate_info = zipfile.ZipInfo(
                        output_name, date_time=(1980, 1, 1, 0, 0, 0)
                    )
                    duplicate_info.compress_type = compression
                    duplicate_info.create_system = 3
                    duplicate_info.external_attr = (stat.S_IFREG | 0o644) << 16
                    archive.writestr(duplicate_info, members[name])
            if extra_member is not None:
                archive.writestr(extra_member[0], extra_member[1])


class CapsuleRoundTripTests(unittest.TestCase):
    def test_export_is_byte_for_byte_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / f"first{CAPSULE_EXTENSION}"
            second = root / f"second{CAPSULE_EXTENSION}"
            export_to(first)
            export_to(second)
            first_bytes = first.read_bytes()
            second_bytes = second.read_bytes()
        self.assertEqual(first_bytes, second_bytes)

    def test_round_trip_preserves_selected_suite_policy_and_contract(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"selected{CAPSULE_EXTENSION}"
            result = export_to(path, case_ids=("case-beta", "case-alpha"))
            capsule = load_capsule(path)
            verification = verify_capsule(path)
            members = read_members(path)
            manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
        self.assertEqual(result["outcome"], "PASS")
        self.assertEqual(
            [case.case_id for case in capsule.suite], ["case-beta", "case-alpha"]
        )
        self.assertEqual(capsule.policy, sample_policy())
        self.assertEqual(capsule.contract_lock.fingerprint, sample_lock().fingerprint)
        self.assertEqual(verification.to_dict()["outcome"], "PASS")
        self.assertFalse(verification.to_dict()["endpoint_contacted"])
        self.assertEqual(verification.member_count, 4)
        assert_schema_valid(self, "capsule-export-result.v1.schema.json", result)
        assert_schema_valid(
            self, "capsule-verification.v1.schema.json", verification.to_dict()
        )
        assert_schema_valid(self, "capsule-manifest.v1.schema.json", manifest)

    def test_offline_verify_does_not_instantiate_http_transport(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"offline{CAPSULE_EXTENSION}"
            export_to(path)
            from unittest.mock import patch

            with patch(
                "inferseal.transport.http_client.HttpTransport.get",
                side_effect=AssertionError("capsule verification must stay offline"),
            ):
                result = verify_capsule(path)
        self.assertEqual(result.to_dict()["outcome"], "PASS")

    def test_manifest_contains_hashes_but_no_endpoint_or_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"safe{CAPSULE_EXTENSION}"
            export_to(path)
            members = read_members(path)
        manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
        archive_bytes = b"".join(members.values())
        self.assertEqual(
            set(manifest["members"]), {CONTRACT_MEMBER, POLICY_MEMBER, SUITE_MEMBER}
        )
        self.assertNotIn("target", manifest)
        self.assertNotIn(b"INFERSEAL_SECRET_TOKEN", archive_bytes)
        self.assertNotIn(b"should-never-be-captured", archive_bytes)
        for descriptor in manifest["members"].values():
            self.assertEqual(len(descriptor["sha256"]), 64)

    def test_missing_duplicate_case_ids_and_unknown_ids_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for ids in ((), ("case-alpha", "case-alpha"), ("does-not-exist",)):
                with self.subTest(case_ids=ids), self.assertRaises(ConfigurationError):
                    export_to(root / f"bad-{len(ids)}{CAPSULE_EXTENSION}", case_ids=ids)

    def test_existing_capsule_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"existing{CAPSULE_EXTENSION}"
            export_to(path)
            original = path.read_bytes()
            with self.assertRaisesRegex(ConfigurationError, "refusing to overwrite"):
                export_to(path)
            self.assertEqual(path.read_bytes(), original)

    def test_export_requires_capsule_extension_and_existing_parent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ConfigurationError):
                export_to(root / "wrong.zip")
            with self.assertRaises(ConfigurationError):
                export_to(root / "missing" / f"missing{CAPSULE_EXTENSION}")


class CapsuleMaliciousArchiveTests(unittest.TestCase):
    def _source(self, root: Path) -> dict[str, bytes]:
        source = root / f"source{CAPSULE_EXTENSION}"
        export_to(source)
        return read_members(source)

    def _verify_malicious(
        self,
        root: Path,
        members: dict[str, bytes],
        *,
        rename: dict[str, str] | None = None,
        duplicate: str | None = None,
        symlink: str | None = None,
        compression: int = zipfile.ZIP_STORED,
        extra_member: tuple[str, bytes] | None = None,
    ) -> None:
        path = root / f"malicious{CAPSULE_EXTENSION}"
        write_malicious_archive(
            path,
            members,
            rename=rename,
            duplicate=duplicate,
            symlink=symlink,
            compression=compression,
            extra_member=extra_member,
        )
        with self.assertRaises(IntegrityError):
            verify_capsule(path)

    def test_rejects_parent_traversal_and_absolute_member_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            self._verify_malicious(
                root, members, rename={POLICY_MEMBER: "../policy.json"}
            )
            self._verify_malicious(
                root, members, rename={POLICY_MEMBER: "/tmp/policy.json"}
            )
            self._verify_malicious(
                root, members, rename={POLICY_MEMBER: "C:/policy.json"}
            )
            self._verify_malicious(
                root, members, rename={POLICY_MEMBER: "..\\policy.json"}
            )

    def test_rejects_duplicate_and_unexpected_member_names(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            self._verify_malicious(root, members, duplicate=POLICY_MEMBER)
            self._verify_malicious(root, members, extra_member=("extra.txt", b"extra"))

    def test_rejects_symlink_and_compressed_members(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            self._verify_malicious(root, members, symlink=SUITE_MEMBER)
            self._verify_malicious(root, members, compression=zipfile.ZIP_DEFLATED)

    def test_rejects_member_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            members[SUITE_MEMBER] += b"\n"
            self._verify_malicious(root, members)

    def test_rejects_oversized_member_before_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            members[SUITE_MEMBER] = b"x" * (MAX_CAPSULE_MEMBER_BYTES + 1)
            self._verify_malicious(root, members)

    def test_rejects_unsupported_manifest_format_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
            manifest["format_version"] = 2
            from inferseal.evidence.canonical_json import canonical_json_bytes

            members[MANIFEST_MEMBER] = canonical_json_bytes(manifest) + b"\n"
            self._verify_malicious(root, members)

    def test_rejects_unknown_manifest_schema_major_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
            manifest["schema_version"] = "inferseal.capsule.v2"
            from inferseal.evidence.canonical_json import canonical_json_bytes

            members[MANIFEST_MEMBER] = canonical_json_bytes(manifest) + b"\n"
            self._verify_malicious(root, members)

    def test_rejects_oversized_archive_before_reading(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"oversized{CAPSULE_EXTENSION}"
            with path.open("wb") as stream:
                stream.truncate(MAX_CAPSULE_ARCHIVE_BYTES + 1)
            with self.assertRaisesRegex(IntegrityError, "exceeds"):
                verify_capsule(path)

    def test_rejects_manifest_self_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
            manifest["policy_id"] = "tampered-policy"
            from inferseal.evidence.canonical_json import canonical_json_bytes

            members[MANIFEST_MEMBER] = canonical_json_bytes(manifest) + b"\n"
            self._verify_malicious(root, members)

    def test_rejects_non_finite_manifest_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            members = self._source(root)
            members[MANIFEST_MEMBER] = members[MANIFEST_MEMBER].replace(
                b'"format_version":1', b'"format_version":1e9999'
            )
            self._verify_malicious(root, members)

    def test_rejects_noncanonical_trailing_archive_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / f"trailing{CAPSULE_EXTENSION}"
            export_to(path)
            path.write_bytes(path.read_bytes() + b"unexpected trailing bytes")
            with self.assertRaisesRegex(IntegrityError, "not canonical"):
                verify_capsule(path)

    def test_rejects_non_zip_and_wrong_extension(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            not_zip = root / f"not-a-zip{CAPSULE_EXTENSION}"
            not_zip.write_bytes(b"not a zip")
            with self.assertRaises(IntegrityError):
                verify_capsule(not_zip)
            wrong_suffix = root / "capsule.zip"
            wrong_suffix.write_bytes(b"not a zip")
            with self.assertRaises(ConfigurationError):
                verify_capsule(wrong_suffix)


if __name__ == "__main__":
    unittest.main()
