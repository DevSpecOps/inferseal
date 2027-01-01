"""Detached DSSE/in-toto signatures for immutable InferSeal evidence bytes."""

from __future__ import annotations

import base64
import binascii
import errno
import hashlib
import importlib
import json
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn, cast

from inferseal.domain.errors import (
    ConfigurationError,
    IntegrityError,
    UnsupportedCapabilityError,
    ValidationError,
)
from inferseal.evidence.canonical_json import canonical_json_bytes
from inferseal.evidence.capsule import MAX_CAPSULE_ARCHIVE_BYTES, load_capsule_bytes
from inferseal.evidence.receipt_verifier import (
    MAX_RECEIPT_BYTES,
    _load_verified_gate_receipt_bytes,
)
from inferseal.evidence.report_writer import write_json_report

DSSE_PAYLOAD_TYPE = "application/vnd.in-toto+json"
IN_TOTO_STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
EVIDENCE_PREDICATE_TYPE = (
    "https://github.com/DevSpecOps/inferseal/attestation/evidence/v1"
)
# Registered schema identifiers for the two native DSSE/in-toto documents.
# Their wire formats do not carry InferSeal `schema_version` fields.
DSSE_ENVELOPE_SCHEMA = "inferseal.dsse-envelope.v1"
IN_TOTO_STATEMENT_SCHEMA = "inferseal.in-toto-statement.v1"
SIGNATURE_TRUST_SCHEMA = "inferseal.signature-trust.v1"
SIGNATURE_OPERATION_REPORT_SCHEMA = "inferseal.signature-operation-report.v1"
MAX_SIGNATURES = 64
MAX_TRUST_KEYS = 64
MAX_ENVELOPE_BYTES = 1_048_576
MAX_TRUST_POLICY_BYTES = 1_048_576
MAX_STATEMENT_BYTES = 131_072
MAX_PRIVATE_KEY_BYTES = 65_536
MAX_PUBLIC_KEY_BYTES = 32
ED25519_SIGNATURE_BYTES = 64
_ED25519_FIELD = 2**255 - 19
_ED25519_ORDER = 2**252 + 27742317777372353535851937790883648493
_ED25519_D = (
    -121665 * pow(121666, _ED25519_FIELD - 2, _ED25519_FIELD)
) % _ED25519_FIELD
_ED25519_SQRT_M1 = pow(2, (_ED25519_FIELD - 1) // 4, _ED25519_FIELD)
SUPPORTED_ARTIFACT_KINDS = frozenset({"gate-receipt", "capsule"})
_ARTIFACT_SUBJECT_NAMES = {
    "gate-receipt": "inferseal/gate-receipt",
    "capsule": "inferseal/capsule",
}
_ARTIFACT_SCHEMA_VERSIONS = {
    "gate-receipt": frozenset(
        {"inferseal.gate-receipt.v1", "inferseal.gate-receipt.v2"}
    ),
    "capsule": frozenset({"inferseal.capsule.v1", "inferseal.capsule.v2"}),
}
_KEY_ID_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_ENVIRONMENT_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _reject_non_finite(value: str) -> NoReturn:
    raise ValueError(f"non-finite JSON number: {value}")


def _parse_finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite JSON number")
    return result


def _strict_json(raw: bytes, *, context: str) -> Any:
    try:
        text = raw.decode("utf-8", errors="strict")
        if text.startswith("\ufeff"):
            raise ValueError("UTF-8 BOM is not permitted")
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
            parse_float=_parse_finite_float,
        )
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        RecursionError,
    ) as exc:
        raise IntegrityError(f"{context} is not strict UTF-8 JSON") from exc


def _read_bounded_file(
    path: Path,
    *,
    limit: int,
    context: str,
    reject_symlink: bool = False,
    private_key: bool = False,
) -> bytes:
    """Read one bounded regular-file snapshot from a single open descriptor."""
    flags = os.O_RDONLY
    flags |= getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    if reject_symlink:
        no_follow = getattr(os, "O_NOFOLLOW", 0)
        if no_follow:
            flags |= no_follow
        else:
            # Windows does not expose O_NOFOLLOW. Check both the path and the
            # opened handle's reparse-point attributes where the platform exposes
            # them; the descriptor remains the source for all subsequent checks.
            try:
                if path.is_symlink():
                    raise ConfigurationError(f"{context} must not be a symbolic link")
            except OSError as exc:
                raise ConfigurationError(f"Could not inspect {context}") from exc

    descriptor: int | None = None
    try:
        descriptor = os.open(path, flags)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ConfigurationError(f"{context} must be a regular file")
        if reject_symlink:
            # Compare the directory entry without following it to the opened
            # descriptor. This also detects a path replaced between lstat/open
            # on platforms that do not provide O_NOFOLLOW.
            try:
                path_metadata = os.stat(path, follow_symlinks=False)
            except OSError as exc:
                raise ConfigurationError(f"Could not re-check {context} path") from exc
            if (
                not stat.S_ISREG(path_metadata.st_mode)
                or path_metadata.st_dev != metadata.st_dev
                or path_metadata.st_ino != metadata.st_ino
            ):
                raise ConfigurationError(
                    f"{context} must remain a regular non-symbolic-link file"
                )
            if os.name == "nt":
                attributes = getattr(metadata, "st_file_attributes", 0)
                reparse_point = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                if attributes & reparse_point:
                    raise ConfigurationError(f"{context} must not be a symbolic link")
        if metadata.st_size > limit:
            raise IntegrityError(f"{context} exceeds the {limit}-byte limit")
        if private_key and os.name != "nt" and stat.S_IMODE(metadata.st_mode) & 0o077:
            raise ConfigurationError(
                "Ed25519 private key file must not be group- or world-accessible; "
                "restrict permissions to the owner"
            )
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            raw = stream.read(limit + 1)
    except (ConfigurationError, IntegrityError):
        raise
    except OSError as exc:
        if reject_symlink and getattr(exc, "errno", None) in {
            errno.ELOOP,
        }:
            raise ConfigurationError(f"{context} must not be a symbolic link") from exc
        if private_key:
            raise ConfigurationError(f"Could not safely read {context}") from exc
        raise IntegrityError(f"Could not read {context}") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(raw) > limit:
        raise IntegrityError(f"{context} exceeds the {limit}-byte limit")
    return raw


def _read_private_key_file(path: Path) -> bytes:
    """Read a bounded private key without following links or permissive modes."""
    raw = _read_bounded_file(
        path,
        limit=MAX_PRIVATE_KEY_BYTES,
        context="Ed25519 private key file",
        reject_symlink=True,
        private_key=True,
    )
    if not raw:
        raise ConfigurationError("Ed25519 private key file is empty")
    return raw


def _crypto_symbols() -> dict[str, Any]:
    try:
        serialization = importlib.import_module(
            "cryptography.hazmat.primitives.serialization"
        )
        ed25519 = importlib.import_module(
            "cryptography.hazmat.primitives.asymmetric.ed25519"
        )
        exceptions = importlib.import_module("cryptography.exceptions")
    except ModuleNotFoundError as exc:
        if exc.name is not None and exc.name.split(".", 1)[0] == "cryptography":
            raise UnsupportedCapabilityError(
                "Detached evidence signing requires the optional 'signing' extra; "
                "install InferSeal with inferseal[signing]"
            ) from exc
        raise
    return {
        "Encoding": serialization.Encoding,
        "PrivateFormat": serialization.PrivateFormat,
        "PublicFormat": serialization.PublicFormat,
        "NoEncryption": serialization.NoEncryption,
        "load_pem_private_key": serialization.load_pem_private_key,
        "Ed25519PrivateKey": ed25519.Ed25519PrivateKey,
        "Ed25519PublicKey": ed25519.Ed25519PublicKey,
        "InvalidSignature": exceptions.InvalidSignature,
        "UnsupportedAlgorithm": exceptions.UnsupportedAlgorithm,
    }


def dsse_pae(payload_type: str, payload: bytes) -> bytes:
    """Return the DSSE v1 Pre-Authentication Encoding byte sequence."""
    if not isinstance(payload_type, str) or not payload_type:
        raise ValidationError("DSSE payload type must be a non-empty string")
    if not isinstance(payload, bytes):
        raise ValidationError("DSSE payload must be an immutable byte string")
    try:
        type_bytes = payload_type.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValidationError("DSSE payload type must be valid UTF-8") from exc
    return (
        b"DSSEv1 "
        + str(len(type_bytes)).encode("ascii")
        + b" "
        + type_bytes
        + b" "
        + str(len(payload)).encode("ascii")
        + b" "
        + payload
    )


def _decode_base64(value: object, *, context: str) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 262_144:
        raise IntegrityError(f"{context} base64 value is invalid")
    if any(ord(char) > 127 or char.isspace() for char in value):
        raise IntegrityError(f"{context} base64 value is invalid")
    if not re.fullmatch(r"[A-Za-z0-9+/=_-]+", value):
        raise IntegrityError(f"{context} base64 value is invalid")
    unpadded = value.rstrip("=")
    padding = len(value) - len(unpadded)
    if "=" in unpadded or padding > 2:
        raise IntegrityError(f"{context} base64 padding is invalid")
    remainder = len(unpadded) % 4
    if remainder == 1:
        raise IntegrityError(f"{context} base64 length is invalid")
    required_padding = (4 - remainder) % 4
    if padding not in (0, required_padding):
        raise IntegrityError(f"{context} base64 padding is invalid")
    has_standard_alphabet = any(char in "+/" for char in unpadded)
    has_urlsafe_alphabet = any(char in "-_" for char in unpadded)
    if has_standard_alphabet and has_urlsafe_alphabet:
        raise IntegrityError(f"{context} base64 alphabet is mixed")
    padded = unpadded + ("=" * required_padding)
    urlsafe = has_urlsafe_alphabet
    try:
        decoded = base64.b64decode(padded, altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as exc:
        raise IntegrityError(f"{context} base64 value is invalid") from exc
    canonical = (
        base64.urlsafe_b64encode(decoded) if urlsafe else base64.b64encode(decoded)
    ).decode("ascii")
    if canonical.rstrip("=") != unpadded:
        raise IntegrityError(f"{context} base64 encoding is not canonical")
    return decoded


def _encode_base64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _ed25519_add(
    left: tuple[int, int, int, int], right: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    """Add extended Edwards25519 points using complete projective formulas."""
    p = _ED25519_FIELD
    x1, y1, z1, t1 = left
    x2, y2, z2, t2 = right
    a = ((y1 - x1) * (y2 - x2)) % p
    b = ((y1 + x1) * (y2 + x2)) % p
    c = (2 * _ED25519_D * t1 * t2) % p
    d = (2 * z1 * z2) % p
    e = (b - a) % p
    f = (d - c) % p
    g = (d + c) % p
    h = (b + a) % p
    return (e * f % p, g * h % p, f * g % p, e * h % p)


def _ed25519_multiply(
    point: tuple[int, int, int, int], scalar: int
) -> tuple[int, int, int, int]:
    result = (0, 1, 1, 0)
    addend = point
    while scalar:
        if scalar & 1:
            result = _ed25519_add(result, addend)
        addend = _ed25519_add(addend, addend)
        scalar >>= 1
    return result


def _is_valid_ed25519_public_key(public_key_bytes: bytes) -> bool:
    """Require a canonical, non-identity point in the prime-order Ed25519 subgroup.

    This rejects non-canonical point encodings and small-order public keys before
    they are passed to cryptography/OpenSSL for signature verification.
    """
    if len(public_key_bytes) != MAX_PUBLIC_KEY_BYTES:
        return False
    encoded = int.from_bytes(public_key_bytes, "little")
    sign = encoded >> 255
    y = encoded & ((1 << 255) - 1)
    p = _ED25519_FIELD
    if y >= p:
        return False
    y_squared = y * y % p
    numerator = (y_squared - 1) % p
    denominator = (_ED25519_D * y_squared + 1) % p
    if denominator == 0:
        return False
    x_squared = numerator * pow(denominator, p - 2, p) % p
    x = pow(x_squared, (p + 3) // 8, p)
    if x * x % p != x_squared:
        x = x * _ED25519_SQRT_M1 % p
    if x * x % p != x_squared:
        return False
    if (x & 1) != sign:
        x = (-x) % p
    if x == 0 and sign == 1:
        return False

    point = (x, y, 1, x * y % p)
    prime_order_multiple = _ed25519_multiply(point, _ED25519_ORDER)
    if (
        prime_order_multiple[0] % p != 0
        or (prime_order_multiple[1] - prime_order_multiple[2]) % p != 0
    ):
        return False
    cofactor_multiple = _ed25519_multiply(point, 8)
    return not (
        cofactor_multiple[0] % p == 0
        and (cofactor_multiple[1] - cofactor_multiple[2]) % p == 0
    )


def _key_id(public_key_bytes: bytes) -> str:
    if len(public_key_bytes) != MAX_PUBLIC_KEY_BYTES:
        raise ValidationError("Ed25519 public key must contain exactly 32 bytes")
    return "sha256:" + hashlib.sha256(public_key_bytes).hexdigest()


def _load_artifact_bytes(path: Path, artifact_kind: str) -> bytes:
    if artifact_kind not in SUPPORTED_ARTIFACT_KINDS:
        raise ValidationError("Artifact kind must be 'gate-receipt' or 'capsule'")
    maximum = (
        MAX_RECEIPT_BYTES
        if artifact_kind == "gate-receipt"
        else MAX_CAPSULE_ARCHIVE_BYTES
    )
    raw = _read_bounded_file(path, limit=maximum, context=f"{artifact_kind} artifact")
    if not raw:
        raise IntegrityError("Evidence artifact is empty")
    return raw


def _inspect_artifact_bytes(raw: bytes, artifact_kind: str) -> str:
    if artifact_kind == "gate-receipt":
        receipt = _load_verified_gate_receipt_bytes(raw)
        schema_version = receipt.get("schema_version")
    elif artifact_kind == "capsule":
        capsule = load_capsule_bytes(raw)
        schema_version = capsule.manifest.get("schema_version")
    else:
        raise ValidationError("Artifact kind must be 'gate-receipt' or 'capsule'")
    allowed = _ARTIFACT_SCHEMA_VERSIONS[artifact_kind]
    if not isinstance(schema_version, str) or schema_version not in allowed:
        raise IntegrityError(
            "Evidence artifact schema version is not supported for signing"
        )
    return schema_version


def _statement_document(
    *, artifact_kind: str, artifact_schema_version: str, artifact_bytes: bytes
) -> dict[str, object]:
    digest = hashlib.sha256(artifact_bytes).hexdigest()
    return {
        "_type": IN_TOTO_STATEMENT_TYPE,
        "subject": [
            {
                "name": _ARTIFACT_SUBJECT_NAMES[artifact_kind],
                "digest": {"sha256": digest},
            }
        ],
        "predicateType": EVIDENCE_PREDICATE_TYPE,
        "predicate": {
            "artifactKind": artifact_kind,
            "artifactSizeBytes": len(artifact_bytes),
            "artifactSchemaVersion": artifact_schema_version,
            "claimScope": "artifact-integrity-and-signer-authenticity-only",
            "modelCorrectnessClaimed": False,
            "accuracyClaimed": False,
            "trustedTimeClaimed": False,
        },
    }


def _load_private_key(
    path: Path, *, password_env: str | None, environ: Mapping[str, str]
) -> tuple[Any, bytes, str]:
    symbols = _crypto_symbols()
    raw = _read_private_key_file(path)
    if re.match(rb"\A-----BEGIN (?:ENCRYPTED )?PRIVATE KEY-----\r?\n", raw) is None:
        raise ConfigurationError(
            "Ed25519 private key must use unencrypted or encrypted PKCS#8 PEM"
        )
    password: bytes | None = None
    if password_env is not None:
        if not _ENVIRONMENT_NAME_PATTERN.fullmatch(password_env):
            raise ConfigurationError(
                "PEM password environment variable name is invalid"
            )
        value = environ.get(password_env)
        if value is None:
            raise ConfigurationError(
                f"PEM password environment variable {password_env!r} is not set"
            )
        try:
            password = value.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise ConfigurationError("PEM password must be valid UTF-8") from exc
    try:
        private_key = symbols["load_pem_private_key"](raw, password=password)
    except (
        TypeError,
        ValueError,
        symbols["UnsupportedAlgorithm"],
    ) as exc:
        raise ConfigurationError(
            "Could not load Ed25519 private key; check PEM encoding, encryption support and passphrase source"
        ) from exc
    if not isinstance(private_key, symbols["Ed25519PrivateKey"]):
        raise ConfigurationError("Only Ed25519 PKCS#8 private keys are supported")
    public_key_bytes = private_key.public_key().public_bytes(
        symbols["Encoding"].Raw, symbols["PublicFormat"].Raw
    )
    return private_key, public_key_bytes, _key_id(public_key_bytes)


@dataclass(frozen=True, slots=True)
class _TrustedKey:
    keyid: str
    public_key_bytes: bytes
    algorithm: str
    status: str
    artifact_kinds: tuple[str, ...]


def _parse_trust_policy(document: object) -> tuple[int, tuple[_TrustedKey, ...]]:
    if not isinstance(document, dict) or set(document) != {
        "schema_version",
        "threshold",
        "keys",
    }:
        raise IntegrityError("Signature trust policy has unknown or missing fields")
    if document.get("schema_version") != SIGNATURE_TRUST_SCHEMA:
        raise IntegrityError("Signature trust policy schema version is not supported")
    threshold = document.get("threshold")
    raw_keys = document.get("keys")
    if type(threshold) is not int or not 1 <= threshold <= MAX_TRUST_KEYS:
        raise IntegrityError("Signature trust policy threshold is invalid")
    if not isinstance(raw_keys, list) or not 1 <= len(raw_keys) <= MAX_TRUST_KEYS:
        raise IntegrityError("Signature trust policy must contain 1 to 64 keys")
    keys: list[_TrustedKey] = []
    seen_ids: set[str] = set()
    seen_public_keys: set[bytes] = set()
    for raw_key in raw_keys:
        expected_fields = {
            "keyid",
            "algorithm",
            "public_key",
            "status",
            "artifact_kinds",
        }
        if not isinstance(raw_key, dict) or set(raw_key) != expected_fields:
            raise IntegrityError("Signature trust key has unknown or missing fields")
        keyid = raw_key["keyid"]
        if not isinstance(keyid, str) or not _KEY_ID_PATTERN.fullmatch(keyid):
            raise IntegrityError("Signature trust key ID is invalid")
        if keyid in seen_ids:
            raise IntegrityError("Signature trust policy contains a duplicate key ID")
        if raw_key["algorithm"] != "ed25519":
            raise IntegrityError(
                "Signature trust policy contains an unsupported algorithm"
            )
        status = raw_key["status"]
        if not isinstance(status, str) or status not in {"active", "revoked"}:
            raise IntegrityError("Signature trust key status is invalid")
        artifact_kinds = raw_key["artifact_kinds"]
        if (
            not isinstance(artifact_kinds, list)
            or not artifact_kinds
            or any(
                not isinstance(item, str) or item not in SUPPORTED_ARTIFACT_KINDS
                for item in artifact_kinds
            )
            or len(artifact_kinds) != len(set(artifact_kinds))
        ):
            raise IntegrityError("Signature trust key artifact_kinds is invalid")
        encoded_public_key = raw_key["public_key"]
        if not isinstance(encoded_public_key, str) or not re.fullmatch(
            r"[A-Za-z0-9+/]{43}=", encoded_public_key
        ):
            raise IntegrityError(
                "Trust public key must use canonical padded standard base64"
            )
        public_key_bytes = _decode_base64(
            encoded_public_key, context="Trust public key"
        )
        if len(public_key_bytes) != MAX_PUBLIC_KEY_BYTES:
            raise IntegrityError(
                "Ed25519 trust public key must contain exactly 32 bytes"
            )
        if not _is_valid_ed25519_public_key(public_key_bytes):
            raise IntegrityError(
                "Ed25519 trust public key must be a canonical non-identity point in the prime-order subgroup"
            )
        if _key_id(public_key_bytes) != keyid:
            raise IntegrityError("Signature trust key ID does not match its public key")
        if public_key_bytes in seen_public_keys:
            raise IntegrityError(
                "Signature trust policy contains duplicate public key material"
            )
        seen_ids.add(keyid)
        seen_public_keys.add(public_key_bytes)
        keys.append(
            _TrustedKey(
                keyid=keyid,
                public_key_bytes=public_key_bytes,
                algorithm="ed25519",
                status=status,
                artifact_kinds=tuple(cast(list[str], artifact_kinds)),
            )
        )
    return threshold, tuple(keys)


def _validate_statement(
    payload: bytes,
    *,
    artifact_kind: str,
    artifact_schema_version: str,
    artifact_bytes: bytes,
) -> None:
    if len(payload) > MAX_STATEMENT_BYTES:
        raise IntegrityError("in-toto Statement exceeds its size limit")
    document = _strict_json(payload, context="in-toto Statement")
    if not isinstance(document, dict):
        raise IntegrityError("in-toto Statement root must be an object")
    if document.get("_type") != IN_TOTO_STATEMENT_TYPE:
        raise IntegrityError("in-toto Statement _type is not supported")
    if document.get("predicateType") != EVIDENCE_PREDICATE_TYPE:
        raise IntegrityError("in-toto Statement predicateType is not supported")
    subject = document.get("subject")
    if (
        not isinstance(subject, list)
        or len(subject) != 1
        or not isinstance(subject[0], dict)
    ):
        raise IntegrityError("in-toto Statement must identify exactly one subject")
    subject_item = subject[0]
    if subject_item.get("name") != _ARTIFACT_SUBJECT_NAMES[artifact_kind]:
        raise IntegrityError(
            "in-toto Statement subject name does not match the artifact kind"
        )
    digest = subject_item.get("digest")
    if not isinstance(digest, dict) or set(digest) != {"sha256"}:
        raise IntegrityError(
            "in-toto Statement subject must contain only a SHA-256 digest"
        )
    expected_digest = digest["sha256"]
    actual_digest = hashlib.sha256(artifact_bytes).hexdigest()
    if not isinstance(expected_digest, str) or expected_digest != actual_digest:
        raise IntegrityError(
            "Signed subject SHA-256 does not match the exact artifact bytes"
        )
    predicate = document.get("predicate")
    expected_predicate_keys = {
        "artifactKind",
        "artifactSizeBytes",
        "artifactSchemaVersion",
        "claimScope",
        "modelCorrectnessClaimed",
        "accuracyClaimed",
        "trustedTimeClaimed",
    }
    if not isinstance(predicate, dict) or set(predicate) != expected_predicate_keys:
        raise IntegrityError(
            "InferSeal in-toto predicate has unknown or missing fields"
        )
    if predicate["artifactKind"] != artifact_kind:
        raise IntegrityError("Signed predicate artifact kind does not match")
    if type(predicate["artifactSizeBytes"]) is not int or predicate[
        "artifactSizeBytes"
    ] != len(artifact_bytes):
        raise IntegrityError(
            "Signed subject size does not match the exact artifact bytes"
        )
    if predicate["artifactSchemaVersion"] != artifact_schema_version:
        raise IntegrityError(
            "Signed artifact schema version does not match the artifact"
        )
    if predicate["claimScope"] != "artifact-integrity-and-signer-authenticity-only":
        raise IntegrityError("Signed predicate claim scope is not supported")
    for key in ("modelCorrectnessClaimed", "accuracyClaimed", "trustedTimeClaimed"):
        if predicate[key] is not False:
            raise IntegrityError(
                "Signed predicate must not make unsupported assurance claims"
            )


@dataclass(frozen=True, slots=True)
class SignatureOperationReport:
    """Safe signing/verification result; contains no artifact or secret material."""

    operation: str
    artifact_kind: str
    artifact_schema_version: str
    artifact_sha256: str
    artifact_size_bytes: int
    signature_count: int
    signature_key_ids: tuple[str, ...] = ()
    verified_key_ids: tuple[str, ...] = ()
    threshold: int | None = None
    distinct_trusted_key_count: int | None = None
    sidecar_written: bool | None = None

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "schema_version": SIGNATURE_OPERATION_REPORT_SCHEMA,
            "operation": self.operation,
            "outcome": "PASS",
            "artifact_kind": self.artifact_kind,
            "artifact_schema_version": self.artifact_schema_version,
            "artifact_sha256": self.artifact_sha256,
            "artifact_size_bytes": self.artifact_size_bytes,
            "payload_type": DSSE_PAYLOAD_TYPE,
            "signature_count": self.signature_count,
            "endpoint_contacted": False,
            "model_correctness_claimed": False,
            "accuracy_claimed": False,
            "trusted_time_claimed": False,
        }
        if self.signature_key_ids:
            value["signature_key_ids"] = list(self.signature_key_ids)
        if self.verified_key_ids:
            value["verified_key_ids"] = list(self.verified_key_ids)
        if self.threshold is not None:
            value["threshold"] = self.threshold
        if self.distinct_trusted_key_count is not None:
            value["distinct_trusted_key_count"] = self.distinct_trusted_key_count
        if self.sidecar_written is not None:
            value["sidecar_written"] = self.sidecar_written
        return value


def sign_evidence_artifact(
    artifact_path: Path,
    *,
    artifact_kind: str,
    private_key_paths: Sequence[Path],
    output_path: Path,
    password_env: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> SignatureOperationReport:
    """Validate and sign one immutable receipt/capsule into a detached DSSE sidecar."""
    if not 1 <= len(private_key_paths) <= MAX_SIGNATURES:
        raise ValidationError("Sign requires between 1 and 64 Ed25519 private keys")
    artifact_bytes = _load_artifact_bytes(artifact_path, artifact_kind)
    artifact_schema_version = _inspect_artifact_bytes(artifact_bytes, artifact_kind)
    environment = os.environ if environ is None else environ
    payload = canonical_json_bytes(
        _statement_document(
            artifact_kind=artifact_kind,
            artifact_schema_version=artifact_schema_version,
            artifact_bytes=artifact_bytes,
        )
    )
    if len(payload) > MAX_STATEMENT_BYTES:
        raise ValidationError("in-toto Statement exceeds its size limit")
    pae = dsse_pae(DSSE_PAYLOAD_TYPE, payload)
    signatures: list[dict[str, str]] = []
    key_ids: list[str] = []
    seen_public_keys: set[bytes] = set()
    for path in private_key_paths:
        private_key, public_key_bytes, keyid = _load_private_key(
            path, password_env=password_env, environ=environment
        )
        if public_key_bytes in seen_public_keys:
            raise ConfigurationError(
                "The same Ed25519 private key was supplied more than once"
            )
        signature = private_key.sign(pae)
        if len(signature) != ED25519_SIGNATURE_BYTES:
            raise ConfigurationError(
                "Ed25519 implementation returned an invalid signature length"
            )
        seen_public_keys.add(public_key_bytes)
        key_ids.append(keyid)
        signatures.append({"keyid": keyid, "sig": _encode_base64(signature)})
    envelope = {
        "payloadType": DSSE_PAYLOAD_TYPE,
        "payload": _encode_base64(payload),
        "signatures": signatures,
    }
    write_json_report(output_path, envelope)
    return SignatureOperationReport(
        operation="sign",
        artifact_kind=artifact_kind,
        artifact_schema_version=artifact_schema_version,
        artifact_sha256=hashlib.sha256(artifact_bytes).hexdigest(),
        artifact_size_bytes=len(artifact_bytes),
        signature_count=len(signatures),
        signature_key_ids=tuple(key_ids),
        sidecar_written=True,
    )


def verify_evidence_signature(
    artifact_path: Path,
    *,
    artifact_kind: str,
    signature_path: Path,
    trust_policy_path: Path,
) -> SignatureOperationReport:
    """Verify DSSE/in-toto signatures and the underlying artifact from exact byte buffers."""
    artifact_bytes = _load_artifact_bytes(artifact_path, artifact_kind)
    envelope_bytes = _read_bounded_file(
        signature_path, limit=MAX_ENVELOPE_BYTES, context="DSSE signature envelope"
    )
    trust_bytes = _read_bounded_file(
        trust_policy_path,
        limit=MAX_TRUST_POLICY_BYTES,
        context="signature trust policy",
    )
    envelope = _strict_json(envelope_bytes, context="DSSE signature envelope")
    if not isinstance(envelope, dict) or set(envelope) != {
        "payloadType",
        "payload",
        "signatures",
    }:
        raise IntegrityError("DSSE envelope has unknown or missing fields")
    if envelope["payloadType"] != DSSE_PAYLOAD_TYPE:
        raise IntegrityError("DSSE payloadType is not the supported in-toto media type")
    payload = _decode_base64(envelope["payload"], context="DSSE payload")
    if len(payload) > MAX_STATEMENT_BYTES:
        raise IntegrityError("DSSE payload exceeds the in-toto Statement size limit")
    raw_signatures = envelope["signatures"]
    if (
        not isinstance(raw_signatures, list)
        or not 1 <= len(raw_signatures) <= MAX_SIGNATURES
    ):
        raise IntegrityError("DSSE envelope must contain 1 to 64 signatures")
    for signature in raw_signatures:
        if not isinstance(signature, dict) or set(signature) != {"keyid", "sig"}:
            raise IntegrityError("DSSE signature entry has unknown or missing fields")
        if (
            not isinstance(signature["keyid"], str)
            or not signature["keyid"]
            or len(signature["keyid"]) > 256
        ):
            raise IntegrityError("DSSE signature keyid is invalid")

    trust_document = _strict_json(trust_bytes, context="signature trust policy")
    threshold, trusted_keys = _parse_trust_policy(trust_document)
    eligible_keys = tuple(
        key
        for key in trusted_keys
        if key.status == "active" and artifact_kind in key.artifact_kinds
    )
    if threshold > len(eligible_keys):
        raise ConfigurationError(
            "Signature trust threshold cannot be met by active keys authorized for this artifact kind"
        )

    symbols = _crypto_symbols()
    pae = dsse_pae(DSSE_PAYLOAD_TYPE, payload)
    verified: dict[str, bytes] = {}
    for signature_entry in raw_signatures:
        signature_bytes = _decode_base64(
            signature_entry["sig"], context="DSSE signature"
        )
        if len(signature_bytes) != ED25519_SIGNATURE_BYTES:
            raise IntegrityError("Ed25519 signature must contain exactly 64 bytes")
        # keyid can narrow the candidate set, but cryptographic verification against
        # an independently supplied trust key is the only trust decision.
        hinted = tuple(
            key for key in eligible_keys if key.keyid == signature_entry["keyid"]
        )
        candidates = hinted + tuple(key for key in eligible_keys if key not in hinted)
        for key in candidates:
            try:
                public_key = symbols["Ed25519PublicKey"].from_public_bytes(
                    key.public_key_bytes
                )
                public_key.verify(signature_bytes, pae)
            except symbols["InvalidSignature"]:
                continue
            verified[key.keyid] = key.public_key_bytes
            break

    distinct_count = len(set(verified.values()))
    if distinct_count < threshold:
        raise IntegrityError(
            "DSSE signature threshold was not met by distinct trusted public keys"
        )

    artifact_schema_version = _inspect_artifact_bytes(artifact_bytes, artifact_kind)
    _validate_statement(
        payload,
        artifact_kind=artifact_kind,
        artifact_schema_version=artifact_schema_version,
        artifact_bytes=artifact_bytes,
    )
    verified_key_ids = tuple(sorted(verified))
    return SignatureOperationReport(
        operation="verify",
        artifact_kind=artifact_kind,
        artifact_schema_version=artifact_schema_version,
        artifact_sha256=hashlib.sha256(artifact_bytes).hexdigest(),
        artifact_size_bytes=len(artifact_bytes),
        signature_count=len(raw_signatures),
        verified_key_ids=verified_key_ids,
        threshold=threshold,
        distinct_trusted_key_count=distinct_count,
    )
