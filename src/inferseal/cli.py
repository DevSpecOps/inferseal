"""InferSeal command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from inferseal import __version__
from inferseal.application.discovery import discover_target, write_contract_draft
from inferseal.configuration import load_target_config
from inferseal.domain.errors import ConfigurationError, InferSealError
from inferseal.domain.outcomes import ExitCode, GateOutcome


def build_parser() -> argparse.ArgumentParser:
    """Build the currently implemented CLI surface."""
    parser = argparse.ArgumentParser(
        prog="inferseal",
        description="Framework-independent verification for deployed ML inference endpoints.",
        epilog=(
            "Discovery is read-only: it uses KServe V2 GET endpoints only and never "
            "sends inference requests. Run 'inferseal --version' for package information."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command")
    discover = commands.add_parser(
        "discover",
        help="inspect a KServe V2 endpoint and validate its model signature",
        description=(
            "Perform read-only KServe V2 health and metadata discovery. "
            "No inference request is sent."
        ),
    )
    discover.add_argument(
        "--target",
        type=Path,
        required=True,
        help="path to an inferseal.target.v1 JSON configuration",
    )
    discover.add_argument(
        "--contract-out",
        type=Path,
        help="create a new signature-only draft contract at this path (never overwrites)",
    )
    return parser


def _run_discover(target_path: Path, contract_output: Path | None) -> int:
    target = load_target_config(target_path)
    report = discover_target(target)
    payload = report.to_dict()
    if contract_output is not None:
        if report.model_signature is None:
            print(
                "inferseal: cannot create a contract draft because model metadata was not validated",
                file=sys.stderr,
            )
            print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
            return int(ExitCode.EXECUTION_ERROR)
        created_path = write_contract_draft(contract_output, report.model_signature)
        payload["contract_draft"] = {
            "path": str(created_path),
            "status": "DRAFT",
        }

    print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a stable process exit code."""
    parser = build_parser()
    arguments = parser.parse_args(None if argv is None else list(argv))
    if arguments.command is None:
        parser.print_help()
        return int(ExitCode.SUCCESS)

    try:
        if arguments.command == "discover":
            return _run_discover(arguments.target, arguments.contract_out)
        parser.error("unknown command")
    except ConfigurationError as exc:
        print(f"inferseal: invalid input: {exc}", file=sys.stderr)
        return int(ExitCode.INVALID_INPUT)
    except InferSealError as exc:
        print(
            f"inferseal: operation failed ({exc.diagnostic_code}): {exc}",
            file=sys.stderr,
        )
        return int(ExitCode.EXECUTION_ERROR)
