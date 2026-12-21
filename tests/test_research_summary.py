"""Tests for scripts/lib/research_summary.py (batch research aggregation)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "lib" / "research_summary.py"


def run_summary(output_dir: Path, summary_file: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(output_dir), str(summary_file)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_aggregates_results_and_ignores_underscore_files(tmp_path):
    output_dir = tmp_path / "web_research"
    output_dir.mkdir()
    (output_dir / "a.json").write_text(
        json.dumps(
            {
                "query": "a",
                "result": {
                    "score": 1.0,
                    "metrics": {"cache_hit": True, "paid_usage": True},
                },
            }
        ),
        encoding="utf-8",
    )
    (output_dir / "b.json").write_text(
        json.dumps(
            {
                "query": "b",
                "result": {
                    "score": 0.5,
                    "metrics": {"cache_hit": False, "paid_usage": False},
                },
            }
        ),
        encoding="utf-8",
    )
    (output_dir / "_ignored.json").write_text("{}", encoding="utf-8")
    summary_file = output_dir / "_summary.json"

    result = run_summary(output_dir, summary_file)

    assert result.returncode == 0, result.stderr
    assert "Summary: 2 queries, avg score: 0.75" in result.stdout
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    assert summary["total_queries"] == 2
    assert summary["average_score"] == 0.75
    assert summary["cache_hit_rate"] == 0.5
    assert summary["paid_usage_rate"] == 0.5
    assert summary["estimated_tokens_saved"] == 2000
    assert len(summary["results"]) == 2
    assert "T" in summary["timestamp"]


def test_malformed_json_is_reported_and_skipped(tmp_path):
    output_dir = tmp_path / "web_research"
    output_dir.mkdir()
    bad_file = output_dir / "bad.json"
    bad_file.write_text("{not json", encoding="utf-8")
    (output_dir / "good.json").write_text(
        json.dumps({"result": {"score": 0.8, "metrics": {}}}),
        encoding="utf-8",
    )
    summary_file = output_dir / "_summary.json"

    result = run_summary(output_dir, summary_file)

    assert result.returncode == 0, result.stderr
    assert f"Error reading {bad_file}" in result.stdout
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    assert summary["total_queries"] == 1
    assert summary["average_score"] == 0.8


def test_empty_output_directory_writes_zero_summary(tmp_path):
    output_dir = tmp_path / "empty"
    output_dir.mkdir()
    summary_file = output_dir / "_summary.json"

    result = run_summary(output_dir, summary_file)

    assert result.returncode == 0, result.stderr
    assert "Summary: 0 queries, avg score: 0" in result.stdout
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    assert summary["total_queries"] == 0
    assert summary["average_score"] == 0
    assert summary["cache_hit_rate"] == 0
    assert summary["paid_usage_rate"] == 0
    assert summary["estimated_tokens_saved"] == 0
    assert summary["results"] == []


def test_rejects_summary_outside_output_directory(tmp_path):
    output_dir = tmp_path / "web_research"
    output_dir.mkdir()
    outside = tmp_path / "outside.json"

    result = run_summary(output_dir, outside)

    assert result.returncode == 1
    assert "outside allowed directory" in result.stderr
    assert not outside.exists()


def test_wrong_argument_count_returns_usage(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "usage: research_summary.py" in result.stderr
