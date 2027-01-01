"""Target configuration model and strict JSON loader."""

from __future__ import annotations

import ipaddress
import math
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

from inferseal.configuration.common import (
    load_json_object,
    require_exact_keys,
    require_integer,
    require_number,
    require_string,
)
from inferseal.domain.errors import ConfigurationError, ValidationError

TARGET_SCHEMA = "inferseal.target.v1"
TARGET_SCHEMA_V2 = "inferseal.target.v2"
_AUTH_ENV_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def _is_loopback(hostname: str) -> bool:
    if hostname.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _normalize_base_url(value: str, auth_env: str | None) -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError("Target base_url must be a non-empty URL string")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValidationError("Target base_url must be valid Unicode") from exc
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValidationError("Target base_url must not contain control characters")
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValidationError("Target base_url is malformed") from exc
    if parsed.scheme not in {"https", "http"} or not hostname:
        raise ValidationError("Target base_url must be an absolute HTTP or HTTPS URL")
    if any(character.isspace() for character in hostname):
        raise ValidationError("Target base_url hostname must not contain whitespace")
    if port == 0:
        raise ValidationError("Target base_url port must be between 1 and 65535")
    if parsed.username is not None or parsed.password is not None:
        raise ValidationError("Target base_url must not contain embedded credentials")
    if "?" in value or "#" in value:
        raise ValidationError(
            "Target base_url must not contain a query string or fragment"
        )
    decoded_path = parsed.path
    for _ in range(16):
        decoded_path_next = unquote(decoded_path)
        if decoded_path_next == decoded_path:
            break
        decoded_path = decoded_path_next
    if unquote(decoded_path) != decoded_path:
        raise ValidationError("Target base_url path is encoded too many times")
    if "\\" in decoded_path:
        raise ValidationError("Target base_url path must not contain backslashes")
    if any(ord(character) < 32 or ord(character) == 127 for character in decoded_path):
        raise ValidationError(
            "Target base_url path must not contain control characters"
        )
    if any(segment in {".", ".."} for segment in decoded_path.split("/")):
        raise ValidationError("Target base_url path must not contain dot segments")
    if parsed.scheme == "http" and not _is_loopback(hostname):
        raise ValidationError(
            "Cleartext HTTP is permitted only for literal loopback targets"
        )
    if parsed.scheme == "http" and auth_env is not None:
        raise ValidationError(
            "Credentials cannot be configured for cleartext HTTP targets"
        )
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def _validate_positive_timeout(value: float, field_name: str) -> None:
    try:
        finite = type(value) in (int, float) and math.isfinite(float(value))
    except OverflowError:
        finite = False
    if not finite or value <= 0 or value > 300:
        raise ValidationError(
            f"{field_name} must be greater than 0 and no more than 300 seconds"
        )


@dataclass(frozen=True, slots=True)
class TargetConfig:
    """Safe target settings; credentials are referenced by environment name only."""

    base_url: str
    model_name: str
    model_version: str | None = None
    auth_env: str | None = None
    ca_bundle: str | None = None
    connect_timeout_seconds: float = 5.0
    read_timeout_seconds: float = 30.0
    max_request_bytes: int = 1_048_576
    max_response_bytes: int = 8_388_608
    protocol: str = "kserve-v2-rest"

    def __post_init__(self) -> None:
        if self.protocol != "kserve-v2-rest":
            raise ValidationError(
                "Only protocol 'kserve-v2-rest' is supported in the MVP"
            )
        if (
            not isinstance(self.model_name, str)
            or not self.model_name
            or self.model_name.strip() != self.model_name
            or self.model_name in {".", ".."}
            or any(character in self.model_name for character in "/?#\\")
            or any(
                ord(character) < 32 or ord(character) == 127
                for character in self.model_name
            )
        ):
            raise ValidationError("model_name must be a non-empty path-safe identifier")
        for label, value in (
            ("model_version", self.model_version),
            ("ca_bundle", self.ca_bundle),
        ):
            if value is not None and (
                not isinstance(value, str)
                or not value
                or value.strip() != value
                or any(
                    ord(character) < 32 or ord(character) == 127 for character in value
                )
            ):
                raise ValidationError(
                    f"{label} must be None or a non-empty trimmed string"
                )
        for identity_name, identity_value in (
            ("model_name", self.model_name),
            ("model_version", self.model_version),
            ("ca_bundle", self.ca_bundle),
        ):
            if identity_value is not None:
                try:
                    identity_value.encode("utf-8", errors="strict")
                except UnicodeEncodeError as exc:
                    raise ValidationError(
                        f"{identity_name} must be valid Unicode"
                    ) from exc
        if self.model_version is not None and (
            self.model_version in {".", ".."}
            or any(character in self.model_version for character in "/?#\\")
        ):
            raise ValidationError("model_version must be a path-safe identifier")
        if self.auth_env is not None and (
            not isinstance(self.auth_env, str)
            or not _AUTH_ENV_PATTERN.fullmatch(self.auth_env)
        ):
            raise ValidationError("auth_env must be a valid environment-variable name")
        object.__setattr__(
            self, "base_url", _normalize_base_url(self.base_url, self.auth_env)
        )
        _validate_positive_timeout(
            self.connect_timeout_seconds, "connect_timeout_seconds"
        )
        _validate_positive_timeout(self.read_timeout_seconds, "read_timeout_seconds")
        for label, byte_limit in (
            ("max_request_bytes", self.max_request_bytes),
            ("max_response_bytes", self.max_response_bytes),
        ):
            if (
                type(byte_limit) is not int
                or byte_limit < 1
                or byte_limit > 1_073_741_824
            ):
                raise ValidationError(f"{label} must be between 1 and 1073741824 bytes")

    def to_dict(self) -> dict[str, object]:
        """Return a fresh credential-free JSON-compatible configuration mapping."""
        value: dict[str, object] = {
            "schema_version": TARGET_SCHEMA,
            "protocol": self.protocol,
            "base_url": self.base_url,
            "model_name": self.model_name,
            "connect_timeout_seconds": self.connect_timeout_seconds,
            "read_timeout_seconds": self.read_timeout_seconds,
            "max_request_bytes": self.max_request_bytes,
            "max_response_bytes": self.max_response_bytes,
        }
        for key, item in (
            ("model_version", self.model_version),
            ("auth_env", self.auth_env),
            ("ca_bundle", self.ca_bundle),
        ):
            if item is not None:
                value[key] = item
        return value


@dataclass(frozen=True, slots=True)
class BinaryTargetConfig(TargetConfig):
    """Explicit KServe REST target opting into Binary Tensor Data Extension."""

    tensor_data_format: str = "binary"

    def __post_init__(self) -> None:
        TargetConfig.__post_init__(self)
        if self.tensor_data_format != "binary":
            raise ValidationError("tensor_data_format must equal 'binary'")

    def to_dict(self) -> dict[str, object]:
        value = TargetConfig.to_dict(self)
        value["schema_version"] = TARGET_SCHEMA_V2
        value["tensor_data_format"] = self.tensor_data_format
        return value


def target_config_from_mapping(value: dict[str, object]) -> TargetConfig:
    required = {"schema_version", "protocol", "base_url", "model_name"}
    optional = {
        "model_version",
        "auth_env",
        "ca_bundle",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
    }
    require_exact_keys(
        value, required=required, optional=optional, context="Target configuration"
    )
    if value["schema_version"] != TARGET_SCHEMA:
        raise ConfigurationError(f"schema_version must equal {TARGET_SCHEMA!r}")
    model_version = value.get("model_version")
    auth_env = value.get("auth_env")
    ca_bundle = value.get("ca_bundle")
    for optional_name, optional_value in (
        ("model_version", model_version),
        ("auth_env", auth_env),
        ("ca_bundle", ca_bundle),
    ):
        if optional_name in value and optional_value is None:
            raise ConfigurationError(
                f"{optional_name} must be omitted rather than null"
            )
    return TargetConfig(
        protocol=require_string(value["protocol"], "protocol"),
        base_url=require_string(value["base_url"], "base_url"),
        model_name=require_string(value["model_name"], "model_name"),
        model_version=None
        if model_version is None
        else require_string(model_version, "model_version"),
        auth_env=None if auth_env is None else require_string(auth_env, "auth_env"),
        ca_bundle=None if ca_bundle is None else require_string(ca_bundle, "ca_bundle"),
        connect_timeout_seconds=(
            5.0
            if "connect_timeout_seconds" not in value
            else require_number(
                value["connect_timeout_seconds"], "connect_timeout_seconds"
            )
        ),
        read_timeout_seconds=(
            30.0
            if "read_timeout_seconds" not in value
            else require_number(value["read_timeout_seconds"], "read_timeout_seconds")
        ),
        max_request_bytes=(
            1_048_576
            if "max_request_bytes" not in value
            else require_integer(value["max_request_bytes"], "max_request_bytes")
        ),
        max_response_bytes=(
            8_388_608
            if "max_response_bytes" not in value
            else require_integer(value["max_response_bytes"], "max_response_bytes")
        ),
    )


def load_target_config(path: Path) -> TargetConfig:
    """Load a bounded, strict target JSON document."""
    try:
        return target_config_from_mapping(load_json_object(path))
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc


def transport_target_config_from_mapping(value: dict[str, object]) -> TargetConfig:
    """Load a v1 JSON target or explicit v2 binary transport target."""
    if not isinstance(value, dict):
        raise ConfigurationError("Target configuration must be a JSON object")
    schema_version = value.get("schema_version")
    if schema_version == TARGET_SCHEMA:
        return target_config_from_mapping(value)
    if schema_version != TARGET_SCHEMA_V2:
        raise ConfigurationError(
            f"schema_version must equal {TARGET_SCHEMA!r} or {TARGET_SCHEMA_V2!r}"
        )
    required = {
        "schema_version",
        "protocol",
        "base_url",
        "model_name",
        "tensor_data_format",
    }
    optional = {
        "model_version",
        "auth_env",
        "ca_bundle",
        "connect_timeout_seconds",
        "read_timeout_seconds",
        "max_request_bytes",
        "max_response_bytes",
    }
    require_exact_keys(
        value,
        required=required,
        optional=optional,
        context="Binary target configuration",
    )
    if value["tensor_data_format"] != "binary":
        raise ConfigurationError("tensor_data_format must equal 'binary'")
    base_mapping = dict(value)
    base_mapping["schema_version"] = TARGET_SCHEMA
    base = target_config_from_mapping(
        {key: item for key, item in base_mapping.items() if key != "tensor_data_format"}
    )
    return BinaryTargetConfig(
        base_url=base.base_url,
        model_name=base.model_name,
        model_version=base.model_version,
        auth_env=base.auth_env,
        ca_bundle=base.ca_bundle,
        connect_timeout_seconds=base.connect_timeout_seconds,
        read_timeout_seconds=base.read_timeout_seconds,
        max_request_bytes=base.max_request_bytes,
        max_response_bytes=base.max_response_bytes,
        protocol=base.protocol,
    )


def load_transport_target_config(path: Path) -> TargetConfig:
    """Load a bounded, strict target-v1 JSON or binary-target-v2 document."""
    try:
        return transport_target_config_from_mapping(load_json_object(path))
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc
