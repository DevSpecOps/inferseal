"""Replay verified capsules against one explicitly selected KServe V2 target."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from inferseal import __version__
from inferseal.application.contract_lock import ChangeClass, ContractDiff, diff_contract
from inferseal.application.discovery import DiscoveryReport, discover_target
from inferseal.application.golden_testing import GoldenSuiteReport, run_golden_suite
from inferseal.configuration.target import TargetConfig
from inferseal.domain.errors import InferSealError, InternalError
from inferseal.domain.outcomes import GateOutcome
from inferseal.evidence.capsule import ReplayCapsule
from inferseal.evidence.input_fingerprints import redacted_target_document


def _timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _discovery_outcome(report: DiscoveryReport) -> GateOutcome:
    return GateOutcome.FAIL if report.outcome is GateOutcome.FAIL else GateOutcome.ERROR


@dataclass(frozen=True, slots=True)
class ReplayReport:
    """Safe replay result; explicit fixture values remain out of the report."""

    # The report contains a ReplayCapsule and optional ContractDiff.
    __hash__ = None  # type: ignore[assignment]

    capsule: ReplayCapsule
    target: TargetConfig
    discovery: DiscoveryReport | None
    contract_diff: ContractDiff | None
    golden_report: GoldenSuiteReport | None
    outcome: GateOutcome
    started_at: str
    completed_at: str
    elapsed_seconds: float
    diagnostic_code: str | None = None
    summary: str = ""

    def to_dict(self) -> dict[str, object]:
        value: dict[str, object] = {
            "schema_version": (
                "inferseal.capsule-replay-report.v2"
                if redacted_target_document(self.target)["schema_version"]
                != "inferseal.target-fingerprint.v1"
                else "inferseal.capsule-replay-report.v1"
            ),
            "inferseal_version": __version__,
            "outcome": self.outcome.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "capsule": {
                "sha256": self.capsule.capsule_sha256,
                "archive_bytes": self.capsule.archive_bytes,
                "case_ids": [case.case_id for case in self.capsule.suite],
                "policy_id": self.capsule.policy.policy_id,
                "contract_fingerprint": self.capsule.contract_lock.fingerprint,
            },
            "target": redacted_target_document(self.target),
            "policy_application": {
                "policy_id": self.capsule.policy.policy_id,
                "atol": self.capsule.policy.atol,
                "rtol": self.capsule.policy.rtol,
                "scope": "golden-suite-numeric-tolerances-only",
                "full_policy_gate_reexecuted": False,
            },
            "summary": self.summary,
            "semantics": {
                "capsule_treated_as_untrusted_input": True,
                "creator_authenticity_verified": False,
                "credentials_loaded_from_capsule": False,
                "target_settings_loaded_from_capsule": False,
                "automatic_post_retries": False,
                "execution_order": "sequential",
                "policy_check_set_reexecuted": False,
                "policy_scope": "golden-suite-numeric-tolerances-only",
                "payload_values_in_report": False,
                "model_correctness_or_accuracy_claimed": False,
            },
        }
        if self.discovery is not None:
            value["discovery"] = self.discovery.to_dict()
        if self.contract_diff is not None:
            value["contract_diff"] = self.contract_diff.to_dict()
        if self.golden_report is not None:
            value["golden_suite"] = self.golden_report.to_dict()
        if self.diagnostic_code is not None:
            value["diagnostic_code"] = self.diagnostic_code
        return value


def replay_capsule(
    capsule: ReplayCapsule,
    target: TargetConfig,
    *,
    environ: Mapping[str, str] | None = None,
) -> ReplayReport:
    """Verify target metadata before replay; never use capsule-supplied target/auth."""
    started_clock = time.monotonic()
    started_at = _timestamp()
    discovery: DiscoveryReport | None = None
    contract_report = None
    golden_report: GoldenSuiteReport | None = None
    outcome = GateOutcome.ERROR
    diagnostic_code: str | None = None
    summary = "Replay could not be completed"

    try:
        discovery = discover_target(target, environ=environ)
        if (
            discovery.outcome is not GateOutcome.PASS
            or discovery.model_signature is None
        ):
            outcome = _discovery_outcome(discovery)
            diagnostic_code = "REPLAY_DISCOVERY_NOT_PASS"
            summary = "Target discovery did not PASS; no inference replay was started"
        else:
            contract_report = diff_contract(
                capsule.contract_lock, discovery.model_signature
            )
            if contract_report.classification is ChangeClass.BREAKING:
                outcome = GateOutcome.FAIL
                diagnostic_code = "REPLAY_CONTRACT_BREAKING"
                summary = "Target contract has breaking changes; no golden cases were replayed"
            elif contract_report.classification is ChangeClass.UNCLASSIFIED:
                outcome = GateOutcome.ERROR
                diagnostic_code = "REPLAY_CONTRACT_UNCLASSIFIED"
                summary = "Target contract identity change is unclassified; no golden cases were replayed"
            else:
                golden_report = run_golden_suite(
                    target,
                    capsule.suite,
                    policy=capsule.policy,
                    expected_signature=discovery.model_signature,
                    environ=environ,
                )
                outcome = golden_report.outcome
                if outcome is GateOutcome.PASS:
                    summary = (
                        f"Capsule replay completed: {golden_report.passed} passed, "
                        f"{golden_report.failed} failed, {golden_report.errored} errored"
                    )
                else:
                    summary = (
                        f"Capsule replay completed with {outcome.value}: "
                        f"{golden_report.passed} passed, {golden_report.failed} failed, "
                        f"{golden_report.errored} errored"
                    )
                    diagnostic_code = "REPLAY_GOLDEN_NOT_PASS"
    except InferSealError as exc:
        outcome = GateOutcome.ERROR
        diagnostic_code = exc.diagnostic_code
        summary = "Replay stopped because a required operation could not be verified"
    except Exception:
        outcome = GateOutcome.ERROR
        diagnostic_code = InternalError.diagnostic_code
        summary = "Replay stopped because of an internal error"

    completed_at = _timestamp()
    return ReplayReport(
        capsule=capsule,
        target=target,
        discovery=discovery,
        contract_diff=contract_report,
        golden_report=golden_report,
        outcome=outcome,
        started_at=started_at,
        completed_at=completed_at,
        elapsed_seconds=max(0.0, time.monotonic() - started_clock),
        diagnostic_code=diagnostic_code,
        summary=summary,
    )
