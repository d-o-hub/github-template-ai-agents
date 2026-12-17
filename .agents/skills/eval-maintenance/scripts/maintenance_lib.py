"""Comparison and proposal rules for `eval-maintenance/v1` (no CLI, no model).

Imported by `eval_maintenance.py`. Reuses `validate_baseline` and
`compare_to_baseline` from `scripts/lib/behavioral_scoring.py` so blessed floors
keep exactly their existing semantics.
"""

from __future__ import annotations

# The path shim below imports the template libraries by their runtime location.
# pylint: disable=wrong-import-position,import-error
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lib.behavioral_contract import SCHEMA_VERSION  # noqa: E402
from lib.behavioral_scoring import compare_to_baseline, validate_baseline  # noqa: E402

MAINTENANCE_SCHEMA = "eval-maintenance/v1"
PRIMARY_CONFIGURATION = "with_skill"
# Verdict constants avoid the word a secret scanner reads as a credential; the
# report schema itself is unchanged (see scripts/lib/behavioral_scoring.py).
VERDICT_OK = "PASS"
REGRESSION = "REGRESSION"
INCONCLUSIVE = "INCONCLUSIVE"
OUTCOME_KEYS = ("pass", "fail", "blocked", "not_run")
GRADED = ("pass", "fail")
UNGRADED = ("blocked", "not_run")
CHANGE_KINDS = (
    "changed-requirement",
    "behavior-preserving-refactor",
    "stale-expectation",
    "grader-change",
    "pre-existing-bug",
)


def _load_json(path: Path) -> Any:
    """Load a JSON document, raising for unreadable or invalid content."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def _load_report(path: Path) -> dict[str, Any]:
    """Load a behavioral report and require the fields this tool reads."""
    report = _load_json(path)
    if not isinstance(report, dict):
        raise ValueError(f"{path}: report must be a JSON object")
    if not isinstance(report.get("cases"), list):
        raise ValueError(f"{path}: report must carry a 'cases' array")
    return report


def _case_index(report: dict[str, Any]) -> dict[Any, dict[str, Any]]:
    """Index a report's cases by case id."""
    index: dict[Any, dict[str, Any]] = {}
    for case in report.get("cases", []):
        if isinstance(case, dict) and case.get("case_id") is not None:
            index[case["case_id"]] = case
    return index


def _graded_status(
    before_verdict: Any,
    after_verdict: Any,
    known_defect: Any,
) -> tuple[str, str, str | None]:
    """Classify a case that carries a verdict on both revisions."""
    if before_verdict == "pass" and after_verdict == "fail":
        return "regressed", "passed on the reviewed revision, fails on the proposed one", None
    if before_verdict == "fail" and after_verdict == "pass":
        return "fixed", "failed on the reviewed revision, passes on the proposed one", None
    if before_verdict != "fail" or after_verdict != "fail":
        return f"unchanged-{after_verdict}", "", None
    reference = (known_defect or {}).get("reference")
    if reference:
        return "known-defect", f"fails on both revisions; tracked defect {reference}", reference
    return (
        "unattributed-failure",
        "fails on both revisions without a defect reference",
        None,
    )


def _classify(
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
) -> dict[str, Any]:
    """Classify one case across the reviewed and the proposed revision."""
    if before is None:
        status, reason, reference = "added", "no reviewed evidence for this case yet", None
    elif after is None:
        status, reason, reference = (
            "dropped",
            "the proposed report no longer carries this case",
            None,
        )
    elif before.get("verdict") in UNGRADED or after.get("verdict") in UNGRADED:
        status = "gap"
        reason = (
            f"not graded ({before.get('verdict')} -> {after.get('verdict')}); "
            "no verdict to compare"
        )
        reference = None
    else:
        status, reason, reference = _graded_status(
            before.get("verdict"), after.get("verdict"), after.get("known_defect")
        )
    return {
        "before": None if before is None else before.get("verdict"),
        "after": None if after is None else after.get("verdict"),
        "status": status,
        "reason": reason,
        "defect_reference": reference,
    }


def _verdict_counts(report: dict[str, Any]) -> dict[str, int]:
    """Count per-case verdicts, so an aggregate can be recomputed."""
    counts = dict.fromkeys(OUTCOME_KEYS, 0)
    for case in report.get("cases", []):
        verdict = case.get("verdict") if isinstance(case, dict) else None
        if verdict in counts:
            counts[verdict] += 1
    return counts


def _is_consistent(reported: Any, rate: float | None) -> bool:
    """Decide whether a reported aggregate matches the per-case verdicts."""
    if isinstance(reported, (int, float)) and not isinstance(reported, bool):
        return rate is not None and abs(reported - rate) <= 1e-6
    return reported is None or rate is None


def _rescore(report: dict[str, Any]) -> dict[str, Any]:
    """Recompute the case pass rate from verdicts and compare it with the report."""
    counts = _verdict_counts(report)
    denominator = counts["pass"] + counts["fail"]
    rate = None if not denominator else round(counts["pass"] / denominator, 6)
    configuration = (report.get("configurations") or {}).get(PRIMARY_CONFIGURATION) or {}
    reported = configuration.get("case_pass_rate")
    return {
        "counts": counts,
        "case_pass_rate": rate,
        "reported": reported,
        "consistent": _is_consistent(reported, rate),
    }


def _scope(
    changed_paths: list[str],
    scope_map: dict[str, Any] | None,
) -> tuple[list[int] | None, list[str]]:
    """Map changed paths to case ids; unknown scope demands every case."""
    if not changed_paths:
        return None, []
    patterns = (scope_map or {}).get("paths") or {}
    wanted: set[int] = set()
    gaps: list[str] = []
    for path in changed_paths:
        matched: set[int] = set()
        for pattern, ids in patterns.items():
            if fnmatch.fnmatch(path, pattern):
                matched.update(int(case_id) for case_id in ids)
        if not matched:
            gaps.append(f"unknown scope for {path}: every case is required")
            return None, gaps
        wanted.update(matched)
    return sorted(wanted), gaps


def _exchange_cases(
    cases: list[dict[str, Any]],
    before_rate: dict[str, Any],
    after_rate: dict[str, Any],
) -> list[Any]:
    """Name cases that swapped success at an unchanged overall score."""
    before = before_rate["case_pass_rate"] or 0
    after = after_rate["case_pass_rate"] or 0
    if abs(before - after) > 1e-6:
        return []
    return [case["case_id"] for case in cases if case["status"] == "regressed"]


def compare_reports(  # pylint: disable=too-many-arguments,too-many-locals
    # pylint: disable=too-many-positional-arguments
    baseline_report: dict[str, Any],
    candidate_report: dict[str, Any],
    baseline: dict[str, Any] | None = None,
    skill_name: str = "",
    changed_paths: list[str] | None = None,
    scope_map: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two reports case by case and decide the maintenance verdict."""
    before_cases = _case_index(baseline_report)
    after_cases = _case_index(candidate_report)
    cases, regressions, gaps = _case_entries(before_cases, after_cases)
    gaps.extend(_schema_gaps(baseline_report, candidate_report))
    before_rate = _rescore(baseline_report)
    after_rate = _rescore(candidate_report)
    gaps.extend(_aggregate_gaps(after_rate))
    scope_cases, scope_gaps = _scope(changed_paths or [], scope_map)
    gaps.extend(scope_gaps)
    gaps.extend(_scope_case_gaps(scope_cases, after_cases))
    floor_regressions, baseline_gaps = _baseline_findings(
        baseline, candidate_report, skill_name
    )
    gaps.extend(baseline_gaps)
    return {
        "schema_version": MAINTENANCE_SCHEMA,
        "skill_name": skill_name,
        "verdict": _verdict(regressions, floor_regressions, gaps),
        "cases": cases,
        "regressions": regressions,
        "floor_regressions": floor_regressions,
        "gaps": gaps,
        "aggregate": {
            "before": before_rate,
            "after": after_rate,
            "score_unchanged": abs(
                (before_rate["case_pass_rate"] or 0) - (after_rate["case_pass_rate"] or 0)
            )
            <= 1e-6,
            "exchanged_success": _exchange_cases(cases, before_rate, after_rate),
        },
        "scope_cases": scope_cases,
        "requires_new_fixture": any(case["status"] == "added" for case in cases),
        "comparison_note": (
            "Per-case verdicts decide the outcome; aggregate floors are reported "
            "alongside them and never override a case that regressed."
        ),
    }


def _schema_gaps(baseline_report: dict[str, Any], candidate_report: dict[str, Any]) -> list[str]:
    """Report an incompatible schema instead of comparing unlike reports."""
    before_schema = baseline_report.get("schema_version")
    after_schema = candidate_report.get("schema_version")
    if before_schema != after_schema:
        return [
            f"incompatible reports: {before_schema!r} versus {after_schema!r}; "
            "no case comparison is valid"
        ]
    if before_schema != SCHEMA_VERSION:
        return [f"incompatible schema {before_schema!r}: expected {SCHEMA_VERSION!r}"]
    return []


def _case_entries(
    before_cases: dict[Any, dict[str, Any]],
    after_cases: dict[Any, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Build per-case entries and the regressions and gaps they imply."""
    cases: list[dict[str, Any]] = []
    regressions: list[str] = []
    gaps: list[str] = []
    for case_id in sorted(set(before_cases) | set(after_cases), key=str):
        entry = {"case_id": case_id}
        entry.update(_classify(before_cases.get(case_id), after_cases.get(case_id)))
        if entry["status"] == "regressed":
            regressions.append(f"case {case_id}: {entry['reason']}")
        elif entry["status"] in ("dropped", "gap", "unattributed-failure"):
            gaps.append(f"case {case_id}: {entry['reason']}")
        elif entry["status"] == "added" and entry["after"] not in GRADED:
            gaps.append(f"case {case_id}: {entry['reason']}")
        cases.append(entry)
    return cases, regressions, gaps


def _aggregate_gaps(after_rate: dict[str, Any]) -> list[str]:
    """Reject a report whose aggregate disagrees with its own verdicts."""
    if after_rate["consistent"]:
        return []
    return [
        "the proposed report's aggregate case pass rate "
        f"({after_rate['reported']}) disagrees with its per-case verdicts "
        f"({after_rate['case_pass_rate']}); rescore consistently"
    ]


def _scope_case_gaps(
    scope_cases: list[int] | None,
    after_cases: dict[Any, dict[str, Any]],
) -> list[str]:
    """Name every scoped case the proposed run failed to grade."""
    if scope_cases is None:
        return []
    gaps: list[str] = []
    for case_id in scope_cases:
        if case_id not in after_cases:
            gaps.append(f"required case {case_id} was not covered by the proposed run")
        elif after_cases[case_id].get("verdict") in UNGRADED:
            gaps.append(f"required case {case_id} is not graded in the proposed run")
    return gaps


def _baseline_findings(
    baseline: dict[str, Any] | None,
    candidate_report: dict[str, Any],
    skill_name: str,
) -> tuple[list[str], list[str]]:
    """Return floor regressions and gaps from the blessed baseline."""
    if baseline is None:
        return [], []
    issues = validate_baseline(baseline, skill_name) if skill_name else []
    if issues:
        return [], [f"blessed baseline: {issue}" for issue in issues]
    comparison = compare_to_baseline(candidate_report, baseline)
    regressions = [
        f"{item['metric']} measured {item['measured']} below blessed floor {item['floor']}"
        for item in comparison["regressions"]
    ]
    gaps = [f"blessed baseline: {gap}" for gap in comparison["coverage_gaps"]]
    return regressions, gaps


def _verdict(regressions: list[str], floor_regressions: list[str], gaps: list[str]) -> str:
    """Reduce findings: a regression dominates, then a gap, then a pass."""
    if regressions or floor_regressions:
        return REGRESSION
    if gaps:
        return INCONCLUSIVE
    return VERDICT_OK


def _blank(value: Any) -> bool:
    """Return True for a missing, non-string or whitespace-only value."""
    return not isinstance(value, str) or not value.strip()


def _proposal_identity_errors(proposal: dict[str, Any]) -> list[str]:
    """Check the scalar fields every proposal must carry."""
    errors: list[str] = []
    if proposal.get("schema_version") != MAINTENANCE_SCHEMA:
        errors.append(f"proposal schema_version must be {MAINTENANCE_SCHEMA!r}")
    if _blank(proposal.get("skill_name")):
        errors.append("proposal requires a non-empty skill_name")
    if proposal.get("change_kind") not in CHANGE_KINDS:
        errors.append(f"proposal change_kind must be one of {list(CHANGE_KINDS)}")
    return errors


def _assertion_errors(label: str, case: dict[str, Any]) -> list[str]:
    """Reject an assertion list that asserts nothing."""
    assertions = case.get("assertions")
    if not isinstance(assertions, list) or not assertions:
        return [f"{label}: an empty assertion cannot be proposed"]
    if any(_blank(assertion) for assertion in assertions):
        return [f"{label}: assertions must be non-empty strings"]
    return []


def _provenance_errors(label: str, case: dict[str, Any]) -> list[str]:
    """Reject a case written after the fact or downgraded without review."""
    errors = [
        f"{label}: {field} must be written before execution"
        for field in ("expected_behavior", "independent_source", "rationale", "evidence")
        if _blank(case.get(field))
    ]
    reviewed = case.get("reviewed") is True and not _blank(case.get("reviewed_by"))
    if case.get("downgrade") and not reviewed:
        errors.append(f"{label}: unreviewed expectation downgrade")
    if case.get("baseline_verdict") == "fail" and case.get("candidate_verdict") == "fail":
        errors.append(
            f"{label}: fails on both revisions, so no rewrite is authorized; "
            "fix the behavior or record a defect reference"
        )
    return errors


def _case_errors(case: Any, index: int, seen: set[Any]) -> list[str]:
    """Validate one proposed case against the maintenance rules."""
    label = f"case #{index}"
    if not isinstance(case, dict):
        return [f"{label}: must be an object"]
    case_id = case.get("case_id")
    if isinstance(case_id, bool) or not isinstance(case_id, int):
        return [f"{label}: case_id must be an integer"]
    if case_id in seen:
        return [f"{label}: duplicate case_id {case_id}"]
    seen.add(case_id)
    label = f"case {case_id}"
    return _assertion_errors(label, case) + _provenance_errors(label, case)


def _baseline_replacement_errors(baseline: Any, skill_name: str) -> list[str]:
    """Reject an accidental or unexplained baseline replacement."""
    if not isinstance(baseline, dict):
        return ["baseline replacement must be an object"]
    errors = [
        f"baseline replacement: {issue}"
        for issue in validate_baseline(baseline, skill_name)
    ]
    note = baseline.get("note")
    if _blank(note if isinstance(note, str) else ""):
        errors.append(
            "baseline replacement requires a note; an unexplained replacement "
            "looks accidental"
        )
    return errors


def check_proposal(proposal: dict[str, Any]) -> dict[str, Any]:
    """Validate a proposed case or baseline change; never apply it."""
    errors = _proposal_identity_errors(proposal)
    cases = proposal.get("cases")
    if not isinstance(cases, list):
        errors.append("proposal requires a 'cases' array")
        cases = []
    seen: set[Any] = set()
    for index, case in enumerate(cases):
        errors.extend(_case_errors(case, index, seen))
    baseline = proposal.get("baseline")
    if baseline is not None:
        errors.extend(_baseline_replacement_errors(baseline, str(proposal.get("skill_name", ""))))
    return {
        "schema_version": MAINTENANCE_SCHEMA,
        "ok": not errors,
        "errors": errors,
        "checked_cases": len(cases),
        "baseline_replaced": baseline is not None,
    }
