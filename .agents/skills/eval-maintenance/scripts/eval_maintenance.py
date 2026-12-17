#!/usr/bin/env python3
"""Offline maintenance triage for behavioral skill evals (`eval-maintenance/v1`).

This tool does not run a model and does not replace a behavioral run. It reads
two stored `behavioral-eval/v1` reports — the revision that was reviewed and the
proposed revision — and decides, per case, what changed and whether the change
may stand. Aggregate floors alone cannot answer that: two cases can exchange
success and leave the overall pass rate untouched.

Reused from the template instead of reimplemented:

* `scripts/lib/behavioral_contract.py` — schema constants and separators
* `scripts/lib/behavioral_scoring.py` — `validate_baseline` and
  `compare_to_baseline`, so blessed floors keep their existing semantics

Usage:
    python3 eval_maintenance.py compare \\
        --skill <name> --baseline-report OLD.json --candidate-report NEW.json \\
        [--blessed-baseline <skill>/evals/behavioral-baseline.json] \\
        [--changed-paths a,b] [--scope-map scope-map.json] [--format text|json]

    python3 eval_maintenance.py check-proposal --proposal proposal.json \\
        [--format text|json]

Exit codes:
    0  the comparison is PASS (or the proposal is acceptable)
    1  the comparison is REGRESSION or INCONCLUSIVE (or the proposal is rejected)
    2  usage or malformed input
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lib.behavioral_contract import (  # noqa: E402
    SCHEMA_VERSION,
    SEPARATOR_DOUBLE,
    SEPARATOR_SINGLE,
)
from lib.behavioral_scoring import compare_to_baseline, validate_baseline  # noqa: E402

MAINTENANCE_SCHEMA = "eval-maintenance/v1"
PRIMARY_CONFIGURATION = "with_skill"
PASS = "PASS"
REGRESSION = "REGRESSION"
INCONCLUSIVE = "INCONCLUSIVE"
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


def _classify(before: dict[str, Any] | None, after: dict[str, Any] | None) -> dict[str, Any]:
    """Classify one case across the reviewed and the proposed revision."""
    before_verdict = None if before is None else before.get("verdict")
    after_verdict = None if after is None else after.get("verdict")
    entry: dict[str, Any] = {
        "before": before_verdict,
        "after": after_verdict,
        "status": "unchanged",
        "reason": "",
        "defect_reference": None,
    }
    if before is None:
        entry["status"] = "added"
        entry["reason"] = "no reviewed evidence for this case yet"
        return entry
    if after is None:
        entry["status"] = "dropped"
        entry["reason"] = "the proposed report no longer carries this case"
        return entry
    if before_verdict in UNGRADED or after_verdict in UNGRADED:
        entry["status"] = "gap"
        entry["reason"] = f"not graded ({before_verdict} -> {after_verdict}); no verdict to compare"
        return entry
    if before_verdict == "pass" and after_verdict == "fail":
        entry["status"] = "regressed"
        entry["reason"] = "passed on the reviewed revision, fails on the proposed one"
        return entry
    if before_verdict == "fail" and after_verdict == "pass":
        entry["status"] = "fixed"
        entry["reason"] = "failed on the reviewed revision, passes on the proposed one"
        return entry
    if before_verdict == "fail" and after_verdict == "fail":
        reference = (after.get("known_defect") or {}).get("reference")
        if reference:
            entry["status"] = "known-defect"
            entry["defect_reference"] = reference
            entry["reason"] = f"fails on both revisions; tracked defect {reference}"
        else:
            entry["status"] = "unattributed-failure"
            entry["reason"] = "fails on both revisions without a defect reference"
        return entry
    entry["status"] = f"unchanged-{after_verdict}"
    return entry


def _rescore(report: dict[str, Any]) -> dict[str, Any]:
    """Recompute the case pass rate from verdicts and compare it with the report."""
    counts = {"pass": 0, "fail": 0, "blocked": 0, "not_run": 0}
    for case in report.get("cases", []):
        verdict = case.get("verdict") if isinstance(case, dict) else None
        if verdict in counts:
            counts[verdict] += 1
    denominator = counts["pass"] + counts["fail"]
    rate = None if denominator == 0 else round(counts["pass"] / denominator, 6)
    configuration = (report.get("configurations") or {}).get(PRIMARY_CONFIGURATION) or {}
    reported = configuration.get("case_pass_rate")
    consistent = True
    if isinstance(reported, (int, float)) and not isinstance(reported, bool):
        consistent = rate is not None and abs(reported - rate) <= 1e-6
    elif reported is not None and rate is not None:
        consistent = False
    return {"counts": counts, "case_pass_rate": rate, "reported": reported, "consistent": consistent}


def _scope(changed_paths: list[str], scope_map: dict[str, Any] | None) -> tuple[list[int] | None, list[str]]:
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


def compare_reports(
    baseline_report: dict[str, Any],
    candidate_report: dict[str, Any],
    baseline: dict[str, Any] | None = None,
    skill_name: str = "",
    changed_paths: list[str] | None = None,
    scope_map: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two reports case by case and decide the maintenance verdict."""
    gaps: list[str] = []
    regressions: list[str] = []

    before_schema = baseline_report.get("schema_version")
    after_schema = candidate_report.get("schema_version")
    if before_schema != after_schema:
        gaps.append(
            f"incompatible reports: {before_schema!r} versus {after_schema!r}; "
            "no case comparison is valid"
        )
    elif before_schema != SCHEMA_VERSION:
        gaps.append(f"incompatible schema {before_schema!r}: expected {SCHEMA_VERSION!r}")

    before_cases = _case_index(baseline_report)
    after_cases = _case_index(candidate_report)
    cases = []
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

    before_rate = _rescore(baseline_report)
    after_rate = _rescore(candidate_report)
    if not after_rate["consistent"]:
        gaps.append(
            "the proposed report's aggregate case pass rate "
            f"({after_rate['reported']}) disagrees with its per-case verdicts "
            f"({after_rate['case_pass_rate']}); rescore consistently"
        )

    scope_cases, scope_gaps = _scope(changed_paths or [], scope_map)
    gaps.extend(scope_gaps)
    if scope_cases is not None:
        for case_id in scope_cases:
            if case_id not in after_cases:
                gaps.append(f"required case {case_id} was not covered by the proposed run")
            elif after_cases[case_id].get("verdict") in UNGRADED:
                gaps.append(f"required case {case_id} is not graded in the proposed run")

    floor_regressions: list[str] = []
    if baseline is not None:
        issues = validate_baseline(baseline, skill_name) if skill_name else []
        gaps.extend(f"blessed baseline: {issue}" for issue in issues)
        if not issues:
            comparison = compare_to_baseline(candidate_report, baseline)
            floor_regressions.extend(
                f"{item['metric']} measured {item['measured']} below blessed floor {item['floor']}"
                for item in comparison["regressions"]
            )
            gaps.extend(f"blessed baseline: {gap}" for gap in comparison["coverage_gaps"])

    if regressions or floor_regressions:
        verdict = REGRESSION
    elif gaps:
        verdict = INCONCLUSIVE
    else:
        verdict = PASS

    exchange = [
        case for case in cases
        if case["status"] == "regressed"
        and abs((before_rate["case_pass_rate"] or 0) - (after_rate["case_pass_rate"] or 0)) <= 1e-6
    ]
    return {
        "schema_version": MAINTENANCE_SCHEMA,
        "skill_name": skill_name,
        "verdict": verdict,
        "cases": cases,
        "regressions": regressions,
        "floor_regressions": floor_regressions,
        "gaps": gaps,
        "aggregate": {
            "before": before_rate,
            "after": after_rate,
            "score_unchanged": abs(
                (before_rate["case_pass_rate"] or 0) - (after_rate["case_pass_rate"] or 0)
            ) <= 1e-6,
            "exchanged_success": [case["case_id"] for case in exchange],
        },
        "scope_cases": scope_cases,
        "requires_new_fixture": any(case["status"] == "added" for case in cases),
        "comparison_note": (
            "Per-case verdicts decide the outcome; aggregate floors are reported "
            "alongside them and never override a case that regressed."
        ),
    }


def _blank(value: Any) -> bool:
    """Return True for a missing, non-string or whitespace-only value."""
    return not isinstance(value, str) or not value.strip()


def check_proposal(proposal: dict[str, Any]) -> dict[str, Any]:
    """Validate a proposed case or baseline change; never apply it."""
    errors: list[str] = []
    if proposal.get("schema_version") != MAINTENANCE_SCHEMA:
        errors.append(f"proposal schema_version must be {MAINTENANCE_SCHEMA!r}")
    if _blank(proposal.get("skill_name")):
        errors.append("proposal requires a non-empty skill_name")
    if proposal.get("change_kind") not in CHANGE_KINDS:
        errors.append(f"proposal change_kind must be one of {list(CHANGE_KINDS)}")

    cases = proposal.get("cases")
    if not isinstance(cases, list):
        errors.append("proposal requires a 'cases' array")
        cases = []
    seen: set[Any] = set()
    for index, case in enumerate(cases):
        label = f"case #{index}"
        if not isinstance(case, dict):
            errors.append(f"{label}: must be an object")
            continue
        case_id = case.get("case_id")
        if type(case_id) is not int:
            errors.append(f"{label}: case_id must be an integer")
        elif case_id in seen:
            errors.append(f"{label}: duplicate case_id {case_id}")
        else:
            seen.add(case_id)
            label = f"case {case_id}"
        assertions = case.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            errors.append(f"{label}: an empty assertion cannot be proposed")
        elif any(_blank(assertion) for assertion in assertions):
            errors.append(f"{label}: assertions must be non-empty strings")
        for field in ("expected_behavior", "independent_source", "rationale", "evidence"):
            if _blank(case.get(field)):
                errors.append(f"{label}: {field} must be written before execution")
        if case.get("downgrade") and not (
            case.get("reviewed") is True and not _blank(case.get("reviewed_by"))
        ):
            errors.append(f"{label}: unreviewed expectation downgrade")
        if case.get("baseline_verdict") == "fail" and case.get("candidate_verdict") == "fail":
            errors.append(
                f"{label}: fails on both revisions, so no rewrite is authorized; "
                "fix the behavior or record a defect reference"
            )

    baseline = proposal.get("baseline")
    if baseline is not None:
        if not isinstance(baseline, dict):
            errors.append("baseline replacement must be an object")
        else:
            issues = validate_baseline(baseline, str(proposal.get("skill_name", "")))
            errors.extend(f"baseline replacement: {issue}" for issue in issues)
            if _blank((baseline.get("note") if isinstance(baseline.get("note"), str) else "")):
                errors.append(
                    "baseline replacement requires a note; an unexplained replacement "
                    "looks accidental"
                )
    return {
        "schema_version": MAINTENANCE_SCHEMA,
        "ok": not errors,
        "errors": errors,
        "checked_cases": len(cases),
        "baseline_replaced": baseline is not None,
    }


def _render_compare(result: dict[str, Any]) -> str:
    """Render a comparison as text, reusing the report separators."""
    lines = [
        SEPARATOR_DOUBLE,
        "EVAL MAINTENANCE COMPARISON",
        SEPARATOR_DOUBLE,
        f"Skill: {result['skill_name'] or '<unnamed>'}",
        f"Verdict: {result['verdict']}",
        "",
        "PER-CASE CHANGES",
        SEPARATOR_SINGLE,
    ]
    for case in result["cases"]:
        detail = case["reason"] or "no change"
        lines.append(f"  {case['case_id']}: {case['status']} ({case['before']} -> {case['after']}) - {detail}")
    aggregate = result["aggregate"]
    lines.extend([
        "",
        "AGGREGATE FLOORS",
        SEPARATOR_SINGLE,
        f"  reviewed case pass rate: {aggregate['before']['case_pass_rate']}",
        f"  proposed case pass rate: {aggregate['after']['case_pass_rate']}",
        f"  score unchanged: {aggregate['score_unchanged']}",
        f"  exchanged success at equal score: {aggregate['exchanged_success'] or 'none'}",
        f"  proposed report self-consistent: {aggregate['after']['consistent']}",
    ])
    lines.extend(["", "REGRESSIONS", SEPARATOR_SINGLE])
    regressions = result["regressions"] + result["floor_regressions"]
    if regressions:
        lines.extend(f"  {item}" for item in regressions)
    else:
        lines.append("  none")
    lines.extend(["", "GAPS", SEPARATOR_SINGLE])
    if result["gaps"]:
        lines.extend(f"  {gap}" for gap in result["gaps"])
    else:
        lines.append("  none")
    lines.extend([
        "",
        f"New fixture required: {result['requires_new_fixture']}",
        result["comparison_note"],
    ])
    return "\n".join(lines)


def _render_proposal(result: dict[str, Any]) -> str:
    """Render a proposal check as text."""
    lines = [
        SEPARATOR_DOUBLE,
        "EVAL MAINTENANCE PROPOSAL CHECK",
        SEPARATOR_DOUBLE,
        f"Accepted: {result['ok']}",
        f"Cases checked: {result['checked_cases']}",
        f"Baseline replaced: {result['baseline_replaced']}",
        "",
        "FINDINGS",
        SEPARATOR_SINGLE,
    ]
    if result["errors"]:
        lines.extend(f"  {error}" for error in result["errors"])
    else:
        lines.append("  none")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", required=True)

    compare = subparsers.add_parser("compare", help="compare two stored behavioral reports")
    compare.add_argument("--skill", default="", help="skill name recorded in the blessed baseline")
    compare.add_argument("--baseline-report", required=True, help="report of the reviewed revision")
    compare.add_argument("--candidate-report", required=True, help="report of the proposed revision")
    compare.add_argument("--blessed-baseline", help="blessed baseline document with the floors")
    compare.add_argument("--changed-paths", default="", help="comma-separated changed paths")
    compare.add_argument("--scope-map", help="JSON file mapping path globs to case ids")
    compare.add_argument("--format", choices=("text", "json"), default="text")

    proposal = subparsers.add_parser("check-proposal", help="validate a proposed case or baseline change")
    proposal.add_argument("--proposal", required=True, help="proposal JSON file")
    proposal.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _command_compare(args: argparse.Namespace) -> int:
    """Run the compare subcommand."""
    baseline_report = _load_report(Path(args.baseline_report))
    candidate_report = _load_report(Path(args.candidate_report))
    baseline = _load_json(Path(args.blessed_baseline)) if args.blessed_baseline else None
    scope_map = _load_json(Path(args.scope_map)) if args.scope_map else None
    changed_paths = [item.strip() for item in args.changed_paths.split(",") if item.strip()]
    result = compare_reports(
        baseline_report,
        candidate_report,
        baseline=baseline,
        skill_name=args.skill,
        changed_paths=changed_paths,
        scope_map=scope_map,
    )
    print(json.dumps(result, indent=2) if args.format == "json" else _render_compare(result))
    return 0 if result["verdict"] == PASS else 1


def _command_check_proposal(args: argparse.Namespace) -> int:
    """Run the check-proposal subcommand."""
    proposal = _load_json(Path(args.proposal))
    if not isinstance(proposal, dict):
        raise ValueError(f"{args.proposal}: proposal must be a JSON object")
    result = check_proposal(proposal)
    print(json.dumps(result, indent=2) if args.format == "json" else _render_proposal(result))
    return 0 if result["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "compare":
            return _command_compare(args)
        return _command_check_proposal(args)
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
