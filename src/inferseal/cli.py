"""InferSeal command-line entry point."""

from __future__ import annotations

import argparse
import contextlib
import io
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
from inferseal.application.parity import compare_capsule_matrix
from inferseal.application.profiled_execution import ProfiledExecutionReport
from inferseal.application.profiled_runs import (
    compare_profiled_capsule_matrix,
    compare_profiled_suite,
    run_profiled_gate,
    run_profiled_golden_suite,
)
from inferseal.application.replay import replay_capsule
from inferseal.configuration import (
    load_policy,
    load_test_suite,
)
from inferseal.configuration import load_transport_target_config as load_target_config
from inferseal.configuration.profile_loader import load_verification_profile
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import (
    ConfigurationError,
    InferSealError,
    IntegrityError,
    ValidationError,
)
from inferseal.domain.outcomes import CheckState, ExitCode, GateOutcome
from inferseal.evidence.capsule import export_capsule, load_capsule, verify_capsule
from inferseal.evidence.receipt_verifier import verify_gate_receipt
from inferseal.evidence.report_writer import write_json_report
from inferseal.evidence.signatures import (
    sign_evidence_artifact,
    verify_evidence_signature,
)


def _add_output_format(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("human", "json"),
        default="human",
        help="output style: readable terminal text (default) or machine-readable JSON",
    )


def _emit_document(
    document: object,
    output_format: str,
    human_lines: Sequence[str],
) -> None:
    if output_format == "json":
        print(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False))
        return
    print("\n".join(human_lines))


def _human_discovery(payload: dict[str, object]) -> list[str]:
    target = payload.get("target")
    target_data = target if isinstance(target, dict) else {}
    model_name = target_data.get("model_name", "unknown")
    base_url = target_data.get("base_url", "unknown")
    outcome = payload.get("outcome", "ERROR")
    lines = [
        f"Discovery: {outcome}",
        f"Model: {model_name}",
        f"Endpoint: {base_url}",
        "Checks:",
    ]
    checks = payload.get("checks")
    if isinstance(checks, list):
        for item in checks:
            if isinstance(item, dict):
                lines.append(
                    f"  [{item.get('state', 'UNKNOWN')}] "
                    f"{item.get('check_id', 'unknown')}: "
                    f"{item.get('summary', '')}"
                )
    coverage = payload.get("coverage")
    if isinstance(coverage, dict):
        lines.append(
            "Coverage: "
            f"{coverage.get('passed', 0)}/{coverage.get('required_total', 0)} passed; "
            f"failed={coverage.get('failed', 0)}, errored={coverage.get('errored', 0)}, "
            f"skipped={coverage.get('skipped', 0)}, not_run={coverage.get('not_run', 0)}"
        )
    draft = payload.get("contract_draft")
    if isinstance(draft, dict):
        lines.append(f"Contract draft: {draft.get('path')} (DRAFT)")
    return lines


def _human_check_summary(
    label: str, outcome: str, summary: object, *, detail: str | None = None
) -> list[str]:
    lines = [f"{label}: {outcome}"]
    if isinstance(summary, dict):
        for key in ("total", "case_count", "required_total"):
            if key in summary:
                lines.append(f"  {key.replace('_', ' ').capitalize()}: {summary[key]}")
        counters = [
            key
            for key in ("passed", "failed", "errored", "skipped", "not_run")
            if key in summary
        ]
        if counters:
            lines.append("  " + ", ".join(f"{key}={summary[key]}" for key in counters))
    elif isinstance(summary, str) and summary:
        lines.append(f"  {summary}")
    if detail:
        lines.append(f"  {detail}")
    return lines


def _emit_cli_error(output_format: str, message: str, exit_code: ExitCode) -> None:
    if output_format == "json":
        category = {
            ExitCode.INVALID_INPUT: "invalid_input",
            ExitCode.VERIFICATION_FAILED: "verification_failure",
            ExitCode.EXECUTION_ERROR: "execution_error",
            ExitCode.INTEGRITY_ERROR: "integrity_error",
            ExitCode.INTERNAL_ERROR: "internal_error",
        }.get(exit_code, "unknown_error")
        print(
            json.dumps(
                {
                    "schema_version": "inferseal.cli-error.v1",
                    "outcome": "ERROR",
                    "category": category,
                    "message": message,
                    "exit_code": int(exit_code),
                },
                ensure_ascii=False,
                allow_nan=False,
            ),
            file=sys.stderr,
        )
    else:
        print(message, file=sys.stderr)


def _emit_profiled_execution(
    report: ProfiledExecutionReport,
    report_path: Path | None,
    output_format: str,
    *,
    label: str,
) -> int:
    """Render and optionally persist the versioned profile execution envelope."""
    document = report.to_dict()
    if report_path is not None:
        write_json_report(report_path, document)
    selection = report.selection
    summary = selection.to_dict()["summary"]
    if not isinstance(summary, dict):
        raise InferSealError("Profile selection summary is invalid")
    if output_format == "json":
        _emit_document(document, output_format, [])
    else:
        lines = [
            f"{label}: {report.outcome.value}",
            f"Profile: {selection.profile.profile_id}",
            (
                f"Selected cases: {summary['selected_case_count']}/"
                f"{summary['total_case_count']} "
                f"({summary['coverage_ratio']:.1%} suite coverage)"
            ),
            f"Omitted cases: {summary['omitted_case_count']}",
            f"Inference POST attempts: {report.inference_requests_attempted}/"
            f"{summary['effective_max_requests']}",
            f"Cases started: {len(report.started_case_ids)}; NOT_RUN: {len(report.not_run_case_ids)}",
        ]
        if report.duration_budget_exceeded:
            lines.append("WARNING: profile duration budget was exceeded")
        if report_path is not None:
            lines.append(f"Complete profile report: {report_path}")
        if report.not_run_case_ids:
            lines.append("NOT_RUN case IDs: " + ", ".join(report.not_run_case_ids[:20]))
            if len(report.not_run_case_ids) > 20:
                lines.append(
                    f"... {len(report.not_run_case_ids) - 20} additional IDs recorded in the JSON report"
                )
        print("\n".join(lines))
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _validate_report_path(path: Path | None, label: str) -> None:
    if path is None:
        return
    if path.exists() or path.is_symlink():
        raise ConfigurationError(
            f"{label} already exists; refusing to overwrite evidence"
        )
    if not path.parent.exists() or not path.parent.is_dir():
        raise ConfigurationError(f"{label} parent directory must already exist")


def build_parser() -> argparse.ArgumentParser:
    """Build the currently implemented CLI surface."""
    parser = argparse.ArgumentParser(
        prog="inferseal",
        description="Framework-independent verification for deployed ML inference endpoints.",
        epilog=(
            "'discover' (alias 'inspect') is read-only and uses KServe V2 GET endpoints only. "
            "Commands default to human-readable output; use '--format json' for machine-readable output. "
            "'test', 'benchmark', 'compare', 'gate' and 'replay' send only explicit inference POSTs, "
            "without automatic retries. Benchmark/comparison runs are sequential; receipt/capsule "
            "verification is offline and makes no endpoint requests. "
            "Run 'inferseal --version' for package information."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command")
    discover = commands.add_parser(
        "discover",
        aliases=["inspect"],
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
    _add_output_format(discover)

    contract = commands.add_parser(
        "contract", help="create and compare explicit model contract locks"
    )
    contract_commands = contract.add_subparsers(dest="contract_command", required=True)
    freeze = contract_commands.add_parser(
        "freeze", help="create a new reviewed contract lock from live model metadata"
    )
    freeze.add_argument("--target", type=Path, required=True)
    freeze.add_argument("--out", type=Path, required=True)
    _add_output_format(freeze)
    contract_diff = contract_commands.add_parser(
        "diff", help="compare live model metadata to a saved contract lock (read-only)"
    )
    contract_diff.add_argument("--target", type=Path, required=True)
    contract_diff.add_argument("--lock", type=Path, required=True)
    _add_output_format(contract_diff)

    test = commands.add_parser(
        "test", help="execute a sequential KServe V2 golden JSONL suite"
    )
    test.add_argument("--target", type=Path, required=True)
    test.add_argument("--suite", type=Path, required=True)
    test.add_argument(
        "--profile", help="built-in profile (smoke/standard/deep) or JSON profile path"
    )
    test.add_argument(
        "--report", type=Path, help="create a versioned JSON report (never overwrites)"
    )
    _add_output_format(test)

    benchmark = commands.add_parser(
        "benchmark", help="measure sequential client-observed inference latency"
    )
    benchmark.add_argument("--target", type=Path, required=True)
    benchmark.add_argument("--suite", type=Path, required=True)
    benchmark.add_argument("--case-id")
    benchmark.add_argument("--requests", type=int, default=100)
    benchmark.add_argument("--warmup", type=int, default=10)
    benchmark.add_argument("--max-duration-seconds", type=float, default=300.0)
    _add_output_format(benchmark)

    compare = commands.add_parser(
        "compare",
        help="compare one golden suite against baseline and candidate endpoints",
    )
    compare.add_argument("--baseline-target", type=Path, required=True)
    compare.add_argument("--candidate-target", type=Path, required=True)
    compare.add_argument("--suite", type=Path, required=True)
    compare.add_argument("--atol", type=float, default=0.0)
    compare.add_argument("--rtol", type=float, default=0.0)
    compare.add_argument(
        "--profile", help="built-in profile (smoke/standard/deep) or JSON profile path"
    )
    compare.add_argument("--report", type=Path)
    compare.add_argument(
        "--max-mismatch-examples",
        type=int,
        help="limit per-tensor details in terminal output when --report stores the full JSON evidence",
    )
    _add_output_format(compare)

    parity = commands.add_parser(
        "parity",
        help="replay one verified capsule across multiple named endpoints and compare every pair",
    )
    parity.add_argument("--capsule", type=Path, required=True)
    parity.add_argument(
        "--target",
        action="append",
        required=True,
        metavar="NAME=PATH",
        help="named target configuration; repeat for each endpoint (2–8 targets)",
    )
    parity.add_argument(
        "--profile", help="built-in profile (smoke/standard/deep) or JSON profile path"
    )
    parity.add_argument("--report", type=Path)
    _add_output_format(parity)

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
    gate.add_argument(
        "--profile", help="built-in profile (smoke/standard/deep) or JSON profile path"
    )
    gate.add_argument(
        "--report",
        type=Path,
        required=True,
        help="create a gate receipt, or a profiled-execution report when --profile is supplied",
    )
    _add_output_format(gate)

    verify = commands.add_parser(
        "verify", help="verify a gate receipt offline without contacting an endpoint"
    )
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--policy", type=Path)
    verify.add_argument("--target", type=Path)
    verify.add_argument("--suite", type=Path)
    verify.add_argument("--contract-lock", type=Path)
    verify.add_argument("--baseline-target", type=Path)
    _add_output_format(verify)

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
    _add_output_format(capsule_export)
    capsule_verify = capsule_commands.add_parser(
        "verify", help="verify a capsule offline without contacting an endpoint"
    )
    capsule_verify.add_argument("capsule", type=Path)
    _add_output_format(capsule_verify)

    replay = commands.add_parser(
        "replay", help="replay a verified capsule against an explicit target"
    )
    replay.add_argument("--capsule", type=Path, required=True)
    replay.add_argument("--target", type=Path, required=True)
    replay.add_argument("--report", type=Path)
    _add_output_format(replay)

    sign = commands.add_parser(
        "sign", help="create a detached DSSE/in-toto signature for a receipt or capsule"
    )
    sign.add_argument("--artifact", type=Path, required=True)
    sign.add_argument(
        "--artifact-kind", choices=("gate-receipt", "capsule"), required=True
    )
    sign.add_argument(
        "--private-key",
        type=Path,
        action="append",
        required=True,
        help="PKCS#8 Ed25519 PEM key; repeat to create a multi-signature envelope",
    )
    sign.add_argument("--out", type=Path, required=True)
    sign.add_argument(
        "--password-env",
        help="environment variable containing the PEM passphrase (never a literal password)",
    )
    _add_output_format(sign)

    verify_signature = commands.add_parser(
        "verify-signature",
        help="verify a detached DSSE signature against an explicit offline trust policy",
    )
    verify_signature.add_argument("--artifact", type=Path, required=True)
    verify_signature.add_argument(
        "--artifact-kind", choices=("gate-receipt", "capsule"), required=True
    )
    verify_signature.add_argument("--signature", type=Path, required=True)
    verify_signature.add_argument("--trust-policy", type=Path, required=True)
    _add_output_format(verify_signature)
    return parser


def _run_discover(
    target_path: Path, contract_output: Path | None, output_format: str
) -> int:
    target = load_target_config(target_path)
    report = discover_target(target)
    payload = report.to_dict()
    if contract_output is not None:
        if report.model_signature is None:
            _emit_cli_error(
                output_format,
                "inferseal: cannot create a contract draft because model metadata was not validated",
                ExitCode.EXECUTION_ERROR,
            )
            _emit_document(payload, output_format, _human_discovery(payload))
            return int(ExitCode.EXECUTION_ERROR)
        created_path = write_contract_draft(contract_output, report.model_signature)
        payload["contract_draft"] = {
            "path": str(created_path),
            "status": "DRAFT",
        }

    _emit_document(payload, output_format, _human_discovery(payload))
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_contract_freeze(
    target_path: Path, output_path: Path, output_format: str
) -> int:
    target = load_target_config(target_path)
    discovery = discover_target(target)
    if discovery.outcome is not GateOutcome.PASS or discovery.model_signature is None:
        payload = discovery.to_dict()
        _emit_document(payload, output_format, _human_discovery(payload))
        return (
            int(ExitCode.VERIFICATION_FAILED)
            if discovery.outcome is GateOutcome.FAIL
            else int(ExitCode.EXECUTION_ERROR)
        )
    created_path = write_contract_lock(output_path, discovery.model_signature)
    lock = load_contract_lock(created_path)
    payload = {
        "schema_version": "inferseal.contract-freeze-result.v1",
        "outcome": "PASS",
        "status": "LOCKED",
        "path": str(created_path),
        "fingerprint": lock.fingerprint,
        "model_signature": lock.signature.to_dict(),
    }
    _emit_document(
        payload,
        output_format,
        [
            "Contract lock: PASS",
            f"Model: {lock.signature.model_name}",
            f"Fingerprint: {lock.fingerprint}",
            f"Created: {created_path}",
        ],
    )
    return int(ExitCode.SUCCESS)


def _run_contract_diff(target_path: Path, lock_path: Path, output_format: str) -> int:
    lock = load_contract_lock(lock_path)
    discovery = discover_target(load_target_config(target_path))
    if discovery.outcome is not GateOutcome.PASS or discovery.model_signature is None:
        payload = discovery.to_dict()
        _emit_document(payload, output_format, _human_discovery(payload))
        return (
            int(ExitCode.VERIFICATION_FAILED)
            if discovery.outcome is GateOutcome.FAIL
            else int(ExitCode.EXECUTION_ERROR)
        )
    report = diff_contract(lock, discovery.model_signature)
    payload = report.to_dict()
    human = [
        f"Contract diff: {report.classification.value} ({report.outcome})",
        f"Differences: {len(report.differences)}",
    ]
    for difference in report.differences:
        human.append(
            f"  [{difference.classification.value}] {difference.path}: "
            f"{difference.change}; baseline={difference.baseline!r}; candidate={difference.candidate!r}"
        )
    _emit_document(payload, output_format, human)
    if report.outcome == "PASS":
        return int(ExitCode.SUCCESS)
    if report.outcome == "FAIL":
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_test(
    target_path: Path,
    suite_path: Path,
    output_format: str,
    profile_source: str | None = None,
    report_path: Path | None = None,
) -> int:
    _validate_report_path(report_path, "Golden test report")
    target = load_target_config(target_path)
    suite = load_test_suite(suite_path)
    if profile_source is not None:
        profile = load_verification_profile(profile_source)
        profiled_report = run_profiled_golden_suite(target, suite, profile)
        return _emit_profiled_execution(
            profiled_report,
            report_path,
            output_format,
            label="Profiled golden suite",
        )
    golden_report = run_golden_suite(target, suite)
    payload = golden_report.to_dict()
    if report_path is not None:
        write_json_report(report_path, payload)
    human = _human_check_summary(
        "Golden suite",
        golden_report.outcome.value,
        {
            "total": len(golden_report.cases),
            "passed": golden_report.passed,
            "failed": golden_report.failed,
            "errored": golden_report.errored,
        },
    )
    for case in golden_report.cases:
        human.append(f"  [{case.state.value}] {case.case_id}: {case.summary}")
    if report_path is not None:
        human.append(f"Complete JSON report: {report_path}")
    _emit_document(payload, output_format, human)
    if golden_report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if golden_report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_benchmark(
    target_path: Path,
    suite_path: Path,
    case_id: str | None,
    request_count: int,
    warmup_count: int,
    max_duration_seconds: float,
    output_format: str,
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
    statistics = report.statistics
    human = [
        f"Benchmark: {report.outcome.value}",
        f"Case: {report.case_id}",
        f"Warm-ups: {report.completed_warmups}/{report.requested_warmups}",
        f"Samples: {len(report.completed_samples_ns)}/{report.requested_samples}",
    ]
    for key in ("min_ms", "max_ms", "mean_ms", "median_ms", "p95_ms", "p99_ms"):
        human.append(
            f"  {key}: {statistics[key] if statistics[key] is not None else 'n/a'}"
        )
    human.extend(f"Warning: {warning}" for warning in report.warnings)
    if report.error_summary:
        human.append(f"Error: {report.error_summary}")
    _emit_document(report.to_dict(), output_format, human)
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
    output_format: str,
    profile_source: str | None = None,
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
    baseline_target = load_target_config(baseline_path)
    candidate_target = load_target_config(candidate_path)
    suite = load_test_suite(suite_path)
    if profile_source is not None:
        if max_mismatch_examples is not None:
            raise ConfigurationError(
                "--max-mismatch-examples is not supported with --profile; "
                "the profiled JSON report preserves complete case details"
            )
        profile = load_verification_profile(profile_source)
        profiled_report = compare_profiled_suite(
            baseline_target,
            candidate_target,
            suite,
            profile,
            atol=atol,
            rtol=rtol,
        )
        return _emit_profiled_execution(
            profiled_report, report_path, output_format, label="Profiled comparison"
        )
    report = compare_suite(
        baseline_target,
        candidate_target,
        suite,
        atol=atol,
        rtol=rtol,
    )
    report_document = report.to_dict()
    if report_path is not None:
        write_json_report(report_path, report_document)
    if output_format == "json":
        _emit_document(report_document, output_format, [])
    elif report_path is None:
        lines = [
            f"InferSeal comparison: {report.outcome.value}",
            f"Cases: {len(report.cases)}",
        ]
        for case in report.cases:
            lines.append(
                f"[{case.state.value}] {case.case_id}: "
                f"{case.classification.value} - {case.summary}"
            )
            for difference in case.differences[
                : 10 if max_mismatch_examples is None else max_mismatch_examples
            ]:
                lines.append(
                    f"  {difference.tensor_name}: {difference.classification.value}; "
                    f"changed={difference.changed_count}; mismatches={difference.mismatch_count}"
                )
        print("\n".join(lines))
    else:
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


def _run_parity(
    capsule_path: Path,
    target_specs: Sequence[str],
    report_path: Path | None,
    output_format: str,
    profile_source: str | None = None,
) -> int:
    if report_path is not None and (
        not report_path.parent.exists()
        or not report_path.parent.is_dir()
        or report_path.exists()
        or report_path.is_symlink()
    ):
        raise ConfigurationError(
            "Parity report parent must exist and output path must not already exist"
        )

    targets: dict[str, TargetConfig] = {}
    for spec in target_specs:
        name, separator, raw_path = spec.partition("=")
        if not separator or not name or not raw_path:
            raise ConfigurationError(
                "Each --target must use NAME=PATH with a non-empty name and path"
            )
        if name in targets:
            raise ConfigurationError(f"Duplicate parity target ID: {name!r}")
        targets[name] = load_target_config(Path(raw_path))

    if profile_source is not None:
        profile = load_verification_profile(profile_source)
        profiled_report = compare_profiled_capsule_matrix(
            capsule_path, targets, profile
        )
        return _emit_profiled_execution(
            profiled_report, report_path, output_format, label="Profiled runtime parity"
        )
    report = compare_capsule_matrix(capsule_path, targets)
    document = report.to_dict()
    if report_path is not None:
        write_json_report(report_path, document)

    if output_format == "json":
        _emit_document(document, output_format, [])
    else:
        summary = document["summary"]
        if not isinstance(summary, dict):
            raise ConfigurationError("Parity report summary is invalid")
        lines = [
            f"InferSeal runtime parity: {report.outcome.value}",
            f"Targets: {summary['target_count']}; pairs: {summary['pair_count']}",
            f"Capsule cases: {summary['case_count']}; inference POST attempts: {summary['requests_attempted']}",
        ]
        if report_path is not None:
            lines.append(f"Complete JSON report: {report_path}")
        for target in report.targets:
            lines.append(
                f"[PREFLIGHT {target.preflight_outcome.value}] {target.target_id}: "
                f"discovery={target.discovery.outcome.value}; "
                f"metadata_refresh={target.metadata_freshness_outcome}; "
                f"case_inputs={target.case_input_preflight_outcome}"
            )
        for pair in report.pairs:
            pair_summary = pair.summary
            lines.append(
                f"[{pair.outcome.value}] {pair.left_target_id} -> {pair.right_target_id}: "
                f"{pair.execution_status}; passed={pair_summary['passed']}; "
                f"failed={pair_summary['failed']}; errored={pair_summary['errored']}"
            )
            shown_cases = 0
            for case in pair.cases:
                if case.state is CheckState.PASS:
                    continue
                if shown_cases >= 5:
                    lines.append(
                        "  ... additional non-PASS cases saved in the full report"
                    )
                    break
                lines.append(
                    f"  [{case.state.value}] {case.case_id}: "
                    f"{case.classification.value} - {case.summary}"
                )
                shown_cases += 1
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
    output_format: str,
    profile_source: str | None = None,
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
    if profile_source is not None:
        if suite is None:
            raise ConfigurationError("--profile requires --suite for a gate command")
        profile = load_verification_profile(profile_source)
        profiled_report = run_profiled_gate(
            target,
            policy,
            suite,
            profile,
            contract_lock_path=contract_lock_path,
            baseline_target=baseline_target,
            skip_checks=tuple(skip_checks),
            benchmark_requests=benchmark_requests,
            benchmark_warmups=benchmark_warmups,
            benchmark_max_duration_seconds=benchmark_max_duration_seconds,
        )
        return _emit_profiled_execution(
            profiled_report,
            report_path,
            output_format,
            label="Profiled verification gate",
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
    payload = {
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
    }
    coverage = payload["coverage"]
    if not isinstance(coverage, dict):
        raise InferSealError("Generated gate summary has an invalid coverage object")
    _emit_document(
        payload,
        output_format,
        [
            f"Gate: {report.outcome.value}",
            f"Receipt: {report_path}",
            f"Receipt SHA-256: {integrity['receipt_sha256']}",
            (
                f"Coverage: {coverage['passed']}/{coverage['required_total']} passed; "
                f"failed={coverage['failed']}, errored={coverage['errored']}, "
                f"skipped={coverage['skipped']}, not_run={coverage['not_run']}"
            ),
            *[
                (
                    f"  [{item.state.value}] {item.check_id}: {item.summary}"
                    + (
                        f" (diagnostic={item.diagnostic_code})"
                        if item.diagnostic_code is not None
                        else ""
                    )
                )
                for item in report.results
            ],
        ],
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
    output_format: str,
) -> int:
    result = verify_gate_receipt(
        receipt_path,
        policy_path=policy_path,
        target_path=target_path,
        suite_path=suite_path,
        contract_lock_path=contract_lock_path,
        baseline_target_path=baseline_target_path,
    )
    verified_artifacts = result.get("verified_artifacts", [])
    if not isinstance(verified_artifacts, list) or any(
        not isinstance(item, str) for item in verified_artifacts
    ):
        raise InferSealError("Receipt verification result has invalid artifact names")
    _emit_document(
        result,
        output_format,
        [
            "Receipt integrity: PASS",
            f"Recorded gate outcome: {result['receipt_outcome']}",
            f"Receipt SHA-256: {result['receipt_sha256']}",
            f"Verified artifacts: {', '.join(verified_artifacts) or 'none supplied'}",
            "Endpoint contacted: no",
        ],
    )
    return int(ExitCode.SUCCESS)


def _run_capsule_export(
    suite_path: Path,
    case_ids: Sequence[str],
    policy_path: Path,
    contract_lock_path: Path,
    output_path: Path,
    output_format: str,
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
    _emit_document(
        result,
        output_format,
        [
            "Capsule export: PASS",
            f"Path: {result['path']}",
            f"SHA-256: {result['capsule_sha256']}",
            f"Cases: {', '.join(case_ids)}",
            f"Policy: {result['policy_id']}",
            f"Contract fingerprint: {result['contract_fingerprint']}",
        ],
    )
    return int(ExitCode.SUCCESS)


def _run_capsule_verify(capsule_path: Path, output_format: str) -> int:
    result = verify_capsule(capsule_path)
    payload = result.to_dict()
    _emit_document(
        payload,
        output_format,
        [
            "Capsule verification: PASS",
            f"SHA-256: {result.capsule_sha256}",
            f"Bytes: {result.archive_bytes}",
            f"Cases: {', '.join(result.case_ids)}",
            f"Policy: {result.policy_id}",
            "Offline: yes; endpoint contacted: no",
            "Creator authenticity verified: no",
        ],
    )
    return int(ExitCode.SUCCESS)


def _run_replay(
    capsule_path: Path,
    target_path: Path,
    report_path: Path | None,
    output_format: str,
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
    if report_path is not None:
        write_json_report(report_path, document)
    if output_format == "json":
        _emit_document(document, output_format, [])
    elif report_path is None:
        print(
            "\n".join(
                [
                    f"Capsule replay: {report.outcome.value}",
                    f"Summary: {report.summary}",
                    f"Capsule SHA-256: {capsule.capsule_sha256}",
                    f"Cases: {len(capsule.suite)}",
                ]
            )
        )
    else:
        print(
            "\n".join(
                [
                    f"Capsule replay: {report.outcome.value}",
                    f"Summary: {report.summary}",
                    f"Report: {report_path}",
                    f"Capsule SHA-256: {capsule.capsule_sha256}",
                ]
            )
        )
    if report.outcome is GateOutcome.PASS:
        return int(ExitCode.SUCCESS)
    if report.outcome is GateOutcome.FAIL:
        return int(ExitCode.VERIFICATION_FAILED)
    return int(ExitCode.EXECUTION_ERROR)


def _run_sign(
    artifact_path: Path,
    artifact_kind: str,
    private_key_paths: Sequence[Path],
    output_path: Path,
    password_env: str | None,
    output_format: str,
) -> int:
    report = sign_evidence_artifact(
        artifact_path,
        artifact_kind=artifact_kind,
        private_key_paths=private_key_paths,
        output_path=output_path,
        password_env=password_env,
    )
    document = report.to_dict()
    _emit_document(
        document,
        output_format,
        [
            "Detached signature: PASS",
            f"Artifact kind: {report.artifact_kind}",
            f"Artifact SHA-256: {report.artifact_sha256}",
            f"Signatures written: {report.signature_count}",
            f"Sidecar: {output_path}",
            "Private key material emitted: no",
        ],
    )
    return int(ExitCode.SUCCESS)


def _run_verify_signature(
    artifact_path: Path,
    artifact_kind: str,
    signature_path: Path,
    trust_policy_path: Path,
    output_format: str,
) -> int:
    report = verify_evidence_signature(
        artifact_path,
        artifact_kind=artifact_kind,
        signature_path=signature_path,
        trust_policy_path=trust_policy_path,
    )
    _emit_document(
        report.to_dict(),
        output_format,
        [
            "Detached signature verification: PASS",
            f"Artifact kind: {report.artifact_kind}",
            f"Artifact SHA-256: {report.artifact_sha256}",
            f"Trusted distinct keys: {report.distinct_trusted_key_count}",
            f"Required threshold: {report.threshold}",
            "Trust policy source: explicitly supplied offline file",
            "Endpoint contacted: no",
        ],
    )
    return int(ExitCode.SUCCESS)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a stable process exit code."""
    parser = build_parser()
    raw_arguments = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--format=json" in raw_arguments or any(
        raw_arguments[index] == "--format"
        and index + 1 < len(raw_arguments)
        and raw_arguments[index + 1] == "json"
        for index in range(len(raw_arguments))
    )
    if json_requested:
        parser_error_output = io.StringIO()
        try:
            with contextlib.redirect_stderr(parser_error_output):
                arguments = parser.parse_args(raw_arguments)
        except SystemExit as exc:
            if exc.code == 0:
                raise
            _emit_cli_error(
                "json",
                "inferseal: invalid command arguments: "
                + parser_error_output.getvalue().strip(),
                ExitCode.INVALID_INPUT,
            )
            return int(ExitCode.INVALID_INPUT)
    else:
        arguments = parser.parse_args(raw_arguments)
    if arguments.command is None:
        parser.print_help()
        return int(ExitCode.SUCCESS)

    try:
        if arguments.command in {"discover", "inspect"}:
            return _run_discover(
                arguments.target, arguments.contract_out, arguments.output_format
            )
        if arguments.command == "contract":
            if arguments.contract_command == "freeze":
                return _run_contract_freeze(
                    arguments.target, arguments.out, arguments.output_format
                )
            if arguments.contract_command == "diff":
                return _run_contract_diff(
                    arguments.target, arguments.lock, arguments.output_format
                )
        if arguments.command == "test":
            return _run_test(
                arguments.target,
                arguments.suite,
                arguments.output_format,
                arguments.profile,
                arguments.report,
            )
        if arguments.command == "benchmark":
            return _run_benchmark(
                arguments.target,
                arguments.suite,
                arguments.case_id,
                arguments.requests,
                arguments.warmup,
                arguments.max_duration_seconds,
                arguments.output_format,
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
                arguments.output_format,
                arguments.profile,
            )
        if arguments.command == "parity":
            return _run_parity(
                arguments.capsule,
                arguments.target,
                arguments.report,
                arguments.output_format,
                arguments.profile,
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
                arguments.output_format,
                arguments.profile,
            )
        if arguments.command == "verify":
            return _run_verify(
                arguments.receipt,
                arguments.policy,
                arguments.target,
                arguments.suite,
                arguments.contract_lock,
                arguments.baseline_target,
                arguments.output_format,
            )
        if arguments.command == "capsule":
            if arguments.capsule_command == "export":
                return _run_capsule_export(
                    arguments.suite,
                    arguments.case_id,
                    arguments.policy,
                    arguments.contract_lock,
                    arguments.out,
                    arguments.output_format,
                )
            if arguments.capsule_command == "verify":
                return _run_capsule_verify(arguments.capsule, arguments.output_format)
        if arguments.command == "replay":
            return _run_replay(
                arguments.capsule,
                arguments.target,
                arguments.report,
                arguments.output_format,
            )
        if arguments.command == "sign":
            return _run_sign(
                arguments.artifact,
                arguments.artifact_kind,
                arguments.private_key,
                arguments.out,
                arguments.password_env,
                arguments.output_format,
            )
        if arguments.command == "verify-signature":
            return _run_verify_signature(
                arguments.artifact,
                arguments.artifact_kind,
                arguments.signature,
                arguments.trust_policy,
                arguments.output_format,
            )
        parser.error("unknown command")
    except ConfigurationError as exc:
        _emit_cli_error(
            arguments.output_format,
            f"inferseal: invalid input: {exc}",
            ExitCode.INVALID_INPUT,
        )
        return int(ExitCode.INVALID_INPUT)
    except IntegrityError as exc:
        _emit_cli_error(
            arguments.output_format,
            f"inferseal: integrity verification failed: {exc}",
            ExitCode.INTEGRITY_ERROR,
        )
        return int(ExitCode.INTEGRITY_ERROR)
    except ValidationError as exc:
        _emit_cli_error(
            arguments.output_format,
            f"inferseal: invalid input: {exc}",
            ExitCode.INVALID_INPUT,
        )
        return int(ExitCode.INVALID_INPUT)
    except InferSealError as exc:
        _emit_cli_error(
            arguments.output_format,
            f"inferseal: operation failed ({exc.diagnostic_code}): {exc}",
            ExitCode.EXECUTION_ERROR,
        )
        return int(ExitCode.EXECUTION_ERROR)
    except Exception:
        _emit_cli_error(
            arguments.output_format,
            "inferseal: unexpected internal error (diagnostic code INTERNAL_ERROR)",
            ExitCode.INTERNAL_ERROR,
        )
        return int(ExitCode.INTERNAL_ERROR)
