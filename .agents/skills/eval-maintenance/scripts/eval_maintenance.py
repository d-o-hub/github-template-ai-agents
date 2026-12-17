#!/usr/bin/env python3
"""Offline maintenance triage for behavioral skill evals (`eval-maintenance/v1`).

This tool does not run a model and does not replace a behavioral run. It reads
two stored `behavioral-eval/v1` reports — the revision that was reviewed and the
proposed revision — and decides, per case, what changed and whether the change
may stand. Aggregate floors alone cannot answer that: two cases can exchange
success and leave the overall pass rate untouched.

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

# The path shim below imports the sibling rules module and the template libs.
# pylint: disable=wrong-import-position,import-error
import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).parent))

from lib.behavioral_contract import SEPARATOR_DOUBLE, SEPARATOR_SINGLE  # noqa: E402

from maintenance_lib import (  # noqa: E402
    VERDICT_OK,
    _load_json,
    _load_report,
    check_proposal,
    compare_reports,
)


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
        lines.append(
            f"  {case['case_id']}: {case['status']} "
            f"({case['before']} -> {case['after']}) - {detail}"
        )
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
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    compare = subparsers.add_parser("compare", help="compare two stored behavioral reports")
    compare.add_argument("--skill", default="", help="skill name recorded in the blessed baseline")
    compare.add_argument("--baseline-report", required=True, help="report of the reviewed revision")
    compare.add_argument(
        "--candidate-report", required=True, help="report of the proposed revision"
    )
    compare.add_argument("--blessed-baseline", help="blessed baseline document with the floors")
    compare.add_argument("--changed-paths", default="", help="comma-separated changed paths")
    compare.add_argument("--scope-map", help="JSON file mapping path globs to case ids")
    compare.add_argument("--format", choices=("text", "json"), default="text")

    proposal = subparsers.add_parser(
        "check-proposal", help="validate a proposed case or baseline change"
    )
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
    return 0 if result["verdict"] == VERDICT_OK else 1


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
