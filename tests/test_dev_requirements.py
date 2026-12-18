"""Drift guards for the shared Python dev manifest, lockfile, and CI consumers."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
DEV_REQUIREMENTS = REPO_ROOT / "requirements-dev.txt"
DEV_LOCK = REPO_ROOT / "requirements-dev.lock"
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
LOCK_REQUIREMENT_PATTERN = re.compile(
    r"^([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)(?:\s*;[^\\]*)?\s*\\$"
)
HASH_PATTERN = re.compile(r"^\s*--hash=sha256:[0-9a-f]{64}(?:\s*\\)?$")


def requirement_lines() -> list[str]:
    return [
        line.strip()
        for line in DEV_REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def lock_blocks() -> list[dict[str, object]]:
    """Return each hash-locked requirement and its inline hash lines."""
    blocks: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for line in DEV_LOCK.read_text(encoding="utf-8").splitlines():
        if line and not line[0].isspace() and not line.startswith("#"):
            current = {"requirement": line, "hashes": []}
            blocks.append(current)
        elif current is not None and line.strip().startswith("--hash=sha256:"):
            current["hashes"].append(line.strip())
    return blocks


def lock_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for block in lock_blocks():
        match = LOCK_REQUIREMENT_PATTERN.match(str(block["requirement"]))
        assert match, f"malformed lock requirement: {block['requirement']}"
        versions[match.group(1).lower()] = match.group(2)
    return versions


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


def test_lockfile_is_hash_locked_and_matches_manifest():
    assert DEV_LOCK.is_file(), "requirements-dev.lock must be committed"
    blocks = lock_blocks()
    assert blocks, "requirements-dev.lock has no requirements"
    for block in blocks:
        requirement = str(block["requirement"])
        assert LOCK_REQUIREMENT_PATTERN.match(requirement), (
            f"unpinned or malformed lock requirement: {requirement}"
        )
        hashes = block["hashes"]
        assert hashes, f"missing hash for {requirement}"
        assert all(HASH_PATTERN.match(hash_line) for hash_line in hashes), (
            f"malformed hash for {requirement}"
        )

    versions = lock_versions()
    for line in requirement_lines():
        match = PIN_PATTERN.match(line)
        assert match, f"unpinned manifest requirement: {line}"
        name, version = match.group(1).lower(), match.group(2)
        assert name in versions, f"{name} is missing from requirements-dev.lock"
        assert versions[name] == version, (
            f"{name} lock version {versions[name]} does not match manifest {version}"
        )


def test_ci_uses_the_hash_locked_manifest_in_every_test_job():
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    installs = [
        line for line in text.splitlines() if "-r requirements-dev.lock" in line
    ]
    assert len(installs) == 3, (
        "quality-gate, test, and make-ci-clean jobs must all install requirements-dev.lock"
    )
    assert all("--require-hashes" in line for line in installs), (
        "every Python install must enforce the lockfile hashes"
    )
    assert "-r requirements-dev.txt" not in text, (
        "install the hash-locked requirements-dev.lock instead of the manifest"
    )
    assert "pip install ruff black pytest" not in text, (
        "replace the unpinned inline install with requirements-dev.lock"
    )
    assert "'pytest==9.1.1' 'pyyaml==6.0.3' 'jsonschema==4.19.2'" not in text, (
        "remove the second inline pin block; requirements-dev.lock is canonical"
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
    by_directory = {update["directory"]: update for update in pip_updates}
    assert set(by_directory) == {
        "/",
        "/.github/ci-tools",
        "/tools/web-doc-resolver",
        "/fuzz",
    }, "every Python manifest must be covered by Dependabot"
    for update in pip_updates:
        assert update["commit-message"]["prefix"] == "ci"
        assert update["commit-message"]["include"] == "scope"
        assert {"deps", "python"} <= set(update["labels"])
    root = by_directory["/"]
    assert root["cooldown"] == {
        "default-days": 5,
        "semver-major-days": 14,
        "semver-minor-days": 5,
        "semver-patch-days": 3,
    }
    assert any(
        group.get("applies-to") == "security-updates"
        for group in root["groups"].values()
    ), "security updates must stay in their own group"
