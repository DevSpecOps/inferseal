"""DSSE/in-toto detached Ed25519 signature tests for immutable evidence artifacts."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("cryptography")

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jsonschema import Draft202012Validator

from inferseal.application.contract_lock import build_contract_lock
from inferseal.application.gate import run_gate
from inferseal.configuration.target import BinaryTargetConfig, TargetConfig
from inferseal.domain.errors import (
    ConfigurationError,
    IntegrityError,
    UnsupportedCapabilityError,
    ValidationError,
)
from inferseal.domain.model_signature import ModelSignature, TensorMetadata
from inferseal.domain.policy import Policy
from inferseal.domain.tensors import TensorPayload
from inferseal.domain.test_cases import TestCase as InferenceTestCase
from inferseal.evidence.capsule import export_capsule
from inferseal.evidence.report_writer import write_json_report
from inferseal.evidence.signatures import (
    DSSE_PAYLOAD_TYPE,
    _decode_base64,
    _is_valid_ed25519_public_key,
    _key_id,
    _parse_trust_policy,
    _read_bounded_file,
    _read_private_key_file,
    _strict_json,
    dsse_pae,
    sign_evidence_artifact,
    verify_evidence_signature,
)
from tests.schema_assertions import assert_schema_valid

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "src" / "inferseal" / "schemas"


def _gate_receipt(path: Path, *, binary: bool = False) -> None:
    target = (
        BinaryTargetConfig(
            base_url="http://127.0.0.1:1",
            model_name="signing-fixture",
            connect_timeout_seconds=0.1,
            read_timeout_seconds=0.1,
        )
        if binary
        else TargetConfig(
            base_url="http://127.0.0.1:9000", model_name="signing-fixture"
        )
    )
    report = run_gate(
        target,
        Policy(policy_id="signing-fixture", required_checks=("unsupported.future",)),
    )
    write_json_report(path, report.to_receipt())


def _capsule(path: Path) -> None:
    signature = ModelSignature(
        model_name="signing-fixture",
        platform="onnxruntime_onnx",
        inputs=(TensorMetadata("x", "FP32", (1,)),),
        outputs=(TensorMetadata("y", "FP32", (1,)),),
    )
    case = InferenceTestCase(
        case_id="signing-case",
        inputs=(TensorPayload("x", "FP32", (1,), (1.0,)),),
        expected_outputs=(TensorPayload("y", "FP32", (1,), (2.0,)),),
    )
    export_capsule(
        path,
        suite=(case,),
        case_ids=(case.case_id,),
        policy=Policy(policy_id="signing-capsule", required_checks=("golden.suite",)),
        contract_lock=build_contract_lock(signature),
    )


class SignatureFixture:
    def __init__(self, directory: Path, count: int = 2) -> None:
        self.directory = directory
        self.private_paths: list[Path] = []
        self.public_documents: list[dict[str, str]] = []
        self.private_keys: list[Ed25519PrivateKey] = []
        for index in range(count):
            private = Ed25519PrivateKey.generate()
            self.private_keys.append(private)
            private_path = directory / f"signer-{index}.pem"
            pem = private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
            private_path.write_bytes(pem)
            if os.name != "nt":
                private_path.chmod(0o600)
            self.private_paths.append(private_path)
            public = private.public_key().public_bytes(
                serialization.Encoding.Raw,
                serialization.PublicFormat.Raw,
            )
            self.public_documents.append(
                {
                    "keyid": _key_id(public),
                    "algorithm": "ed25519",
                    "public_key": base64.b64encode(public).decode("ascii"),
                    "status": "active",
                    "artifact_kinds": ["gate-receipt", "capsule"],
                }
            )

    def write_trust(self, path: Path, *, threshold: int = 1, keys=None) -> Path:
        path.unlink(missing_ok=True)
        write_json_report(
            path,
            {
                "schema_version": "inferseal.signature-trust.v1",
                "threshold": threshold,
                "keys": self.public_documents if keys is None else keys,
            },
        )
        return path


class DSSEEncodingTests(unittest.TestCase):
    def test_pae_uses_utf8_byte_lengths_and_exact_payload_bytes(self) -> None:
        payload_type = "http://example.com/HelloWorld"
        payload = b"hello world"
        self.assertEqual(
            dsse_pae(payload_type, payload),
            b"DSSEv1 29 http://example.com/HelloWorld 11 hello world",
        )

    def test_pae_counts_utf8_bytes_not_unicode_code_points(self) -> None:
        payload_type = "application/vnd.example/\N{SNOWMAN}"
        payload = "\N{SNOWMAN}".encode("utf-8")
        encoded_type = payload_type.encode("utf-8")
        self.assertEqual(
            dsse_pae(payload_type, payload),
            b"DSSEv1 "
            + str(len(encoded_type)).encode("ascii")
            + b" "
            + encoded_type
            + b" 3 "
            + payload,
        )

    def test_pae_rejects_non_string_type_or_non_byte_payload(self) -> None:
        for payload_type, payload in (("", b"x"), ("application/example", "x")):
            with (
                self.subTest(payload_type=payload_type, payload=payload),
                self.assertRaises(ValidationError),
            ):
                dsse_pae(payload_type, payload)  # type: ignore[arg-type]


class StrictInputTests(unittest.TestCase):
    def test_base64_accepts_canonical_padded_and_unpadded_standard_or_url_safe(
        self,
    ) -> None:
        self.assertEqual(_decode_base64("YQ==", context="test"), b"a")
        self.assertEqual(_decode_base64("YQ", context="test"), b"a")
        self.assertEqual(_decode_base64("_w", context="test"), b"\xff")
        self.assertEqual(_decode_base64("/w==", context="test"), b"\xff")

    def test_base64_rejects_excess_padding_mixed_alphabet_and_noncanonical_pad_bits(
        self,
    ) -> None:
        for value in ("YQ===", "Y=Q=", "YQ+_", "YR=="):
            with self.subTest(value=value), self.assertRaises(IntegrityError):
                _decode_base64(value, context="test")

    def test_ed25519_trust_keys_must_be_canonical_non_identity_prime_order_points(
        self,
    ) -> None:
        valid_bytes = (
            Ed25519PrivateKey.generate()
            .public_key()
            .public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        )
        self.assertTrue(_is_valid_ed25519_public_key(valid_bytes))
        rfc8032_public_key = bytes.fromhex(
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
        )
        self.assertTrue(_is_valid_ed25519_public_key(rfc8032_public_key))
        small_order_encodings = (
            bytes(32),
            b"\x01" + bytes(31),
            bytes.fromhex("ec" + "ff" * 30 + "7f"),
        )
        for encoded in small_order_encodings:
            with self.subTest(encoded=encoded.hex()):
                self.assertFalse(_is_valid_ed25519_public_key(encoded))
        noncanonical_y = ((1 << 255) - 19).to_bytes(32, "little")
        self.assertFalse(_is_valid_ed25519_public_key(noncanonical_y))

    def test_checked_in_trust_example_has_valid_public_key_material(self) -> None:
        example = (
            Path(__file__).resolve().parents[1]
            / "docs"
            / "examples"
            / "signature-trust.json"
        )
        document = _strict_json(example.read_bytes(), context="signature trust example")
        threshold, keys = _parse_trust_policy(document)
        self.assertEqual(threshold, 1)
        self.assertEqual(len(keys), 1)
        self.assertEqual(keys[0].algorithm, "ed25519")

    def test_trust_policy_rejects_small_order_public_keys_even_with_matching_fingerprint(
        self,
    ) -> None:
        small_order = bytes(32)
        key = {
            "keyid": _key_id(small_order),
            "algorithm": "ed25519",
            "public_key": base64.b64encode(small_order).decode("ascii"),
            "status": "active",
            "artifact_kinds": ["gate-receipt"],
        }
        with self.assertRaisesRegex(IntegrityError, "prime-order subgroup"):
            _parse_trust_policy(
                {
                    "schema_version": "inferseal.signature-trust.v1",
                    "threshold": 1,
                    "keys": [key],
                }
            )

    def test_strict_json_rejects_duplicate_keys_bom_and_overflowing_float(self) -> None:
        for raw in (
            b'{"schema_version":"one","schema_version":"two"}',
            b"\xef\xbb\xbf{}",
            b'{"number":1e9999}',
            b'{"number":NaN}',
        ):
            with self.subTest(raw=raw), self.assertRaises(IntegrityError):
                _strict_json(raw, context="test document")

    def test_bounded_file_reader_rejects_oversize_without_unbounded_read_bytes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-bounded-read-") as temp:
            path = Path(temp) / "oversized.bin"
            path.write_bytes(b"0123456789")
            with patch.object(
                Path, "read_bytes", side_effect=AssertionError("unbounded read")
            ):
                with self.assertRaisesRegex(IntegrityError, "exceeds the 4-byte limit"):
                    _read_bounded_file(path, limit=4, context="test input")

    @unittest.skipIf(os.name == "nt", "POSIX symlink race semantics")
    def test_private_key_reader_detects_path_replaced_after_open(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-private-race-") as temp:
            directory = Path(temp)
            key_path = directory / "private.pem"
            moved_path = directory / "private-original.pem"
            target_path = directory / "other.pem"
            key_path.write_bytes(b"private-key-bytes")
            target_path.write_bytes(b"attacker-selected-target")
            key_path.chmod(0o600)
            target_path.chmod(0o600)
            original_open = os.open

            def open_then_replace(path_arg, flags, *args, **kwargs):
                descriptor = original_open(path_arg, flags, *args, **kwargs)
                if Path(path_arg) == key_path:
                    os.replace(key_path, moved_path)
                    key_path.symlink_to(target_path)
                return descriptor

            with patch(
                "inferseal.evidence.signatures.os.open", side_effect=open_then_replace
            ):
                with self.assertRaisesRegex(
                    ConfigurationError, "regular non-symbolic-link file"
                ):
                    _read_private_key_file(key_path)

    @unittest.skipIf(os.name == "nt", "POSIX private-key permission/symlink semantics")
    def test_private_key_reader_rejects_symlink_and_insecure_mode(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inferseal-private-path-") as temp:
            directory = Path(temp)
            target = directory / "target.pem"
            target.write_bytes(b"not a real key")
            target.chmod(0o600)
            link = directory / "linked.pem"
            link.symlink_to(target)
            with self.assertRaisesRegex(ConfigurationError, "symbolic link"):
                _read_private_key_file(link)
            target.chmod(0o644)
            with self.assertRaisesRegex(
                ConfigurationError, "group- or world-accessible"
            ):
                _read_private_key_file(target)


class DetachedSignatureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="inferseal-signature-")
        self.root = Path(self.temporary.name)
        self.fixture = SignatureFixture(self.root)
        self.receipt_path = self.root / "receipt.json"
        _gate_receipt(self.receipt_path)
        self.trust_path = self.fixture.write_trust(self.root / "trust.json")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _sign(self, artifact_path: Path | None = None, *, keys=None, sidecar=None):
        return sign_evidence_artifact(
            self.receipt_path if artifact_path is None else artifact_path,
            artifact_kind="gate-receipt",
            private_key_paths=self.fixture.private_paths if keys is None else keys,
            output_path=self.root / "evidence.dsse.json"
            if sidecar is None
            else sidecar,
        )

    def test_sign_and_verify_gate_receipt_v1(self) -> None:
        sidecar = self.root / "receipt.dsse.json"
        signed = self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        verified = verify_evidence_signature(
            self.receipt_path,
            artifact_kind="gate-receipt",
            signature_path=sidecar,
            trust_policy_path=self.trust_path,
        )
        self.assertEqual(signed.artifact_sha256, verified.artifact_sha256)
        self.assertEqual(signed.artifact_size_bytes, self.receipt_path.stat().st_size)
        self.assertEqual(verified.threshold, 1)
        self.assertEqual(verified.distinct_trusted_key_count, 1)
        self.assertEqual(verified.verified_key_ids, signed.signature_key_ids)
        assert_schema_valid(
            self, "signature-operation-report.v1.schema.json", signed.to_dict()
        )
        assert_schema_valid(
            self, "signature-operation-report.v1.schema.json", verified.to_dict()
        )
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        self.assertEqual(envelope["payloadType"], DSSE_PAYLOAD_TYPE)
        self.assertEqual(len(envelope["signatures"]), 1)
        payload = base64.b64decode(envelope["payload"], validate=True)
        signature_bytes = base64.b64decode(
            envelope["signatures"][0]["sig"], validate=True
        )
        self.fixture.private_keys[0].public_key().verify(
            signature_bytes, dsse_pae(envelope["payloadType"], payload)
        )
        statement = json.loads(payload)
        self.assertEqual(statement["_type"], "https://in-toto.io/Statement/v1")
        self.assertEqual(statement["subject"][0]["name"], "inferseal/gate-receipt")
        self.assertEqual(
            statement["subject"][0]["digest"]["sha256"],
            hashlib.sha256(self.receipt_path.read_bytes()).hexdigest(),
        )
        Draft202012Validator(
            json.loads((SCHEMA_DIR / "dsse-envelope.v1.schema.json").read_text())
        ).validate(envelope)
        Draft202012Validator(
            json.loads((SCHEMA_DIR / "in-toto-statement.v1.schema.json").read_text())
        ).validate(statement)

    def test_sign_and_verify_transport_aware_gate_receipt_v2(self) -> None:
        receipt_v2 = self.root / "receipt-v2.json"
        _gate_receipt(receipt_v2, binary=True)
        sidecar = self.root / "receipt-v2.dsse.json"
        signed = sign_evidence_artifact(
            receipt_v2,
            artifact_kind="gate-receipt",
            private_key_paths=(self.fixture.private_paths[0],),
            output_path=sidecar,
        )
        verified = verify_evidence_signature(
            receipt_v2,
            artifact_kind="gate-receipt",
            signature_path=sidecar,
            trust_policy_path=self.trust_path,
        )
        self.assertEqual(signed.artifact_sha256, verified.artifact_sha256)
        self.assertEqual(verified.artifact_schema_version, "inferseal.gate-receipt.v2")

    def test_sign_and_verify_capsule_v1_and_v2(self) -> None:
        for index, binary in enumerate((False, True)):
            with self.subTest(binary=binary):
                artifact_path = self.root / f"capsule-{index}.iscapsule"
                if binary:
                    from inferseal.domain.tensors import BinaryTensorPayload

                    case = InferenceTestCase(
                        case_id="binary-signing-case",
                        inputs=(BinaryTensorPayload("x", "FP16", (1,), (1.0,)),),
                        expected_outputs=(
                            BinaryTensorPayload("y", "FP16", (1,), (2.0,)),
                        ),
                    )
                else:
                    case = InferenceTestCase(
                        case_id="plain-signing-case",
                        inputs=(TensorPayload("x", "FP32", (1,), (1.0,)),),
                        expected_outputs=(TensorPayload("y", "FP32", (1,), (2.0,)),),
                    )
                signature = ModelSignature(
                    model_name="signing-fixture",
                    inputs=(
                        TensorMetadata("x", "FP32" if not binary else "FP16", (1,)),
                    ),
                    outputs=(
                        TensorMetadata("y", "FP32" if not binary else "FP16", (1,)),
                    ),
                )
                export_capsule(
                    artifact_path,
                    suite=(case,),
                    case_ids=(case.case_id,),
                    policy=Policy(
                        policy_id=f"capsule-sign-{index}",
                        required_checks=("golden.suite",),
                    ),
                    contract_lock=build_contract_lock(signature),
                )
                sidecar = self.root / f"capsule-{index}.dsse.json"
                signed = sign_evidence_artifact(
                    artifact_path,
                    artifact_kind="capsule",
                    private_key_paths=self.fixture.private_paths[:1],
                    output_path=sidecar,
                )
                verified = verify_evidence_signature(
                    artifact_path,
                    artifact_kind="capsule",
                    signature_path=sidecar,
                    trust_policy_path=self.trust_path,
                )
                self.assertEqual(signed.artifact_sha256, verified.artifact_sha256)
                self.assertEqual(
                    verified.artifact_schema_version,
                    "inferseal.capsule.v2" if binary else "inferseal.capsule.v1",
                )

    def test_multi_signature_threshold_counts_distinct_public_keys(self) -> None:
        sidecar = self.root / "multi.dsse.json"
        signed = self._sign(sidecar=sidecar, keys=self.fixture.private_paths)
        self.assertEqual(signed.signature_count, 2)
        self.fixture.write_trust(self.trust_path, threshold=2)
        verified = verify_evidence_signature(
            self.receipt_path,
            artifact_kind="gate-receipt",
            signature_path=sidecar,
            trust_policy_path=self.trust_path,
        )
        self.assertEqual(verified.distinct_trusted_key_count, 2)
        self.assertEqual(len(verified.verified_key_ids), 2)

    def test_duplicate_signature_from_one_key_counts_once(self) -> None:
        sidecar = self.root / "duplicate.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        envelope["signatures"].append(dict(envelope["signatures"][0]))
        duplicate_path = self.root / "duplicate-two-entries.dsse.json"
        write_json_report(duplicate_path, envelope)
        self.fixture.write_trust(self.trust_path, threshold=2)
        with self.assertRaisesRegex(IntegrityError, "threshold was not met"):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=duplicate_path,
                trust_policy_path=self.trust_path,
            )

    def test_signature_tamper_payload_type_and_artifact_tamper_fail(self) -> None:
        sidecar = self.root / "tamper.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        original = json.loads(sidecar.read_text(encoding="utf-8"))
        changed_payload = dict(original)
        changed_payload["payload"] = _flip_base64_character(original["payload"])
        payload_path = self.root / "payload-tamper.dsse.json"
        write_json_report(payload_path, changed_payload)
        changed_type = dict(original)
        changed_type["payloadType"] = "application/json"
        type_path = self.root / "type-tamper.dsse.json"
        write_json_report(type_path, changed_type)
        for path in (payload_path, type_path):
            with self.subTest(path=path.name), self.assertRaises(IntegrityError):
                verify_evidence_signature(
                    self.receipt_path,
                    artifact_kind="gate-receipt",
                    signature_path=path,
                    trust_policy_path=self.trust_path,
                )
        original_bytes = self.receipt_path.read_bytes()
        self.receipt_path.write_bytes(
            original_bytes[:-1] + bytes([original_bytes[-1] ^ 1])
        )
        with self.assertRaises(IntegrityError):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=sidecar,
                trust_policy_path=self.trust_path,
            )

    def test_revoked_key_and_unknown_signer_do_not_satisfy_threshold(self) -> None:
        sidecar = self.root / "revoked-key.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        revoked = dict(self.fixture.public_documents[0])
        revoked["status"] = "revoked"
        active_unrelated = dict(self.fixture.public_documents[1])
        self.fixture.write_trust(
            self.trust_path, threshold=1, keys=[revoked, active_unrelated]
        )
        with self.assertRaisesRegex(IntegrityError, "threshold was not met"):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=sidecar,
                trust_policy_path=self.trust_path,
            )

        unknown = (
            Ed25519PrivateKey.generate()
            .public_key()
            .public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        )
        unknown_key = {
            "keyid": _key_id(unknown),
            "algorithm": "ed25519",
            "public_key": base64.b64encode(unknown).decode("ascii"),
            "status": "active",
            "artifact_kinds": ["gate-receipt"],
        }
        self.fixture.write_trust(self.trust_path, threshold=1, keys=[unknown_key])
        with self.assertRaisesRegex(IntegrityError, "threshold was not met"):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=sidecar,
                trust_policy_path=self.trust_path,
            )

    def test_key_authorized_only_for_capsules_cannot_verify_receipt(self) -> None:
        sidecar = self.root / "wrong-kind.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        capsule_only = dict(self.fixture.public_documents[0])
        capsule_only["artifact_kinds"] = ["capsule"]
        self.fixture.write_trust(self.trust_path, threshold=1, keys=[capsule_only])
        with self.assertRaisesRegex(
            ConfigurationError, "cannot be met by active keys authorized"
        ):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=sidecar,
                trust_policy_path=self.trust_path,
            )

    def test_invalid_signature_bytes_never_count_even_with_trusted_keyid(self) -> None:
        sidecar = self.root / "invalid-signature-source.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        envelope["signatures"][0]["sig"] = _flip_base64_character(
            envelope["signatures"][0]["sig"]
        )
        invalid_path = self.root / "invalid-signature.dsse.json"
        write_json_report(invalid_path, envelope)
        with self.assertRaisesRegex(IntegrityError, "threshold was not met"):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=invalid_path,
                trust_policy_path=self.trust_path,
            )

    def test_signed_statement_size_mismatch_is_rejected_after_valid_signature(
        self,
    ) -> None:
        sidecar = self.root / "statement-source.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        statement = json.loads(base64.b64decode(envelope["payload"], validate=True))
        statement["predicate"]["artifactSizeBytes"] += 1
        payload = json.dumps(
            statement, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        signature = self.fixture.private_keys[0].sign(
            dsse_pae(DSSE_PAYLOAD_TYPE, payload)
        )
        envelope["payload"] = base64.b64encode(payload).decode("ascii")
        envelope["signatures"] = [
            {
                "keyid": self.fixture.public_documents[0]["keyid"],
                "sig": base64.b64encode(signature).decode("ascii"),
            }
        ]
        forged_statement_path = self.root / "signed-size-mismatch.dsse.json"
        write_json_report(forged_statement_path, envelope)
        with self.assertRaisesRegex(IntegrityError, "subject size does not match"):
            verify_evidence_signature(
                self.receipt_path,
                artifact_kind="gate-receipt",
                signature_path=forged_statement_path,
                trust_policy_path=self.trust_path,
            )

    def test_keyid_is_only_a_hint_and_not_a_trust_decision(self) -> None:
        sidecar = self.root / "wrong-keyid.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        envelope["signatures"][0]["keyid"] = "sha256:" + "0" * 64
        altered = self.root / "wrong-keyid-hint.dsse.json"
        write_json_report(altered, envelope)
        verified = verify_evidence_signature(
            self.receipt_path,
            artifact_kind="gate-receipt",
            signature_path=altered,
            trust_policy_path=self.trust_path,
        )
        self.assertEqual(verified.distinct_trusted_key_count, 1)
        self.assertEqual(
            verified.verified_key_ids,
            (self.fixture.public_documents[0]["keyid"],),
        )

    def test_urlsafe_base64_envelope_is_accepted(self) -> None:
        sidecar = self.root / "urlsafe.dsse.json"
        self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        envelope = json.loads(sidecar.read_text(encoding="utf-8"))
        envelope["payload"] = (
            envelope["payload"].replace("+", "-").replace("/", "_").rstrip("=")
        )
        for signature in envelope["signatures"]:
            signature["sig"] = (
                signature["sig"].replace("+", "-").replace("/", "_").rstrip("=")
            )
        urlsafe_path = self.root / "urlsafe-no-padding.dsse.json"
        write_json_report(urlsafe_path, envelope)
        result = verify_evidence_signature(
            self.receipt_path,
            artifact_kind="gate-receipt",
            signature_path=urlsafe_path,
            trust_policy_path=self.trust_path,
        )
        self.assertEqual(
            result.outcome
            if hasattr(result, "outcome")
            else result.to_dict()["outcome"],
            "PASS",
        )

    def test_encrypted_private_key_uses_only_named_environment_variable(self) -> None:
        from cryptography.hazmat.primitives.serialization import BestAvailableEncryption

        private = self.fixture.private_keys[0]
        key_path = self.root / "encrypted.pem"
        key_path.write_bytes(
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                BestAvailableEncryption(b"temporary-test-passphrase"),
            )
        )
        if os.name != "nt":
            key_path.chmod(0o600)
        sidecar = self.root / "encrypted.dsse.json"
        result = sign_evidence_artifact(
            self.receipt_path,
            artifact_kind="gate-receipt",
            private_key_paths=(key_path,),
            output_path=sidecar,
            password_env="INFERSEAL_TEST_SIGNING_PASSWORD",
            environ={"INFERSEAL_TEST_SIGNING_PASSWORD": "temporary-test-passphrase"},
        )
        serialized_report = json.dumps(result.to_dict())
        self.assertNotIn("temporary-test-passphrase", serialized_report)
        self.assertNotIn(str(key_path), serialized_report)

    def test_sidecar_is_never_overwritten(self) -> None:
        sidecar = self.root / "already-there.dsse.json"
        sidecar.write_text("operator data", encoding="utf-8")
        with self.assertRaises(ConfigurationError):
            self._sign(sidecar=sidecar, keys=self.fixture.private_paths[:1])
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "operator data")

    def test_missing_optional_extra_returns_install_diagnostic(self) -> None:
        import inferseal.evidence.signatures as signing

        with patch.object(
            signing.importlib,
            "import_module",
            side_effect=ModuleNotFoundError(
                "cryptography missing", name="cryptography"
            ),
        ):
            with self.assertRaisesRegex(
                UnsupportedCapabilityError, r"inferseal\[signing\]"
            ):
                signing._crypto_symbols()

    def test_trust_policy_rejects_wrong_keyid_algorithm_duplicate_and_bad_artifact_kind(
        self,
    ) -> None:
        good = dict(self.fixture.public_documents[0])
        policy = {
            "schema_version": "inferseal.signature-trust.v1",
            "threshold": 1,
            "keys": [good],
        }
        self.assertEqual(_parse_trust_policy(policy)[0], 1)
        cases = []
        bad = dict(good)
        bad["algorithm"] = "rsa"
        cases.append(bad)
        bad = dict(good)
        bad["keyid"] = "sha256:" + "0" * 64
        cases.append(bad)
        bad = dict(good)
        bad["artifact_kinds"] = [["capsule"]]
        cases.append(bad)
        bad = dict(good)
        bad["public_key"] = bad["public_key"].rstrip("=")
        cases.append(bad)
        for key in cases:
            with self.subTest(key=key), self.assertRaises(IntegrityError):
                _parse_trust_policy(
                    {
                        "schema_version": "inferseal.signature-trust.v1",
                        "threshold": 1,
                        "keys": [key],
                    }
                )

    def test_trust_policy_rejects_duplicate_public_key_and_unsatisfiable_threshold(
        self,
    ) -> None:
        first = dict(self.fixture.public_documents[0])
        second = dict(first)
        policy = {
            "schema_version": "inferseal.signature-trust.v1",
            "threshold": 1,
            "keys": [first, second],
        }
        with self.assertRaises(IntegrityError):
            _parse_trust_policy(policy)
        with self.assertRaises(IntegrityError):
            _parse_trust_policy(
                {
                    "schema_version": "inferseal.signature-trust.v1",
                    "threshold": 65,
                    "keys": [first],
                }
            )

    def test_rsa_private_key_is_rejected_without_algorithm_fallback(self) -> None:
        from cryptography.hazmat.primitives.asymmetric import rsa

        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        key_path = self.root / "rsa-private.pem"
        key_path.write_bytes(
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        if os.name != "nt":
            key_path.chmod(0o600)
        with self.assertRaisesRegex(ConfigurationError, "Only Ed25519"):
            sign_evidence_artifact(
                self.receipt_path,
                artifact_kind="gate-receipt",
                private_key_paths=(key_path,),
                output_path=self.root / "rsa.dsse.json",
            )

    def test_openssh_private_key_is_rejected_when_pkcs8_is_required(self) -> None:
        private = Ed25519PrivateKey.generate()
        key_path = self.root / "openssh-private.key"
        key_path.write_bytes(
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.OpenSSH,
                serialization.NoEncryption(),
            )
        )
        if os.name != "nt":
            key_path.chmod(0o600)
        with self.assertRaisesRegex(ConfigurationError, "PKCS#8 PEM"):
            sign_evidence_artifact(
                self.receipt_path,
                artifact_kind="gate-receipt",
                private_key_paths=(key_path,),
                output_path=self.root / "openssh.dsse.json",
            )

    def test_bad_passphrase_and_insecure_private_file_are_rejected(self) -> None:
        from cryptography.hazmat.primitives.serialization import BestAvailableEncryption

        encrypted_path = self.root / "bad-password.pem"
        encrypted_path.write_bytes(
            self.fixture.private_keys[0].private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                BestAvailableEncryption(b"right-password"),
            )
        )
        if os.name != "nt":
            encrypted_path.chmod(0o600)
        with self.assertRaises(ConfigurationError):
            sign_evidence_artifact(
                self.receipt_path,
                artifact_kind="gate-receipt",
                private_key_paths=(encrypted_path,),
                output_path=self.root / "wrong-password.dsse.json",
                password_env="SIGN_PASSWORD",
                environ={"SIGN_PASSWORD": "wrong-password"},
            )
        if os.name != "nt":
            insecure = self.root / "insecure.pem"
            insecure.write_bytes(
                self.fixture.private_keys[0].private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            insecure.chmod(0o644)
            with self.assertRaises(ConfigurationError):
                sign_evidence_artifact(
                    self.receipt_path,
                    artifact_kind="gate-receipt",
                    private_key_paths=(insecure,),
                    output_path=self.root / "insecure.dsse.json",
                )


def _flip_base64_character(value: str) -> str:
    if not value:
        return value
    replacement = "A" if value[0] != "A" else "B"
    return replacement + value[1:]


if __name__ == "__main__":
    unittest.main()
