"""Behavioral tests for the `eval-maintenance` skill (issue #1236).

The skill's comparison is offline by design: these tests drive it with the stored
report pairs under its `evals/fixtures/` directory, so PASS, REGRESSION and
INCONCLUSIVE are demonstrated from real command output rather than described.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / ".agents" / "skills" / "eval-maintenance"
SCRIPT = SKILL_DIR / "scripts" / "eval_maintenance.py"
FIXTURES = SKILL_DIR / "evals" / "fixtures"
REPORTS = FIXTURES / "reports"
PROPOSALS = FIXTURES / "proposals"


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env=env,
        check=False,
        timeout=60,
    )


def _compare(scenario: str, candidate: str = "proposed.json", *extra: str) -> dict:
    result = _run(
        "compare",
        "--skill",
        "eval-maintenance",
        "--baseline-report",
        str(REPORTS / scenario / "reviewed.json"),
        "--candidate-report",
        str(REPORTS / scenario / candidate),
        "--format",
        "json",
        *extra,
    )
    assert result.stdout, result.stderr
    return json.loads(result.stdout)


def _tree_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(path.rglob("*")):
        if file.is_file():
            digest.update(str(file.relative_to(path)).encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()


def test_report_pairs_exist_for_every_change_kind() -> None:
    kinds = {
        "changed-requirement",
        "behavior-preserving-refactor",
        "stale-expectation",
        "grader-change",
        "pre-existing-bug",
        "equal-score-exchange",
    }
    assert kinds <= {path.name for path in REPORTS.iterdir() if path.is_dir()}
    for kind in kinds:
        assert (REPORTS / kind / "reviewed.json").is_file()
        assert (REPORTS / kind / "proposed.json").is_file()


def test_changed_requirement_passes_and_asks_for_the_new_fixture() -> None:
    result = _compare("changed-requirement")
    assert result["verdict"] == "PASS"
    assert result["requires_new_fixture"] is True
    added = [case for case in result["cases"] if case["status"] == "added"]
    assert [case["case_id"] for case in added] == [4]


def test_behavior_preserving_refactor_needs_no_new_fixture() -> None:
    result = _compare("behavior-preserving-refactor")
    assert result["verdict"] == "PASS"
    assert result["requires_new_fixture"] is False
    assert result["gaps"] == []


def test_stale_expectation_is_a_regression_not_a_rewrite() -> None:
    result = _compare("stale-expectation")
    assert result["verdict"] == "REGRESSION"
    assert any("case 2" in item for item in result["regressions"])


def test_grader_change_needs_consistent_rescoring() -> None:
    result = _compare("grader-change")
    assert result["verdict"] == "INCONCLUSIVE"
    assert any("rescore consistently" in gap for gap in result["gaps"])


def test_pre_existing_bug_stays_visible_with_its_reference() -> None:
    result = _compare("pre-existing-bug")
    assert result["verdict"] == "PASS"
    known = [case for case in result["cases"] if case["status"] == "known-defect"]
    assert len(known) == 1
    assert known[0]["defect_reference"] == "issue #1234"


def test_losing_the_defect_reference_is_inconclusive() -> None:
    result = _compare("pre-existing-bug", "proposed-lost-reference.json")
    assert result["verdict"] == "INCONCLUSIVE"
    assert any("without a defect reference" in gap for gap in result["gaps"])


def test_equal_score_that_exchanges_success_is_a_regression() -> None:
    result = _compare("equal-score-exchange")
    assert result["aggregate"]["score_unchanged"] is True
    assert result["aggregate"]["before"]["case_pass_rate"] == 0.5
    assert result["aggregate"]["after"]["case_pass_rate"] == 0.5
    assert result["verdict"] == "REGRESSION"
    assert result["aggregate"]["exchanged_success"] == [1]


def test_blessed_floor_cannot_mask_the_exchange() -> None:
    result = _compare(
        "equal-score-exchange",
        "proposed.json",
        "--blessed-baseline",
        str(FIXTURES / "baselines" / "equal-score-exchange-baseline.json"),
    )
    assert result["floor_regressions"] == []
    assert result["verdict"] == "REGRESSION"


def test_scope_mapping_narrows_and_unknown_scope_widens() -> None:
    narrowed = _compare(
        "behavior-preserving-refactor",
        "proposed.json",
        "--changed-paths",
        ".agents/skills/eval-maintenance/SKILL.md",
        "--scope-map",
        str(FIXTURES / "scope-map.json"),
    )
    assert narrowed["scope_cases"] == [1]
    assert narrowed["verdict"] == "PASS"

    widened = _compare(
        "behavior-preserving-refactor",
        "proposed.json",
        "--changed-paths",
        "CHANGELOG.md",
        "--scope-map",
        str(FIXTURES / "scope-map.json"),
    )
    assert widened["scope_cases"] is None
    assert widened["verdict"] == "INCONCLUSIVE"
    assert any("unknown scope" in gap for gap in widened["gaps"])


def test_incompatible_schema_is_inconclusive(tmp_path: Path) -> None:
    candidate = json.loads((REPORTS / "behavior-preserving-refactor" / "proposed.json").read_text())
    candidate["schema_version"] = "behavioral-eval/v2"
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps(candidate), encoding="utf-8")
    result = _compare("behavior-preserving-refactor", str(path))
    assert result["verdict"] == "INCONCLUSIVE"
    assert any("incompatible" in gap for gap in result["gaps"])


def _check_proposal(name: str) -> dict:
    result = _run("check-proposal", "--proposal", str(PROPOSALS / name), "--format", "json")
    assert result.stdout, result.stderr
    return json.loads(result.stdout)


def test_proposal_accepts_a_reviewed_change_with_evidence() -> None:
    result = _check_proposal("accepted-change.json")
    assert result["ok"] is True
    assert result["errors"] == []


def test_proposal_rejects_an_empty_assertion() -> None:
    result = _check_proposal("empty-assertion.json")
    assert result["ok"] is False
    assert any("empty assertion" in error or "non-empty strings" in error for error in result["errors"])


def test_proposal_rejects_an_unreviewed_expectation_downgrade() -> None:
    result = _check_proposal("unreviewed-downgrade.json")
    assert result["ok"] is False
    assert any("unreviewed expectation downgrade" in error for error in result["errors"])


def test_proposal_rejects_rewriting_a_case_that_fails_on_both_revisions() -> None:
    result = _check_proposal("fails-on-both-revisions.json")
    assert result["ok"] is False
    assert any("fails on both revisions" in error for error in result["errors"])


def test_proposal_rejects_an_accidental_baseline_replacement() -> None:
    result = _check_proposal("baseline-replacement-without-provenance.json")
    assert result["ok"] is False
    assert any("baseline replacement" in error for error in result["errors"])
    assert result["baseline_replaced"] is True


def test_running_the_examples_twice_leaves_tracked_inputs_unchanged() -> None:
    before = _tree_digest(FIXTURES)
    _compare("stale-expectation")
    _check_proposal("accepted-change.json")
    _compare("equal-score-exchange")
    assert _tree_digest(FIXTURES) == before


def test_clean_adopter_needs_no_do_harness() -> None:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"DO_HARNESS_BIN", "DO_HARNESS"}
    }
    env["PATH"] = "/usr/bin:/bin"
    result = _run(
        "compare",
        "--skill",
        "eval-maintenance",
        "--baseline-report",
        str(REPORTS / "behavior-preserving-refactor" / "reviewed.json"),
        "--candidate-report",
        str(REPORTS / "behavior-preserving-refactor" / "proposed.json"),
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "do-harness" not in SCRIPT.read_text(encoding="utf-8")


def test_malformed_input_is_a_usage_error(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    result = _run(
        "compare",
        "--baseline-report",
        str(broken),
        "--candidate-report",
        str(REPORTS / "behavior-preserving-refactor" / "proposed.json"),
    )
    assert result.returncode == 2
    assert "Input error" in result.stderr


def test_skill_document_stays_within_the_skill_limits() -> None:
    skill_md = SKILL_DIR / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 250
    for heading in ("## Rationalizations", "## Red Flags", "## When to Use", "## Steps"):
        assert heading in text
    evals = json.loads((SKILL_DIR / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert len(evals["evals"]) >= 3
    assert all(case["assertions"] for case in evals["evals"])
