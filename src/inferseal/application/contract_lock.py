"""Explicit, deterministic contract locks and conservative signature diffs."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from inferseal.domain.errors import ConfigurationError, ValidationError
from inferseal.domain.model_signature import ModelSignature
from inferseal.domain.tensors import TensorMetadata
from inferseal.evidence.canonical_json import (
    CANONICALIZATION_ID,
    canonical_json_bytes,
    canonical_sha256,
)

CONTRACT_LOCK_SCHEMA = "inferseal.contract-lock.v1"
MAX_CONTRACT_LOCK_BYTES = 1_048_576


class ChangeClass(StrEnum):
    """Semantic compatibility of an observed contract change."""

    COMPATIBLE = "compatible"
    ADDITIVE = "additive"
    BREAKING = "breaking"
    UNCLASSIFIED = "unclassified"


@dataclass(frozen=True, slots=True)
class ContractLock:
    """A reviewed model signature and its independently verifiable fingerprint."""

    signature: ModelSignature
    fingerprint: str

    def __post_init__(self) -> None:
        if not isinstance(self.signature, ModelSignature):
            raise ValidationError("Contract lock signature must be a ModelSignature")
        if not isinstance(
            self.fingerprint, str
        ) or self.fingerprint != contract_fingerprint(self.signature):
            raise ValidationError(
                "Contract lock fingerprint does not match its signature"
            )

    def to_dict(self) -> dict[str, object]:
        """Return the complete stable lock document."""
        return {
            "schema_version": CONTRACT_LOCK_SCHEMA,
            "status": "LOCKED",
            "model_signature": canonical_signature_payload(self.signature),
            "fingerprint": {
                "algorithm": "sha256",
                "canonicalization": CANONICALIZATION_ID,
                "value": self.fingerprint,
            },
        }


@dataclass(frozen=True, slots=True)
class ContractDifference:
    """One observable signature change; values contain metadata, not payloads."""

    # The open-ended baseline/candidate values may contain mutable JSON objects.
    # Expose an honest unhashable value-object contract instead of a generated
    # hash method that can fail unpredictably at runtime.
    __hash__ = None  # type: ignore[assignment]

    path: str
    change: str
    classification: ChangeClass
    baseline: object
    candidate: object

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "change": self.change,
            "classification": self.classification.value,
            "baseline": self.baseline,
            "candidate": self.candidate,
        }


@dataclass(frozen=True, slots=True)
class ContractDiff:
    """Complete deterministic comparison between a saved lock and live metadata."""

    # ContractDifference may carry non-hashable JSON metadata values.
    __hash__ = None  # type: ignore[assignment]

    baseline_fingerprint: str
    candidate_fingerprint: str
    differences: tuple[ContractDifference, ...]

    @property
    def classification(self) -> ChangeClass:
        classes = {item.classification for item in self.differences}
        if ChangeClass.BREAKING in classes:
            return ChangeClass.BREAKING
        if ChangeClass.UNCLASSIFIED in classes:
            return ChangeClass.UNCLASSIFIED
        if ChangeClass.ADDITIVE in classes:
            return ChangeClass.ADDITIVE
        return ChangeClass.COMPATIBLE

    @property
    def outcome(self) -> str:
        if self.classification in {ChangeClass.COMPATIBLE, ChangeClass.ADDITIVE}:
            return "PASS"
        if self.classification is ChangeClass.BREAKING:
            return "FAIL"
        return "ERROR"

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": "inferseal.contract-diff.v1",
            "outcome": self.outcome,
            "classification": self.classification.value,
            "baseline_fingerprint": self.baseline_fingerprint,
            "candidate_fingerprint": self.candidate_fingerprint,
            "change_count": len(self.differences),
            "changes": [item.to_dict() for item in self.differences],
        }


def _tensor_metadata_to_dict(tensor: TensorMetadata) -> dict[str, object]:
    return {
        "name": tensor.name,
        "datatype": tensor.datatype,
        "shape": list(tensor.shape),
    }


def canonical_signature_payload(signature: ModelSignature) -> dict[str, object]:
    """Normalize tensor order by name; tensor names, types and dimensions remain exact."""
    return {
        "model_name": signature.model_name,
        "model_version": signature.model_version,
        "platform": signature.platform,
        "inputs": [
            _tensor_metadata_to_dict(item)
            for item in sorted(signature.inputs, key=lambda item: item.name)
        ],
        "outputs": [
            _tensor_metadata_to_dict(item)
            for item in sorted(signature.outputs, key=lambda item: item.name)
        ],
    }


def contract_fingerprint(signature: ModelSignature) -> str:
    """Return a stable SHA-256 fingerprint independent of metadata tensor order."""
    return canonical_sha256(
        {
            "schema_version": CONTRACT_LOCK_SCHEMA,
            "canonicalization": CANONICALIZATION_ID,
            "model_signature": canonical_signature_payload(signature),
        }
    )


def build_contract_lock(signature: ModelSignature) -> ContractLock:
    """Build an immutable lock object from explicitly approved live metadata."""
    return ContractLock(
        signature=signature,
        fingerprint=contract_fingerprint(signature),
    )


def write_contract_lock(path: Path, signature: ModelSignature) -> Path:
    """Create a lock file exclusively; existing files are never overwritten."""
    if not path.parent.exists() or not path.parent.is_dir():
        raise ConfigurationError("Contract lock parent directory must already exist")
    payload = canonical_json_bytes(build_contract_lock(signature).to_dict()) + b"\n"
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ConfigurationError(
            "Contract lock already exists; refusing to overwrite it"
        ) from exc
    except OSError as exc:
        raise ConfigurationError("Could not create contract lock file") from exc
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
        raise ConfigurationError("Could not finish writing contract lock file") from exc
    return path


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise ValueError(f"non-finite number {value} is not permitted")


def _exact_keys(value: dict[str, Any], *, required: set[str], context: str) -> None:
    missing = required - value.keys()
    unknown = value.keys() - required
    if missing:
        raise ConfigurationError(
            f"{context} is missing fields: {', '.join(sorted(missing))}"
        )
    if unknown:
        raise ConfigurationError(
            f"{context} has unknown fields: {', '.join(sorted(unknown))}"
        )


def _signature_from_mapping(value: object) -> ModelSignature:
    if not isinstance(value, dict):
        raise ConfigurationError("Contract lock model_signature must be an object")
    _exact_keys(
        value,
        required={"model_name", "model_version", "platform", "inputs", "outputs"},
        context="Contract lock model_signature",
    )
    tensor_groups: dict[str, tuple[TensorMetadata, ...]] = {}
    for direction in ("inputs", "outputs"):
        raw_tensors = value[direction]
        if not isinstance(raw_tensors, list) or not raw_tensors:
            raise ConfigurationError(
                f"Contract lock model_signature {direction} must be a non-empty array"
            )
        tensors: list[TensorMetadata] = []
        for index, item in enumerate(raw_tensors):
            if not isinstance(item, dict):
                raise ConfigurationError(
                    f"Contract lock {direction}[{index}] must be an object"
                )
            _exact_keys(
                item,
                required={"name", "datatype", "shape"},
                context=f"Contract lock {direction}[{index}]",
            )
            name, datatype, shape = (
                item["name"],
                item["datatype"],
                item["shape"],
            )
            if not isinstance(name, str) or not isinstance(datatype, str):
                raise ConfigurationError(
                    f"Contract lock {direction}[{index}] name/datatype must be strings"
                )
            if not isinstance(shape, list) or any(
                type(dim) is not int for dim in shape
            ):
                raise ConfigurationError(
                    f"Contract lock {direction}[{index}] shape must be an integer array"
                )
            try:
                tensors.append(TensorMetadata(name, datatype, tuple(shape)))
            except ValidationError as exc:
                raise ConfigurationError(
                    f"Contract lock {direction}[{index}] is invalid"
                ) from exc
        tensor_groups[direction] = tuple(tensors)
    model_name = value["model_name"]
    model_version = value["model_version"]
    platform = value["platform"]
    if not isinstance(model_name, str):
        raise ConfigurationError("Contract lock model_name must be a string")
    if model_version is not None and not isinstance(model_version, str):
        raise ConfigurationError("Contract lock model_version must be string or null")
    if platform is not None and not isinstance(platform, str):
        raise ConfigurationError("Contract lock platform must be string or null")
    try:
        return ModelSignature(
            model_name=model_name,
            model_version=model_version,
            platform=platform,
            inputs=tensor_groups["inputs"],
            outputs=tensor_groups["outputs"],
        )
    except ValidationError as exc:
        raise ConfigurationError("Contract lock model signature is invalid") from exc


def load_contract_lock(path: Path) -> ContractLock:
    """Load a bounded, strict lock file and verify its canonical fingerprint."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ConfigurationError("Could not read contract lock file") from exc
    if len(raw) > MAX_CONTRACT_LOCK_BYTES:
        raise ConfigurationError(
            f"Contract lock exceeds {MAX_CONTRACT_LOCK_BYTES} bytes"
        )
    try:
        text = raw.decode("utf-8", errors="strict")
        if text.startswith("\ufeff"):
            raise ValueError("byte-order mark")
        value = json.loads(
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
        raise ConfigurationError("Contract lock is not strict UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise ConfigurationError("Contract lock must be a JSON object")
    _exact_keys(
        value,
        required={"schema_version", "status", "model_signature", "fingerprint"},
        context="Contract lock",
    )
    if value["schema_version"] != CONTRACT_LOCK_SCHEMA or value["status"] != "LOCKED":
        raise ConfigurationError("Contract lock schema_version/status is unsupported")
    fingerprint = value["fingerprint"]
    if not isinstance(fingerprint, dict):
        raise ConfigurationError("Contract lock fingerprint must be an object")
    _exact_keys(
        fingerprint,
        required={"algorithm", "canonicalization", "value"},
        context="Contract lock fingerprint",
    )
    if (
        fingerprint["algorithm"] != "sha256"
        or fingerprint["canonicalization"] != CANONICALIZATION_ID
        or not isinstance(fingerprint["value"], str)
        or len(fingerprint["value"]) != 64
        or any(char not in "0123456789abcdef" for char in fingerprint["value"])
    ):
        raise ConfigurationError("Contract lock fingerprint metadata is invalid")
    signature = _signature_from_mapping(value["model_signature"])
    expected = contract_fingerprint(signature)
    if fingerprint["value"] != expected:
        raise ConfigurationError("Contract lock fingerprint does not match its content")
    return ContractLock(signature=signature, fingerprint=expected)


def _classify_tensor_changes(
    *, direction: str, baseline: TensorMetadata, candidate: TensorMetadata
) -> list[ContractDifference]:
    differences: list[ContractDifference] = []
    prefix = f"{direction}.{baseline.name}"
    if baseline.datatype != candidate.datatype:
        differences.append(
            ContractDifference(
                f"{prefix}.datatype",
                "datatype_changed",
                ChangeClass.BREAKING,
                baseline.datatype,
                candidate.datatype,
            )
        )
    if len(baseline.shape) != len(candidate.shape):
        differences.append(
            ContractDifference(
                f"{prefix}.rank",
                "rank_changed",
                ChangeClass.BREAKING,
                len(baseline.shape),
                len(candidate.shape),
            )
        )
    else:
        for index, (old_dim, new_dim) in enumerate(
            zip(baseline.shape, candidate.shape, strict=True)
        ):
            if old_dim == new_dim:
                continue
            classification = (
                ChangeClass.BREAKING
                if old_dim == -1 or new_dim != -1
                else ChangeClass.COMPATIBLE
            )
            differences.append(
                ContractDifference(
                    f"{prefix}.shape[{index}]",
                    "dimension_narrowed"
                    if classification is ChangeClass.BREAKING
                    else "dimension_widened",
                    classification,
                    old_dim,
                    new_dim,
                )
            )
    return differences


def diff_contract(lock: ContractLock, live_signature: ModelSignature) -> ContractDiff:
    """Compare a live signature to a saved lock using conservative rules."""
    baseline = lock.signature
    differences: list[ContractDifference] = []
    for field in ("model_name", "model_version", "platform"):
        old_value = getattr(baseline, field)
        new_value = getattr(live_signature, field)
        if old_value != new_value:
            differences.append(
                ContractDifference(
                    f"model.{field}",
                    "model_identity_changed",
                    ChangeClass.UNCLASSIFIED,
                    old_value,
                    new_value,
                )
            )
    for direction in ("inputs", "outputs"):
        old_tensors = {item.name: item for item in getattr(baseline, direction)}
        new_tensors = {item.name: item for item in getattr(live_signature, direction)}
        for name in sorted(old_tensors.keys() - new_tensors.keys()):
            classification = ChangeClass.BREAKING
            differences.append(
                ContractDifference(
                    f"{direction}.{name}",
                    "tensor_removed",
                    classification,
                    _tensor_metadata_to_dict(old_tensors[name]),
                    None,
                )
            )
        for name in sorted(new_tensors.keys() - old_tensors.keys()):
            classification = (
                ChangeClass.BREAKING if direction == "inputs" else ChangeClass.ADDITIVE
            )
            differences.append(
                ContractDifference(
                    f"{direction}.{name}",
                    "tensor_added",
                    classification,
                    None,
                    _tensor_metadata_to_dict(new_tensors[name]),
                )
            )
        for name in sorted(old_tensors.keys() & new_tensors.keys()):
            differences.extend(
                _classify_tensor_changes(
                    direction=direction,
                    baseline=old_tensors[name],
                    candidate=new_tensors[name],
                )
            )
    differences.sort(key=lambda item: (item.path, item.change))
    return ContractDiff(
        baseline_fingerprint=lock.fingerprint,
        candidate_fingerprint=contract_fingerprint(live_signature),
        differences=tuple(differences),
    )
