"""Exclusive-create, permission-restricted JSON report persistence."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from inferseal.domain.errors import ConfigurationError


def write_json_report(path: Path, report: Mapping[str, Any]) -> Path:
    """Write a complete JSON report once, without overwriting existing evidence."""
    if not path.parent.exists() or not path.parent.is_dir():
        raise ConfigurationError("Report parent directory must already exist")
    try:
        serialized = json.dumps(
            report,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        payload = (serialized + "\n").encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ConfigurationError(
            "Report cannot be represented as strict UTF-8 JSON"
        ) from exc
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ConfigurationError(
            "Report already exists; refusing to overwrite evidence"
        ) from exc
    except OSError as exc:
        raise ConfigurationError("Could not create report file") from exc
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
        raise ConfigurationError("Could not finish writing report file") from exc
    return path
