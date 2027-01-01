"""Regenerate the checked-in Open Inference Protocol gRPC Python bindings."""

from __future__ import annotations

import hashlib
import importlib
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import cast

EXPECTED_GRPCIO_TOOLS = "1.86.1"
EXPECTED_PROTO_SHA256 = (
    "0f715460d60b014a23e06ac8e768cfa3d8336221cdb66bd7aeeab6dc27620b0f"
)
PROTO_DIRECTORY = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "inferseal"
    / "protocols"
    / "_generated"
)
PROTO_FILE = PROTO_DIRECTORY / "open_inference_grpc.proto"
GENERATED_GRPC_FILE = PROTO_DIRECTORY / "open_inference_grpc_pb2_grpc.py"
ABSOLUTE_BINDING_IMPORT = "import open_inference_grpc_pb2 as open__inference__grpc__pb2"
RELATIVE_BINDING_IMPORT = (
    "from . import open_inference_grpc_pb2 as open__inference__grpc__pb2"
)


def regenerate() -> list[str]:
    """Return errors; generated sources are overwritten only after version checks."""
    errors: list[str] = []
    if not PROTO_FILE.is_file():
        return [f"Pinned OIP proto source is missing: {PROTO_FILE}"]
    proto_digest = hashlib.sha256(PROTO_FILE.read_bytes()).hexdigest()
    if proto_digest != EXPECTED_PROTO_SHA256:
        return [
            "Pinned OIP proto SHA-256 mismatch; refusing to generate bindings "
            f"from unreviewed content (expected {EXPECTED_PROTO_SHA256}, got {proto_digest})"
        ]
    try:
        tool_version = version("grpcio-tools")
    except PackageNotFoundError:
        return ["grpcio-tools is not installed; install requirements-grpc-tools.lock"]
    if tool_version != EXPECTED_GRPCIO_TOOLS:
        return [
            f"grpcio-tools must be {EXPECTED_GRPCIO_TOOLS}, got {tool_version}; "
            "refusing to regenerate bindings with an unreviewed compiler"
        ]

    try:
        protoc = importlib.import_module("grpc_tools.protoc")
    except ImportError:
        return [
            "grpc_tools.protoc is unavailable; reinstall requirements-grpc-tools.lock"
        ]
    protoc_main = cast(Callable[[list[str]], int], protoc.main)

    result = protoc_main(
        [
            "grpc_tools.protoc",
            f"-I{PROTO_DIRECTORY}",
            f"--python_out={PROTO_DIRECTORY}",
            f"--grpc_python_out={PROTO_DIRECTORY}",
            str(PROTO_FILE),
        ]
    )
    if result != 0:
        return [f"grpc_tools.protoc failed with exit status {result}"]

    generated = GENERATED_GRPC_FILE.read_text(encoding="utf-8")
    occurrences = generated.count(ABSOLUTE_BINDING_IMPORT)
    if occurrences != 1:
        return [
            "Generated gRPC module import layout changed; expected exactly one "
            f"absolute sibling import, got {occurrences}. Review protoc output manually."
        ]
    generated = generated.replace(ABSOLUTE_BINDING_IMPORT, RELATIVE_BINDING_IMPORT)
    if not generated.startswith("# ruff: noqa\n"):
        generated = "# ruff: noqa\n" + generated
    GENERATED_GRPC_FILE.write_text(generated, encoding="utf-8")
    protobuf_file = PROTO_DIRECTORY / "open_inference_grpc_pb2.py"
    protobuf_source = protobuf_file.read_text(encoding="utf-8")
    if not protobuf_source.startswith("# ruff: noqa\n"):
        protobuf_file.write_text("# ruff: noqa\n" + protobuf_source, encoding="utf-8")
    return errors


def main() -> int:
    errors = regenerate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(
        "Open Inference Protocol gRPC bindings regenerated with "
        f"grpcio-tools=={EXPECTED_GRPCIO_TOOLS} and proto SHA-256 "
        f"{EXPECTED_PROTO_SHA256}: "
        "open_inference_grpc_pb2.py, open_inference_grpc_pb2_grpc.py"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
