#!/usr/bin/env python3
"""Validate .agents/metrics/ JSONL entries.

Single validation authority for per-agent metrics files, shared by
scripts/quality_gate.sh and .github/workflows/validate-metrics.yml so the
local gate and CI enforce the same rules instead of two drifting copies.
The rule set is the union of the two checks this script replaced:

- every non-blank line is valid JSON and a JSON object;
- every entry has the required fields: timestamp, agent, task;
- timestamp is a string in strict UTC form YYYY-MM-DDTHH:MM:SSZ (the
  format scripts/normalize-metrics-timestamps.sh normalizes to);
- entries with abstained=true additionally require abstention_reason,
  stopped_at_step (integer >= 0) and infeasibility_signals (array).

Usage:
    python3 scripts/lib/validate_metrics.py <metrics_dir>
    python3 scripts/lib/validate_metrics.py <metrics_file.jsonl>

The target must resolve inside the repository root (scripts/lib/paths.py
validates it): both callers — the quality gate and the workflow — pass an
in-repo path, and the command line itself is untrusted input.

A directory is scanned for metrics-*.jsonl files; other file names are
ignored, matching the metrics-*.jsonl glob both former checks used. An
empty or missing directory is valid (nothing has been logged yet).

Exit status: 0 = valid, 1 = invalid input or validation failure.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from paths import PathValidationError, validate_safe_path

REPO_ROOT = Path(__file__).resolve().parents[2]

TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
REQUIRED_FIELDS = ("timestamp", "agent", "task")
ABSTENTION_REQUIRED_FIELDS = (
    "abstention_reason",
    "stopped_at_step",
    "infeasibility_signals",
)


def entry_errors(entry: object, location: str) -> list[str]:
    """Return the rule violations for one parsed JSONL entry.

    ``location`` is a "path:line" prefix used in every message.
    """
    if not isinstance(entry, dict):
        return [f"{location}: entry is not a JSON object"]

    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in entry:
            errors.append(f"{location}: missing required field '{field}'")

    timestamp = entry.get("timestamp")
    if not isinstance(timestamp, str) or not TIMESTAMP_RE.match(timestamp):
        errors.append(
            f"{location}: bad timestamp {timestamp!r}"
            " - must be YYYY-MM-DDTHH:MM:SSZ"
        )

    if entry.get("abstained") is True:
        for field in ABSTENTION_REQUIRED_FIELDS:
            if field not in entry:
                errors.append(
                    f"{location}: abstained=true requires field '{field}'"
                )
        if "stopped_at_step" in entry:
            stopped = entry["stopped_at_step"]
            if not isinstance(stopped, int) or stopped < 0:
                errors.append(
                    f"{location}: stopped_at_step must be integer >= 0"
                )
        if "infeasibility_signals" in entry:
            if not isinstance(entry["infeasibility_signals"], list):
                errors.append(
                    f"{location}: infeasibility_signals must be an array"
                )
    return errors


def _parse_entry(line: str, location: str) -> tuple[object | None, str | None]:
    """Parse one JSONL line into (entry, None) or (None, error)."""
    try:
        return json.loads(line), None
    except json.JSONDecodeError as exc:
        return None, f"{location}: invalid JSON: {exc}"


def validate_file(path: Path) -> tuple[list[str], int]:
    """Validate one JSONL file. Returns (errors, entry_count)."""
    errors: list[str] = []
    entries = 0
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return [f"{path}: not valid UTF-8 text: {exc}"], 0

    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        entries += 1
        location = f"{path}:{line_no}"
        entry, parse_error = _parse_entry(line, location)
        if parse_error is not None:
            errors.append(parse_error)
            continue
        errors.extend(entry_errors(entry, location))
    return errors, entries


def collect_metrics_files(path: Path) -> list[Path] | None:
    """Resolve the target to a list of JSONL files.

    Returns None when the path cannot be a valid target at all (a missing
    *.jsonl file). A missing directory is not an error: it means no metrics
    have been recorded yet, which the workflow's empty-glob behaviour this
    script replaced already treated as valid.
    """
    if path.is_dir():
        return sorted(p for p in path.glob("metrics-*.jsonl") if p.is_file())
    if path.is_file():
        return [path]
    if path.suffix == ".jsonl":
        return None
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="validate_metrics.py",
        description=(
            "Validate .agents/metrics JSONL entries "
            "(shared by the quality gate and the validate-metrics workflow)."
        ),
        epilog=(
            "rules: valid JSON object per line; required fields "
            "timestamp/agent/task; timestamp as YYYY-MM-DDTHH:MM:SSZ; "
            "abstained=true requires abstention_reason, stopped_at_step "
            "(integer >= 0) and infeasibility_signals (array). "
            "A directory is scanned for metrics-*.jsonl files only; "
            "an empty or missing directory is valid."
        ),
    )
    parser.add_argument(
        "path",
        help="a metrics-*.jsonl file, or a directory containing them",
    )
    args = parser.parse_args(argv)
    # The path comes from the command line, so treat it as untrusted input:
    # keep it inside the repository root (python:S8707).
    try:
        path = validate_safe_path(args.path, REPO_ROOT, "path")
    except PathValidationError as exc:
        print(f"error: {exc}")
        return 1

    files = collect_metrics_files(path)
    if files is None:
        print(f"error: no such file: {path}")
        return 1

    if not files:
        print(f"No per-agent metrics files to validate ({path})")
        return 0

    all_errors: list[str] = []
    total_entries = 0
    for metrics_file in files:
        print(f"Checking {metrics_file}...")
        errors, entries = validate_file(metrics_file)
        all_errors.extend(errors)
        total_entries += entries

    if all_errors:
        print("metrics validation FAILED:")
        for error in all_errors:
            print(f"  {error}")
        return 1

    print(
        f"metrics validation PASSED "
        f"({total_entries} entries across {len(files)} files)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
