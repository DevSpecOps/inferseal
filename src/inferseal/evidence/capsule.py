"""Deterministic, bounded and strictly validated InferSeal replay capsules.

The archive is an untrusted ZIP container. Members are never extracted to paths
from the archive; the parser accepts only four fixed top-level filenames and
loads validated configuration through private temporary files.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import stat
import struct
import tempfile
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Any, NoReturn, cast

from inferseal import __version__
from inferseal.application.contract_lock import ContractLock, load_contract_lock
from inferseal.configuration.policy_loader import load_policy
from inferseal.configuration.suite_loader import (
    MAX_SUITE_BYTES,
    SUITE_SCHEMA,
    load_test_suite,
)
from inferseal.domain.errors import (
    ConfigurationError,
    InferSealError,
    IntegrityError,
)
from inferseal.domain.policy import Policy
from inferseal.domain.test_cases import TestCase
from inferseal.evidence.canonical_json import (
    CANONICALIZATION_ID,
    canonical_json_bytes,
    canonical_sha256,
)
from inferseal.evidence.input_fingerprints import (
    policy_document,
    suite_document,
    suite_schema_version,
)

CAPSULE_SCHEMA = "inferseal.capsule.v1"
CAPSULE_SCHEMA_V2 = "inferseal.capsule.v2"
CAPSULE_FORMAT_VERSION_V2 = 2
CAPSULE_EXTENSION = ".iscapsule"
MANIFEST_MEMBER = "manifest.json"
CONTRACT_MEMBER = "contract.lock.json"
POLICY_MEMBER = "policy.json"
SUITE_MEMBER = "suite.jsonl"
CONTENT_MEMBERS = (CONTRACT_MEMBER, POLICY_MEMBER, SUITE_MEMBER)
ARCHIVE_MEMBERS = tuple(sorted((*CONTENT_MEMBERS, MANIFEST_MEMBER)))
ARCHIVE_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
ARCHIVE_MODE = 0o100644
MAX_CAPSULE_ARCHIVE_BYTES = 33_554_432
MAX_CAPSULE_MEMBER_BYTES = 16_777_216
MAX_CAPSULE_MANIFEST_BYTES = 1_048_576
MAX_CAPSULE_EXPANDED_BYTES = 33_554_432
MAX_CAPSULE_MEMBERS = 4
_HEX_DIGEST_LENGTH = 64
_REQUIRED_MANIFEST_KEYS = {
    "schema_version",
    "format_version",
    "tool_version",
    "archive_profile",
    "case_ids",
    "policy_id",
    "contract_fingerprint",
    "members",
    "integrity",
}


def _fail(message: str) -> NoReturn:
    raise IntegrityError(message)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _reject_non_finite(value: str) -> NoReturn:
    raise ValueError(f"non-finite number {value} is not permitted")


def _validate_finite_tree(value: object) -> None:
    pending: list[tuple[object, int]] = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        if depth > 64:
            _fail("Capsule manifest nesting exceeds the supported depth")
        if type(current) is float and not math.isfinite(current):
            _fail("Capsule manifest contains a non-finite number")
        if isinstance(current, dict):
            pending.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            pending.extend((item, depth + 1) for item in current)


def _is_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == _HEX_DIGEST_LENGTH
        and all(character in "0123456789abcdef" for character in value)
    )


def _exact_object(value: object, keys: set[str], context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"Capsule {context} must be a JSON object")
    missing = keys - value.keys()
    extra = value.keys() - keys
    if missing or extra:
        _fail(
            f"Capsule {context} fields are invalid "
            f"(missing={sorted(missing)}, unexpected={sorted(extra)})"
        )
    return value


def _suite_jsonl_bytes(suite: tuple[TestCase, ...]) -> bytes:
    document = suite_document(suite)
    cases = document.get("cases")
    if not isinstance(cases, list):
        raise ConfigurationError("Selected suite could not be serialized")
    schema_version = document.get("schema_version")
    if schema_version not in {SUITE_SCHEMA, "inferseal.suite.v2"}:
        raise ConfigurationError("Selected suite schema version is unsupported")
    lines = [canonical_json_bytes({"schema_version": schema_version})]
    lines.extend(canonical_json_bytes(case) for case in cases)
    payload = b"\n".join(lines) + b"\n"
    if len(payload) > MAX_SUITE_BYTES:
        raise ConfigurationError(
            f"Capsule golden suite exceeds {MAX_SUITE_BYTES} bytes"
        )
    return payload


def _manifest_without_hash(manifest: dict[str, object]) -> dict[str, object]:
    copied_value = json.loads(json.dumps(manifest))
    if not isinstance(copied_value, dict):
        raise ConfigurationError("Capsule manifest must be an object")
    copied = cast(dict[str, object], copied_value)
    integrity = copied.get("integrity")
    if not isinstance(integrity, dict):
        raise ConfigurationError("Capsule manifest integrity section is invalid")
    integrity.pop("manifest_sha256", None)
    return copied


def _build_manifest(
    members: dict[str, bytes],
    *,
    case_ids: tuple[str, ...],
    policy: Policy,
    contract_lock: ContractLock,
    schema_version: str = CAPSULE_SCHEMA,
    format_version: int = 1,
) -> dict[str, object]:
    manifest: dict[str, object] = {
        "schema_version": schema_version,
        "format_version": format_version,
        "tool_version": __version__,
        "archive_profile": {
            "container": "zip",
            "compression": "ZIP_STORED",
            "member_order": list(ARCHIVE_MEMBERS),
            "timestamp": "1980-01-01T00:00:00Z",
            "permissions_octal": "0100644",
        },
        "case_ids": list(case_ids),
        "policy_id": policy.policy_id,
        "contract_fingerprint": contract_lock.fingerprint,
        "members": {
            name: {
                "size_bytes": len(members[name]),
                "sha256": hashlib.sha256(members[name]).hexdigest(),
            }
            for name in sorted(members)
        },
        "integrity": {
            "algorithm": "sha256",
            "canonicalization": CANONICALIZATION_ID,
        },
    }
    integrity = manifest["integrity"]
    if not isinstance(integrity, dict):  # defensive type narrowing
        raise ConfigurationError("Capsule manifest integrity section is invalid")
    integrity["manifest_sha256"] = canonical_sha256(manifest)
    return manifest


def _zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=ARCHIVE_TIMESTAMP)
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = ARCHIVE_MODE << 16
    info.internal_attr = 0
    info.flag_bits = 0
    info.extra = b""
    info.comment = b""
    return info


def _archive_bytes(members: dict[str, bytes], manifest: dict[str, object]) -> bytes:
    manifest_bytes = canonical_json_bytes(manifest) + b"\n"
    payloads = {**members, MANIFEST_MEMBER: manifest_bytes}
    stream = io.BytesIO()
    with zipfile.ZipFile(
        stream,
        mode="w",
        compression=zipfile.ZIP_STORED,
        strict_timestamps=True,
    ) as archive:
        archive.comment = b""
        for name in ARCHIVE_MEMBERS:
            archive.writestr(_zip_info(name), payloads[name])
    result = stream.getvalue()
    if len(result) > MAX_CAPSULE_ARCHIVE_BYTES:
        raise ConfigurationError(
            f"Capsule archive exceeds {MAX_CAPSULE_ARCHIVE_BYTES} bytes"
        )
    return result


def _write_capsule_exclusive(path: Path, payload: bytes) -> Path:
    if path.suffix != CAPSULE_EXTENSION:
        raise ConfigurationError(f"Capsule output path must use {CAPSULE_EXTENSION}")
    if not path.parent.exists() or not path.parent.is_dir():
        raise ConfigurationError("Capsule parent directory must already exist")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ConfigurationError(
            "Capsule already exists; refusing to overwrite the archive"
        ) from exc
    except OSError as exc:
        raise ConfigurationError("Could not create capsule archive") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise ConfigurationError("Could not finish writing capsule archive") from exc
    return path


def export_capsule(
    path: Path,
    *,
    suite: tuple[TestCase, ...],
    case_ids: tuple[str, ...],
    policy: Policy,
    contract_lock: ContractLock,
) -> dict[str, object]:
    """Export selected explicit cases and review context into a deterministic ZIP.

    Selection order follows the caller's `case_ids` order. Only explicit suite
    tensors are included; no endpoint traffic, credentials or environment
    variable values are read or captured.
    """
    if not case_ids:
        raise ConfigurationError("At least one --case-id must be selected")
    if any(
        not isinstance(case_id, str) or not case_id or case_id.strip() != case_id
        for case_id in case_ids
    ):
        raise ConfigurationError("Capsule case IDs must be non-empty trimmed strings")
    suite_ids = tuple(case.case_id for case in suite)
    if len(suite_ids) != len(set(suite_ids)):
        raise ConfigurationError("Capsule source suite contains duplicate case IDs")
    if len(case_ids) != len(set(case_ids)):
        raise ConfigurationError("Capsule case IDs must be unique")
    by_id = {case.case_id: case for case in suite}
    missing = [case_id for case_id in case_ids if case_id not in by_id]
    if missing:
        raise ConfigurationError(
            "Selected capsule case IDs were not found in the suite: "
            + ", ".join(missing)
        )
    selected = tuple(by_id[case_id] for case_id in case_ids)
    members = {
        CONTRACT_MEMBER: canonical_json_bytes(contract_lock.to_dict()) + b"\n",
        POLICY_MEMBER: canonical_json_bytes(policy_document(policy)) + b"\n",
        SUITE_MEMBER: _suite_jsonl_bytes(selected),
    }
    for name, payload in members.items():
        if len(payload) > MAX_CAPSULE_MEMBER_BYTES:
            raise ConfigurationError(
                f"Capsule member {name} exceeds {MAX_CAPSULE_MEMBER_BYTES} bytes"
            )
    expanded_size = sum(len(payload) for payload in members.values())
    if expanded_size > MAX_CAPSULE_EXPANDED_BYTES:
        raise ConfigurationError(
            f"Capsule expanded content exceeds {MAX_CAPSULE_EXPANDED_BYTES} bytes"
        )
    suite_version = suite_schema_version(selected)
    is_v2 = suite_version == "inferseal.suite.v2"
    manifest = _build_manifest(
        members,
        case_ids=case_ids,
        policy=policy,
        contract_lock=contract_lock,
        schema_version=CAPSULE_SCHEMA_V2 if is_v2 else CAPSULE_SCHEMA,
        format_version=CAPSULE_FORMAT_VERSION_V2 if is_v2 else 1,
    )
    archive_payload = _archive_bytes(members, manifest)
    _write_capsule_exclusive(path, archive_payload)
    return {
        "schema_version": "inferseal.capsule-export-result.v1",
        "outcome": "PASS",
        "path": str(path),
        "capsule_sha256": hashlib.sha256(archive_payload).hexdigest(),
        "capsule_bytes": len(archive_payload),
        "case_ids": list(case_ids),
        "member_names": list(ARCHIVE_MEMBERS),
        "contract_fingerprint": contract_lock.fingerprint,
        "policy_id": policy.policy_id,
    }


def _validate_member_name(name: str) -> None:
    if (
        not name
        or "\\" in name
        or "\x00" in name
        or name.startswith("/")
        or any(part in {"", ".", ".."} for part in PurePosixPath(name).parts)
        or ":" in name
    ):
        _fail("Capsule archive contains an unsafe member path")
    if name not in ARCHIVE_MEMBERS:
        _fail(f"Capsule archive contains an unexpected member: {name!r}")


def _read_archive_members(raw: bytes) -> dict[str, bytes]:
    try:
        stream = io.BytesIO(raw)
        with zipfile.ZipFile(stream, mode="r") as archive:
            if archive.comment:
                _fail("Capsule archive comments are not permitted")
            infos = archive.infolist()
            if not 1 <= len(infos) <= MAX_CAPSULE_MEMBERS:
                _fail("Capsule archive member count is invalid")
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                _fail("Capsule archive contains duplicate member names")
            for info in infos:
                _validate_member_name(info.filename)
            if set(names) != set(ARCHIVE_MEMBERS):
                _fail("Capsule archive members do not match the required allowlist")
            if tuple(names) != ARCHIVE_MEMBERS:
                _fail("Capsule archive members are not in canonical order")
            if sum(info.file_size for info in infos) > MAX_CAPSULE_EXPANDED_BYTES:
                _fail("Capsule expanded content exceeds the configured size limit")
            members: dict[str, bytes] = {}
            for info in infos:
                _validate_member_name(info.filename)
                if info.is_dir():
                    _fail("Capsule archive directory entries are not permitted")
                mode = (info.external_attr >> 16) & 0xFFFF
                file_type = stat.S_IFMT(mode)
                if file_type not in {0, stat.S_IFREG}:
                    _fail("Capsule archive contains a non-regular file member")
                if info.flag_bits & 0x1:
                    _fail("Encrypted capsule archive members are not permitted")
                if info.compress_type != zipfile.ZIP_STORED:
                    _fail("Only ZIP_STORED capsule members are supported")
                if info.extra or info.comment:
                    _fail(
                        "Capsule archive member extra fields/comments are not permitted"
                    )
                member_limit = (
                    MAX_CAPSULE_MANIFEST_BYTES
                    if info.filename == MANIFEST_MEMBER
                    else MAX_CAPSULE_MEMBER_BYTES
                )
                if info.file_size < 0 or info.file_size > member_limit:
                    _fail(f"Capsule member {info.filename} exceeds the size limit")
                if info.compress_size != info.file_size:
                    _fail("ZIP_STORED member compressed and expanded sizes must match")
                data = archive.read(info)
                if len(data) != info.file_size:
                    _fail(f"Capsule member {info.filename} length is inconsistent")
                members[info.filename] = data
            return members
    except IntegrityError:
        raise
    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        RuntimeError,
        OSError,
        EOFError,
        ValueError,
        OverflowError,
        struct.error,
    ) as exc:
        raise IntegrityError("Capsule is not a valid, readable ZIP archive") from exc


def _parse_manifest(raw: bytes) -> dict[str, Any]:
    try:
        text = raw.decode("utf-8", errors="strict")
        if text.startswith("\ufeff"):
            raise ValueError("BOM is not permitted")
        manifest = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        RecursionError,
    ) as exc:
        raise IntegrityError("Capsule manifest is not strict UTF-8 JSON") from exc
    _validate_finite_tree(manifest)
    value = _exact_object(manifest, _REQUIRED_MANIFEST_KEYS, "manifest")
    schema_version = value["schema_version"]
    expected_format_version = (
        1
        if schema_version == CAPSULE_SCHEMA
        else CAPSULE_FORMAT_VERSION_V2
        if schema_version == CAPSULE_SCHEMA_V2
        else None
    )
    if (
        expected_format_version is None
        or type(value["format_version"]) is not int
        or value["format_version"] != expected_format_version
    ):
        _fail("Capsule manifest version is not supported")
    if not isinstance(value["tool_version"], str) or not value["tool_version"]:
        _fail("Capsule manifest tool_version is invalid")
    profile = _exact_object(
        value["archive_profile"],
        {"container", "compression", "member_order", "timestamp", "permissions_octal"},
        "archive_profile",
    )
    if profile != {
        "container": "zip",
        "compression": "ZIP_STORED",
        "member_order": list(ARCHIVE_MEMBERS),
        "timestamp": "1980-01-01T00:00:00Z",
        "permissions_octal": "0100644",
    }:
        _fail("Capsule archive profile is unsupported")
    case_ids = value["case_ids"]
    if (
        not isinstance(case_ids, list)
        or not case_ids
        or any(not isinstance(item, str) or not item for item in case_ids)
        or len(case_ids) != len(set(case_ids))
    ):
        _fail("Capsule manifest case_ids are invalid")
    if not isinstance(value["policy_id"], str) or not value["policy_id"]:
        _fail("Capsule manifest policy_id is invalid")
    if not _is_digest(value["contract_fingerprint"]):
        _fail("Capsule manifest contract_fingerprint is invalid")
    members = _exact_object(value["members"], set(CONTENT_MEMBERS), "members")
    for name, descriptor in members.items():
        entry = _exact_object(descriptor, {"size_bytes", "sha256"}, f"members.{name}")
        if (
            type(entry["size_bytes"]) is not int
            or not 0 <= entry["size_bytes"] <= MAX_CAPSULE_MEMBER_BYTES
            or not _is_digest(entry["sha256"])
        ):
            _fail(f"Capsule manifest member descriptor is invalid: {name}")
    integrity = _exact_object(
        value["integrity"],
        {"algorithm", "canonicalization", "manifest_sha256"},
        "integrity",
    )
    if (
        integrity["algorithm"] != "sha256"
        or integrity["canonicalization"] != CANONICALIZATION_ID
        or not _is_digest(integrity["manifest_sha256"])
    ):
        _fail("Capsule manifest integrity metadata is invalid")
    try:
        canonical_manifest = canonical_json_bytes(value) + b"\n"
    except (InferSealError, RecursionError) as exc:
        raise IntegrityError("Capsule manifest cannot be canonicalized") from exc
    if canonical_manifest != raw:
        _fail("Capsule manifest is not in canonical JSON form")
    expected_manifest_hash = integrity["manifest_sha256"]
    if canonical_sha256(_manifest_without_hash(value)) != expected_manifest_hash:
        _fail("Capsule manifest SHA-256 integrity check failed")
    return value


@dataclass(frozen=True, slots=True)
class ReplayCapsule:
    """Verified capsule contents; the manifest is a shallow read-only mapping."""

    # Expose a defensive shallow copy through a read-only mapping proxy.
    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(self, "manifest", MappingProxyType(dict(self.manifest)))

    manifest: Mapping[str, Any]
    suite: tuple[TestCase, ...]
    policy: Policy
    contract_lock: ContractLock
    capsule_sha256: str
    archive_bytes: int


@dataclass(frozen=True, slots=True)
class CapsuleVerification:
    """Offline result from a complete replay-capsule content verification."""

    capsule_sha256: str
    archive_bytes: int
    case_ids: tuple[str, ...]
    policy_id: str
    contract_fingerprint: str
    member_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": "inferseal.capsule-verification.v1",
            "outcome": "PASS",
            "capsule_sha256": self.capsule_sha256,
            "archive_bytes": self.archive_bytes,
            "case_ids": list(self.case_ids),
            "policy_id": self.policy_id,
            "contract_fingerprint": self.contract_fingerprint,
            "member_count": self.member_count,
            "offline": True,
            "endpoint_contacted": False,
            "creator_authenticity_verified": False,
        }


def load_capsule_bytes(raw: bytes) -> ReplayCapsule:
    """Load/validate a capsule from one immutable byte buffer without reopening it."""
    if not isinstance(raw, bytes):
        raise IntegrityError("Capsule bytes must be an immutable byte string")
    if len(raw) > MAX_CAPSULE_ARCHIVE_BYTES:
        _fail(f"Capsule archive exceeds {MAX_CAPSULE_ARCHIVE_BYTES} bytes")
    members = _read_archive_members(raw)
    manifest = _parse_manifest(members[MANIFEST_MEMBER])
    try:
        suite_first_line = members[SUITE_MEMBER].splitlines()[0]
        suite_header = json.loads(
            suite_first_line.decode("utf-8", errors="strict"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (IndexError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise IntegrityError("Capsule suite header is invalid") from exc
    if not isinstance(suite_header, dict) or set(suite_header) != {"schema_version"}:
        _fail("Capsule suite header is invalid")
    expected_suite_schema = (
        "inferseal.suite.v2"
        if manifest["schema_version"] == CAPSULE_SCHEMA_V2
        else SUITE_SCHEMA
    )
    if suite_header.get("schema_version") != expected_suite_schema:
        _fail("Capsule manifest and suite schema versions do not match")

    descriptors = manifest["members"]
    if not isinstance(descriptors, dict):
        _fail("Capsule manifest members section is invalid")
    for name in CONTENT_MEMBERS:
        payload = members[name]
        descriptor = descriptors[name]
        if len(payload) != descriptor["size_bytes"]:
            _fail(f"Capsule member size mismatch: {name}")
        if hashlib.sha256(payload).hexdigest() != descriptor["sha256"]:
            _fail(f"Capsule member SHA-256 mismatch: {name}")

    canonical_members = {name: members[name] for name in CONTENT_MEMBERS}
    if _archive_bytes(canonical_members, manifest) != raw:
        _fail("Capsule ZIP container metadata is not canonical")

    with tempfile.TemporaryDirectory(prefix="inferseal-capsule-") as temporary:
        root = Path(temporary)
        contract_path = root / CONTRACT_MEMBER
        policy_path = root / POLICY_MEMBER
        suite_path = root / SUITE_MEMBER
        contract_path.write_bytes(members[CONTRACT_MEMBER])
        policy_path.write_bytes(members[POLICY_MEMBER])
        suite_path.write_bytes(members[SUITE_MEMBER])
        try:
            contract_lock = load_contract_lock(contract_path)
            policy = load_policy(policy_path)
            suite = load_test_suite(suite_path)
        except InferSealError as exc:
            raise IntegrityError(
                "Capsule contains an invalid configuration member"
            ) from exc
    if contract_lock.fingerprint != manifest["contract_fingerprint"]:
        _fail("Capsule contract fingerprint does not match the manifest")
    if policy.policy_id != manifest["policy_id"]:
        _fail("Capsule policy ID does not match the manifest")
    case_ids = tuple(case.case_id for case in suite)
    if list(case_ids) != manifest["case_ids"]:
        _fail("Capsule suite case IDs do not match the manifest")
    return ReplayCapsule(
        manifest=manifest,
        suite=suite,
        policy=policy,
        contract_lock=contract_lock,
        capsule_sha256=hashlib.sha256(raw).hexdigest(),
        archive_bytes=len(raw),
    )


def load_capsule(path: Path) -> ReplayCapsule:
    """Load and validate a capsule without extracting any archive member path."""
    if path.suffix != CAPSULE_EXTENSION:
        raise ConfigurationError(f"Capsule input path must use {CAPSULE_EXTENSION}")
    try:
        size = path.stat().st_size
        if size > MAX_CAPSULE_ARCHIVE_BYTES:
            _fail(f"Capsule archive exceeds {MAX_CAPSULE_ARCHIVE_BYTES} bytes")
        raw = path.read_bytes()
    except IntegrityError:
        raise
    except OSError as exc:
        raise IntegrityError("Could not read capsule archive") from exc
    return load_capsule_bytes(raw)


def verify_capsule_bytes(raw: bytes) -> CapsuleVerification:
    """Verify a capsule from the exact in-memory bytes supplied by the caller."""
    capsule = load_capsule_bytes(raw)
    return CapsuleVerification(
        capsule_sha256=capsule.capsule_sha256,
        archive_bytes=capsule.archive_bytes,
        case_ids=tuple(case.case_id for case in capsule.suite),
        policy_id=capsule.policy.policy_id,
        contract_fingerprint=capsule.contract_lock.fingerprint,
        member_count=MAX_CAPSULE_MEMBERS,
    )


def verify_capsule(path: Path) -> CapsuleVerification:
    """Verify archive profile, member integrity and all embedded schema documents offline."""
    if path.suffix != CAPSULE_EXTENSION:
        raise ConfigurationError(f"Capsule input path must use {CAPSULE_EXTENSION}")
    try:
        size = path.stat().st_size
        if size > MAX_CAPSULE_ARCHIVE_BYTES:
            _fail(f"Capsule archive exceeds {MAX_CAPSULE_ARCHIVE_BYTES} bytes")
        raw = path.read_bytes()
    except IntegrityError:
        raise
    except OSError as exc:
        raise IntegrityError("Could not read capsule archive") from exc
    return verify_capsule_bytes(raw)
