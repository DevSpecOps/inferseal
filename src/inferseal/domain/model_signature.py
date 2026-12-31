"""Normalized model input/output signature values."""

from __future__ import annotations

from dataclasses import dataclass

from inferseal.domain.errors import ValidationError
from inferseal.domain.tensors import TensorMetadata


def _validate_optional_identity(value: str | None, field_name: str) -> None:
    if value is not None:
        if (
            not isinstance(value, str)
            or not value
            or value.strip() != value
            or any(ord(character) < 32 or ord(character) == 127 for character in value)
        ):
            raise ValidationError(
                f"{field_name} must be None or a non-empty trimmed string"
            )
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise ValidationError(f"{field_name} must be valid Unicode") from exc


@dataclass(frozen=True, slots=True)
class ModelSignature:
    """Model identity and ordered input/output tensor declarations."""

    model_name: str
    inputs: tuple[TensorMetadata, ...]
    outputs: tuple[TensorMetadata, ...]
    model_version: str | None = None
    platform: str | None = None

    def __post_init__(self) -> None:
        _validate_optional_identity(self.model_name, "Model name")
        if self.model_name is None:
            raise ValidationError("Model name is required")
        _validate_optional_identity(self.model_version, "Model version")
        _validate_optional_identity(self.platform, "Model platform")
        inputs = tuple(self.inputs)
        outputs = tuple(self.outputs)
        if not inputs or not outputs:
            raise ValidationError(
                "Model signature must declare at least one input and output"
            )
        if any(not isinstance(item, TensorMetadata) for item in (*inputs, *outputs)):
            raise ValidationError(
                "Model signature tensors must be TensorMetadata values"
            )
        for direction, tensors in (("input", inputs), ("output", outputs)):
            names = tuple(item.name for item in tensors)
            if len(names) != len(set(names)):
                raise ValidationError(
                    f"Model signature contains duplicate {direction} tensor names"
                )
        object.__setattr__(self, "inputs", inputs)
        object.__setattr__(self, "outputs", outputs)

    def to_dict(self) -> dict[str, object]:
        """Return a fresh representation suitable for canonical JSON."""
        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "platform": self.platform,
            "inputs": [
                {
                    "name": item.name,
                    "datatype": item.datatype,
                    "shape": list(item.shape),
                }
                for item in self.inputs
            ],
            "outputs": [
                {
                    "name": item.name,
                    "datatype": item.datatype,
                    "shape": list(item.shape),
                }
                for item in self.outputs
            ],
        }
