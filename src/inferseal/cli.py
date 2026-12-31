"""InferSeal command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from inferseal import __version__
from inferseal.application.contract_lock import (
    diff_contract,
    load_contract_lock,
    write_contract_lock,
)
from inferseal.application.discovery import discover_target, write_contract_draft
from inferseal.application.golden_testing import run_golden_suite
from inferseal.configuration import load_target_config, load_test_suite
from inferseal.domain.errors import ConfigurationError, InferSealError
from inferseal.domain.outcomes import ExitCode, GateOutcome


def build_parser() -> argparse.ArgumentParser:
    """Build the currently implemented CLI surface."""
    parser = argparse.ArgumentParser(
        prog="inferseal",
        description="Framework-independent verification for deployed ML inference endpoints.",
        epilog=(
            "'discover' is read-only and uses KServe V2 GET endpoints only. "
            "'test' sends one explicit inference POST per golden case, without retries. "
            "Run 'inferseal --version' for package information."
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

    contract = commands.add_parser(
        "contract", help="create and compare explicit model contract locks"
    )
    contract_commands = contract.add_subparsers(dest="contract_command", required=True)
    freeze = contract_commands.add_parser(
        "freeze", help="create a new reviewed contract lock from live model metadata"
    )
    freeze.add_argument("--target", type=Path, required=True)
    freeze.add_argument("--out", type=Path, required=True)
    contract_diff = contract_commands.add_parser(
        "diff", help="compare live model metadata to a saved contract lock (read-only)"
    )
    contract_diff.add_argument("--target", type=Path, required=True)
    contract_diff.add_argument("--lock", type=Path, required=True)

    test = commands.add_parser(
        "test", help="execute a sequential KServe V2 golden JSONL suite"
    )
    test.add_argument("--target", type=Path, required=True)
    test.add_argument("--suite", type=Path, required=True)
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


def _run_contract_freeze(target_path: Path, output_path: Path) -> int:
    target = load_target_config(target_path)
    discovery = discover_target(target)
    if discovery.outcome is not GateOutcome.PASS or discovery.model_signature is None:
        print(
            json.dumps(
                discovery.to_dict(), indent=2, ensure_ascii=False, allow_nan=False
            )
        )
        return (
            int(ExitCode.VERIFICATION_FAILED)
            if discovery.outcome is GateOutcome.FAIL
            else int(ExitCode.EXECUTION_ERROR)
        )
    created_path = write_contract_lock(output_path, discovery.model_signature)
    lock = load_contract_lock(created_path)
    print(
        json.dumps(
            {
                "schema_version": "inferseal.contract-freeze-result.v1",
                "outcome": "PASS",
                "status": "LOCKED",
                "path": str(created_path),
                "fingerprint": lock.fingerprint,
                "model_signature": lock.signature.to_dict(),
            },
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
    )
    return int(ExitCode.SUCCESS)


def _run_contract_diff(target_path: Path, lock_path: Path) -> int:
    lock = load_contract_lock(lock_path)
    discovery = discover_target(load_target_config(target_path))
    if discovery.outcome is not GateOutcome.PASS or discovery.model_signature is None:
        print(
            json.dumps(
                discovery.to_dict(), indent=2, ensure_ascii=False, allow_nan=False
            )
        )
        return (
            int(ExitCode.VERIFICATION_FAILED)
            if discovery.outcome is GateOutcome.FAIL
            else int(ExitCode.EXECUTION_ERROR)
        )
    report = diff_contract(lock, discovery.model_signature)
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False, allow_nan=False))
    if report.outcome == "PASS":
        return int(ExitCode.SUCCESS)
    if report.outcome == "FAIL":
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_test(target_path: Path, suite_path: Path) -> int:
    target = load_target_config(target_path)
    suite = load_test_suite(suite_path)
    report = run_golden_suite(target, suite)
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False, allow_nan=False))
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
        if arguments.command == "contract":
            if arguments.contract_command == "freeze":
                return _run_contract_freeze(arguments.target, arguments.out)
            if arguments.contract_command == "diff":
                return _run_contract_diff(arguments.target, arguments.lock)
        if arguments.command == "test":
            return _run_test(arguments.target, arguments.suite)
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
