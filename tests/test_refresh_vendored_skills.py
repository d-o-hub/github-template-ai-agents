"""Tests for scripts/refresh_vendored_skills.sh and its merge helper."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import refresh_vendored_skills as rvs

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "scripts" / "refresh_vendored_skills.sh"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def digest(files: dict[str, tuple[bytes, int]]) -> str:
    value = hashlib.sha256()
    for rel in sorted(files):
        value.update(f"{rel}\0{hashlib.sha256(files[rel][0]).hexdigest()}\n".encode())
    return value.hexdigest()


@pytest.fixture
def upstream(tmp_path: Path) -> Path:
    repo = tmp_path / "upstream"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Test")
    skill = repo / ".agents/skills/harness"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: harness\n---\nline one\nline two\n")
    (skill / "references/heuristics.md").write_text("base heuristic\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "v0.1.0")
    git(repo, "tag", "v0.1.0")
    base_commit = git(repo, "rev-parse", "HEAD")

    (skill / "references/heuristics.md").write_text(
        "base heuristic\nupstream v0.11 addition\n"
    )
    git(repo, "commit", "-qam", "v0.11.0")
    git(repo, "tag", "v0.11.0")
    target_commit = git(repo, "rev-parse", "HEAD")
    return repo, base_commit, target_commit


@pytest.fixture
def workspace(tmp_path: Path, upstream) -> tuple[Path, str, str]:
    repo, base_commit, target_commit = upstream
    work = tmp_path / "work"
    skills = work / ".agents/skills/harness"
    (skills / "references").mkdir(parents=True)
    (skills / "SKILL.md").write_text(
        "---\nname: harness\nversion: \"0.1.0\"\ncategory: workflow\n---\nline one\nline two\n"
        "\n## Rationalizations\n\nlocal only\n"
    )
    (skills / "references/heuristics.md").write_text("base heuristic\n")
    (skills / "evals").mkdir()
    (skills / "evals/evals.json").write_text("{\"evals\": [1, 2, 3]}\n")
    (work / ".github").mkdir()
    (work / ".github/do-harness-pin.json").write_text(
        json.dumps({"tag": "v0.1.0", "sha256": "0" * 64}, indent=2) + "\n"
    )
    manifest = work / ".agents/skills-manifest.toml"
    manifest.write_text(
        "# header\n[[skills]]\n"
        'name = "harness"\n'
        f'path = ".agents/skills/harness"\n'
        'upstream = "d-o-hub/do-harness"\n'
        'upstream_path = ".agents/skills/harness"\n'
        'version = "0.1.0"\n'
        f'commit = "{base_commit}"\n'
        f'content_sha256 = "{"0" * 64}"\n'
    )
    (work / "scripts").mkdir()
    shutil.copy2(REPO_ROOT / "scripts/refresh_vendored_skills.sh", work / "scripts/")
    shutil.copytree(
        REPO_ROOT / "scripts/lib",
        work / "scripts/lib",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return work, base_commit, target_commit


def test_refresh_merges_upstream_change_and_preserves_local_adaptations(workspace):
    work, _, target_commit = workspace
    result = subprocess.run(
        [
            str(work / "scripts/refresh_vendored_skills.sh"),
            "--upstream-url",
            str(work.parent / "upstream"),
            "--tag",
            "v0.11.0",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    skill = work / ".agents/skills/harness"
    assert "upstream v0.11 addition" in (skill / "references/heuristics.md").read_text()
    skill_md = (skill / "SKILL.md").read_text()
    assert "version: \"0.1.0\"" in skill_md
    assert "## Rationalizations" in skill_md
    assert (skill / "evals/evals.json").read_text() == "{\"evals\": [1, 2, 3]}\n"

    manifest = (work / ".agents/skills-manifest.toml").read_text()
    assert '# header' in manifest
    assert 'version = "0.11.0"' in manifest
    assert f'commit = "{target_commit}"' in manifest
    files = rvs.local_files(skill)
    assert f'content_sha256 = "{digest(files)}"' in manifest


def test_conflict_aborts_without_writing(workspace):
    work, _, _ = workspace
    skill = work / ".agents/skills/harness"
    (skill / "references/heuristics.md").write_text("locally rewritten\n")
    manifest_before = (work / ".agents/skills-manifest.toml").read_text()

    result = subprocess.run(
        [
            str(work / "scripts/refresh_vendored_skills.sh"),
            "--upstream-url",
            str(work.parent / "upstream"),
            "--tag",
            "v0.11.0",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "conflicted" in result.stderr
    assert (skill / "references/heuristics.md").read_text() == "locally rewritten\n"
    assert (work / ".agents/skills-manifest.toml").read_text() == manifest_before


def test_latest_tag_filters_to_stable_semver(upstream):
    repo, _, _ = upstream
    git(repo, "tag", "v0.12.0-rc1")
    git(repo, "tag", "not-a-version")
    assert rvs.latest_tag(str(repo)) == "v0.11.0"
