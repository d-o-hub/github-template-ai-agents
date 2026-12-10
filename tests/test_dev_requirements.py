"""Drift guards for the shared Python dev manifest and its CI consumers."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
DEV_REQUIREMENTS = REPO_ROOT / "requirements-dev.txt"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
DEPENDABOT = REPO_ROOT / ".github" / "dependabot.yml"

REQUIRED_PACKAGES = {
    "pytest",
    "pytest-cov",
    "pyyaml",
    "jsonschema",
    "ruff",
    "black",
}

PIN_PATTERN = re.compile(r"^([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)$")


def requirement_lines() -> list[str]:
    return [
        line.strip()
        for line in DEV_REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def test_dev_requirements_exist_and_are_fully_pinned():
    assert DEV_REQUIREMENTS.is_file(), "requirements-dev.txt must be committed"
    offenders = [line for line in requirement_lines() if not PIN_PATTERN.match(line)]
    assert not offenders, f"unpinned requirements: {offenders}"


def test_required_tooling_is_present_and_unique():
    packages = [PIN_PATTERN.match(line).group(1).lower() for line in requirement_lines()]
    duplicates = {name for name in packages if packages.count(name) > 1}
    assert not duplicates, f"duplicate packages: {sorted(duplicates)}"
    missing = REQUIRED_PACKAGES - set(packages)
    assert not missing, f"missing shared tooling: {sorted(missing)}"


def test_ci_uses_the_shared_manifest_in_both_jobs():
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert text.count("-r requirements-dev.txt") == 2, (
        "quality-gate and test jobs must both install requirements-dev.txt"
    )
    assert "pip install ruff black pytest" not in text, (
        "replace the unpinned inline install with requirements-dev.txt"
    )
    assert "'pytest==9.1.1' 'pyyaml==6.0.3' 'jsonschema==4.19.2'" not in text, (
        "remove the second inline pin block; requirements-dev.txt is canonical"
    )


def test_ci_uploads_python_coverage_artifact():
    workflow = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    test_job = workflow["jobs"]["test"]
    steps = test_job["steps"]
    coverage_step = next(
        (step for step in steps if step.get("name") == "Upload Python coverage artifact"),
        None,
    )
    assert coverage_step is not None, "coverage upload step is missing"
    assert coverage_step["with"]["path"] == "coverage.xml"
    assert coverage_step["with"]["if-no-files-found"] == "ignore"
    run_steps = "\n".join(str(step.get("run", "")) for step in steps)
    assert "--cov-report=xml:coverage.xml" in run_steps


def test_dependabot_tracks_pip_with_a_scoped_commit_message():
    config = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))
    pip_updates = [
        update
        for update in config["updates"]
        if update.get("package-ecosystem") == "pip"
    ]
    assert len(pip_updates) == 1, "expected exactly one pip update entry"
    update = pip_updates[0]
    assert update["directory"] == "/"
    assert update["commit-message"]["prefix"] == "ci"
    assert update["commit-message"]["include"] == "scope"
    assert {"deps", "python"} <= set(update["labels"])
