"""InferSeal command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from inferseal import __version__
from inferseal.application.benchmarking import run_benchmark
from inferseal.application.comparison import compare_suite
from inferseal.application.contract_lock import (
    diff_contract,
    load_contract_lock,
    write_contract_lock,
)
from inferseal.application.discovery import discover_target, write_contract_draft
from inferseal.application.gate import run_gate
from inferseal.application.golden_testing import run_golden_suite
from inferseal.application.replay import replay_capsule
from inferseal.configuration import load_policy, load_target_config, load_test_suite
from inferseal.domain.errors import (
    ConfigurationError,
    InferSealError,
    IntegrityError,
    ValidationError,
)
from inferseal.domain.outcomes import ExitCode, GateOutcome
from inferseal.evidence.capsule import export_capsule, load_capsule, verify_capsule
from inferseal.evidence.receipt_verifier import verify_gate_receipt
from inferseal.evidence.report_writer import write_json_report


def build_parser() -> argparse.ArgumentParser:
    """Build the currently implemented CLI surface."""
    parser = argparse.ArgumentParser(
        prog="inferseal",
        description="Framework-independent verification for deployed ML inference endpoints.",
        epilog=(
            "'discover' is read-only and uses KServe V2 GET endpoints only. "
            "'test', 'benchmark', 'compare' and 'gate' send only their explicit "
            "inference POSTs, without automatic retries. Benchmark/comparison runs "
            "are sequential; 'verify' checks receipts offline with no endpoint access. "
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

    benchmark = commands.add_parser(
        "benchmark", help="measure sequential client-observed inference latency"
    )
    benchmark.add_argument("--target", type=Path, required=True)
    benchmark.add_argument("--suite", type=Path, required=True)
    benchmark.add_argument("--case-id")
    benchmark.add_argument("--requests", type=int, default=100)
    benchmark.add_argument("--warmup", type=int, default=10)
    benchmark.add_argument("--max-duration-seconds", type=float, default=300.0)

    compare = commands.add_parser(
        "compare",
        help="compare one golden suite against baseline and candidate endpoints",
    )
    compare.add_argument("--baseline-target", type=Path, required=True)
    compare.add_argument("--candidate-target", type=Path, required=True)
    compare.add_argument("--suite", type=Path, required=True)
    compare.add_argument("--atol", type=float, default=0.0)
    compare.add_argument("--rtol", type=float, default=0.0)
    compare.add_argument("--report", type=Path)
    compare.add_argument(
        "--max-mismatch-examples",
        type=int,
        help="limit per-tensor details in terminal output when --report stores the full JSON evidence",
    )

    gate = commands.add_parser(
        "gate",
        help="run a policy-driven verification gate and create an integrity receipt",
    )
    gate.add_argument("--target", type=Path, required=True)
    gate.add_argument("--policy", type=Path, required=True)
    gate.add_argument("--suite", type=Path)
    gate.add_argument("--contract-lock", type=Path)
    gate.add_argument("--baseline-target", type=Path)
    gate.add_argument("--skip-check", action="append", default=[])
    gate.add_argument("--benchmark-requests", type=int, default=100)
    gate.add_argument("--benchmark-warmups", type=int, default=10)
    gate.add_argument("--benchmark-max-duration-seconds", type=float, default=300.0)
    gate.add_argument("--report", type=Path, required=True)

    verify = commands.add_parser(
        "verify", help="verify a gate receipt offline without contacting an endpoint"
    )
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--policy", type=Path)
    verify.add_argument("--target", type=Path)
    verify.add_argument("--suite", type=Path)
    verify.add_argument("--contract-lock", type=Path)
    verify.add_argument("--baseline-target", type=Path)

    capsule = commands.add_parser(
        "capsule", help="export and verify deterministic replay capsules"
    )
    capsule_commands = capsule.add_subparsers(dest="capsule_command", required=True)
    capsule_export = capsule_commands.add_parser(
        "export",
        help="export selected explicit golden cases into an .iscapsule archive",
    )
    capsule_export.add_argument("--suite", type=Path, required=True)
    capsule_export.add_argument("--case-id", action="append", required=True)
    capsule_export.add_argument("--policy", type=Path, required=True)
    capsule_export.add_argument("--contract-lock", type=Path, required=True)
    capsule_export.add_argument("--out", type=Path, required=True)
    capsule_verify = capsule_commands.add_parser(
        "verify", help="verify a capsule offline without contacting an endpoint"
    )
    capsule_verify.add_argument("capsule", type=Path)

    replay = commands.add_parser(
        "replay", help="replay a verified capsule against an explicit target"
    )
    replay.add_argument("--capsule", type=Path, required=True)
    replay.add_argument("--target", type=Path, required=True)
    replay.add_argument("--report", type=Path)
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


def _run_benchmark(
    target_path: Path,
    suite_path: Path,
    case_id: str | None,
    request_count: int,
    warmup_count: int,
    max_duration_seconds: float,
) -> int:
    target = load_target_config(target_path)
    suite = load_test_suite(suite_path)
    selected_case = next(
        (case for case in suite if case_id is None or case.case_id == case_id), None
    )
    if selected_case is None:
        requested = "the first suite case" if case_id is None else repr(case_id)
        raise ConfigurationError(f"Benchmark case {requested} was not found")
    report = run_benchmark(
        target,
        selected_case,
        request_count=request_count,
        warmup_count=warmup_count,
        max_duration_seconds=max_duration_seconds,
    )
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False, allow_nan=False))
    return (
        int(ExitCode.SUCCESS)
        if report.outcome is GateOutcome.PASS
        else int(ExitCode.EXECUTION_ERROR)
    )


def _run_compare(
    baseline_path: Path,
    candidate_path: Path,
    suite_path: Path,
    atol: float,
    rtol: float,
    report_path: Path | None,
    max_mismatch_examples: int | None,
) -> int:
    if report_path is not None:
        if not report_path.parent.exists() or not report_path.parent.is_dir():
            raise ConfigurationError("Report parent directory must already exist")
        if report_path.exists() or report_path.is_symlink():
            raise ConfigurationError(
                "Report already exists; refusing to overwrite evidence"
            )
    if max_mismatch_examples is not None:
        if report_path is None:
            raise ConfigurationError(
                "--max-mismatch-examples requires --report so complete JSON evidence is preserved"
            )
        if not 0 <= max_mismatch_examples <= 100:
            raise ConfigurationError(
                "--max-mismatch-examples must be between 0 and 100"
            )
    report = compare_suite(
        load_target_config(baseline_path),
        load_target_config(candidate_path),
        load_test_suite(suite_path),
        atol=atol,
        rtol=rtol,
    )
    report_document = report.to_dict()
    if report_path is None:
        print(
            json.dumps(report_document, indent=2, ensure_ascii=False, allow_nan=False)
        )
    else:
        write_json_report(report_path, report_document)
        detail_limit = 10 if max_mismatch_examples is None else max_mismatch_examples
        summary = report_document.get("summary")
        if not isinstance(summary, dict):
            raise ConfigurationError("Comparison report summary is invalid")
        lines = [
            f"InferSeal comparison: {report.outcome.value}",
            f"Complete JSON report: {report_path}",
            (
                f"Cases: {summary['case_count']}; passed: {summary['passed']}; "
                f"failed: {summary['failed']}; errored: {summary['errored']}"
            ),
        ]
        for case in report.cases:
            lines.append(
                f"[{case.state.value}] {case.case_id}: "
                f"{case.classification.value} — {case.summary}"
            )
            for difference in case.differences[:detail_limit]:
                detail = (
                    f"  {difference.tensor_name}: {difference.classification.value}; "
                    f"changed={difference.changed_count}; mismatches={difference.mismatch_count}"
                )
                if difference.max_absolute_difference is not None:
                    detail += (
                        f"; max_abs={difference.max_absolute_difference}; "
                        f"index={difference.max_absolute_index}"
                    )
                lines.append(detail)
            omitted = len(case.differences) - min(len(case.differences), detail_limit)
            if omitted:
                lines.append(
                    f"  ... {omitted} additional tensor detail(s) saved in the full report"
                )
        print("\n".join(lines))
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_gate(
    target_path: Path,
    policy_path: Path,
    suite_path: Path | None,
    contract_lock_path: Path | None,
    baseline_target_path: Path | None,
    skip_checks: Sequence[str],
    benchmark_requests: int,
    benchmark_warmups: int,
    benchmark_max_duration_seconds: float,
    report_path: Path,
) -> int:
    if report_path.exists() or report_path.is_symlink():
        raise ConfigurationError(
            "Gate receipt already exists; refusing to overwrite evidence"
        )
    if not report_path.parent.exists() or not report_path.parent.is_dir():
        raise ConfigurationError("Gate receipt parent directory must already exist")
    target = load_target_config(target_path)
    policy = load_policy(policy_path)
    suite = None if suite_path is None else load_test_suite(suite_path)
    baseline_target = (
        None
        if baseline_target_path is None
        else load_target_config(baseline_target_path)
    )
    report = run_gate(
        target,
        policy,
        suite=suite,
        contract_lock_path=contract_lock_path,
        baseline_target=baseline_target,
        skip_checks=skip_checks,
        benchmark_requests=benchmark_requests,
        benchmark_warmups=benchmark_warmups,
        benchmark_max_duration_seconds=benchmark_max_duration_seconds,
    )
    receipt = report.to_receipt()
    write_json_report(report_path, receipt)
    integrity = receipt["integrity"]
    summary = receipt["summary"]
    if not isinstance(integrity, dict) or not isinstance(summary, dict):
        raise InferSealError("Generated receipt has an invalid structure")
    print(
        json.dumps(
            {
                "schema_version": "inferseal.gate-command-result.v1",
                "outcome": report.outcome.value,
                "receipt": str(report_path),
                "receipt_sha256": integrity["receipt_sha256"],
                "coverage": {
                    "required_total": summary["required_total"],
                    "passed": summary["passed"],
                    "failed": summary["failed"],
                    "errored": summary["errored"],
                    "skipped": summary["skipped"],
                    "not_run": summary["not_run"],
                },
            },
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
    )
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_verify(
    receipt_path: Path,
    policy_path: Path | None,
    target_path: Path | None,
    suite_path: Path | None,
    contract_lock_path: Path | None,
    baseline_target_path: Path | None,
) -> int:
    result = verify_gate_receipt(
        receipt_path,
        policy_path=policy_path,
        target_path=target_path,
        suite_path=suite_path,
        contract_lock_path=contract_lock_path,
        baseline_target_path=baseline_target_path,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return int(ExitCode.SUCCESS)


def _run_capsule_export(
    suite_path: Path,
    case_ids: Sequence[str],
    policy_path: Path,
    contract_lock_path: Path,
    output_path: Path,
) -> int:
    suite = load_test_suite(suite_path)
    policy = load_policy(policy_path)
    contract_lock = load_contract_lock(contract_lock_path)
    result = export_capsule(
        output_path,
        suite=suite,
        case_ids=tuple(case_ids),
        policy=policy,
        contract_lock=contract_lock,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return int(ExitCode.SUCCESS)


def _run_capsule_verify(capsule_path: Path) -> int:
    result = verify_capsule(capsule_path)
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False, allow_nan=False))
    return int(ExitCode.SUCCESS)


def _run_replay(
    capsule_path: Path,
    target_path: Path,
    report_path: Path | None,
) -> int:
    if report_path is not None:
        if report_path.exists() or report_path.is_symlink():
            raise ConfigurationError(
                "Replay report already exists; refusing to overwrite evidence"
            )
        if not report_path.parent.exists() or not report_path.parent.is_dir():
            raise ConfigurationError(
                "Replay report parent directory must already exist"
            )
    capsule = load_capsule(capsule_path)
    target = load_target_config(target_path)
    report = replay_capsule(capsule, target)
    document = report.to_dict()
    if report_path is None:
        print(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        write_json_report(report_path, document)
        print(
            json.dumps(
                {
                    "schema_version": "inferseal.capsule-replay-result.v1",
                    "outcome": report.outcome.value,
                    "report": str(report_path),
                    "capsule_sha256": capsule.capsule_sha256,
                    "case_count": len(capsule.suite),
                },
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
        )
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
        if arguments.command == "benchmark":
            return _run_benchmark(
                arguments.target,
                arguments.suite,
                arguments.case_id,
                arguments.requests,
                arguments.warmup,
                arguments.max_duration_seconds,
            )
        if arguments.command == "compare":
            return _run_compare(
                arguments.baseline_target,
                arguments.candidate_target,
                arguments.suite,
                arguments.atol,
                arguments.rtol,
                arguments.report,
                arguments.max_mismatch_examples,
            )
        if arguments.command == "gate":
            return _run_gate(
                arguments.target,
                arguments.policy,
                arguments.suite,
                arguments.contract_lock,
                arguments.baseline_target,
                arguments.skip_check,
                arguments.benchmark_requests,
                arguments.benchmark_warmups,
                arguments.benchmark_max_duration_seconds,
                arguments.report,
            )
        if arguments.command == "verify":
            return _run_verify(
                arguments.receipt,
                arguments.policy,
                arguments.target,
                arguments.suite,
                arguments.contract_lock,
                arguments.baseline_target,
            )
        if arguments.command == "capsule":
            if arguments.capsule_command == "export":
                return _run_capsule_export(
                    arguments.suite,
                    arguments.case_id,
                    arguments.policy,
                    arguments.contract_lock,
                    arguments.out,
                )
            if arguments.capsule_command == "verify":
                return _run_capsule_verify(arguments.capsule)
        if arguments.command == "replay":
            return _run_replay(arguments.capsule, arguments.target, arguments.report)
        parser.error("unknown command")
    except ConfigurationError as exc:
        print(f"inferseal: invalid input: {exc}", file=sys.stderr)
        return int(ExitCode.INVALID_INPUT)
    except IntegrityError as exc:
        print(f"inferseal: integrity verification failed: {exc}", file=sys.stderr)
        return int(ExitCode.INTEGRITY_ERROR)
    except ValidationError as exc:
        print(f"inferseal: invalid input: {exc}", file=sys.stderr)
        return int(ExitCode.INVALID_INPUT)
    except InferSealError as exc:
        print(
            f"inferseal: operation failed ({exc.diagnostic_code}): {exc}",
            file=sys.stderr,
        )
        return int(ExitCode.EXECUTION_ERROR)
