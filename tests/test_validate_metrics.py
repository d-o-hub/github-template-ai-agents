"""Tests for scripts/lib/validate_metrics.py — the shared metrics validator.

Covers the rules ported from the two checks it replaced (the gate's jq
block and the workflow's inline python): JSONL validity, required fields,
timestamp format, and the abstention-field contract. The CLI path is
confined to the repository root (python:S8707), so the main() tests use
in-repo paths; validate_file()/entry_errors are unit-tested with tmp paths
because they receive Path objects, not command-line input.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts" / "lib"))

from validate_metrics import (  # noqa: E402
    main,
    validate_file,
)

GOOD = '{"timestamp":"2026-11-30T12:00:00Z","agent":"vibe","task":"t"}'
ABSTAINED = (
    '{"timestamp":"2026-11-30T12:00:00Z","agent":"vibe","task":"t"'
    ',"abstained":true,"abstention_reason":"r","stopped_at_step":2'
    ',"infeasibility_signals":[]}'
)


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_valid_file_passes(tmp_path):
    path = write(tmp_path, "metrics-x.jsonl", GOOD + "\n" + ABSTAINED + "\n")
    errors, entries = validate_file(path)
    assert errors == []
    assert entries == 2


def test_invalid_json_line_fails(tmp_path):
    path = write(tmp_path, "metrics-x.jsonl", "{not json}\n")
    errors, entries = validate_file(path)
    assert entries == 1
    assert len(errors) == 1
    assert "invalid JSON" in errors[0]


def test_missing_required_field_fails(tmp_path):
    path = write(tmp_path, "metrics-x.jsonl", '{"agent":"vibe"}\n')
    errors, _ = validate_file(path)
    assert any("missing required field" in e for e in errors)
    assert any("bad timestamp" in e for e in errors)


def test_bad_timestamp_fails(tmp_path):
    entry = '{"timestamp":"2026-11-30 12:00:00","agent":"a","task":"t"}'
    path = write(tmp_path, "metrics-x.jsonl", entry + "\n")
    errors, _ = validate_file(path)
    assert len(errors) == 1
    assert "bad timestamp" in errors[0]


def test_abstention_rules(tmp_path):
    missing_reason = (
        '{"timestamp":"2026-11-30T12:00:00Z","agent":"a","task":"t"'
        ',"abstained":true,"stopped_at_step":-1,"infeasibility_signals":{}}'
    )
    path = write(tmp_path, "metrics-x.jsonl", missing_reason + "\n")
    errors, _ = validate_file(path)
    assert any("abstention_reason" in e for e in errors)
    assert any("stopped_at_step must be integer >= 0" in e for e in errors)
    assert any("infeasibility_signals must be an array" in e for e in errors)


def test_non_utf8_fails(tmp_path):
    path = tmp_path / "metrics-x.jsonl"
    path.write_bytes(b"\xff\xfe not utf8")
    errors, entries = validate_file(path)
    assert errors and entries == 0


def test_main_accepts_repo_metrics_dir():
    assert main([str(REPO_ROOT / ".agents" / "metrics")]) == 0


def test_main_rejects_path_outside_repo(tmp_path):
    assert main([str(tmp_path)]) == 1


def test_main_rejects_missing_jsonl_file(tmp_path):
    assert main([str(tmp_path / "nope.jsonl")]) == 1
