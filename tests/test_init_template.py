"""Integration tests for ``scripts/init_template.sh``.

The initializer is a one-shot scaffold tool: it rewrites template identity,
adopts a process profile, and then removes its own scaffolding so the generated
repository does not carry template-maintenance code. These tests exercise the
three profiles plus the source-repository and dirty-checkout guards.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import init_template
from init_template_data import CORE_SKILLS, IDENTITY_TOKENS, TEMPLATE_ONLY_SKILLS

REPO_ROOT = Path(__file__).parent.parent
IGNORED_DIRS = {
    ".git",
    ".cache",
    ".ruff_cache",
    ".pytest_cache",
    "__pycache__",
    "node_modules",
    "skills-evaluation",
}


def _ignore(directory: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name in IGNORED_DIRS
        or name.endswith("-workspace")
        or name.endswith(".pyc")
    }


@pytest.fixture(scope="session")
def template_copy(tmp_path_factory) -> Path:
    target = tmp_path_factory.mktemp("template-fixture") / "repo"
    shutil.copytree(REPO_ROOT, target, symlinks=True, ignore=_ignore)
    subprocess.run(["git", "init", "-q"], cwd=target, check=True)
    subprocess.run(["git", "add", "-A"], cwd=target, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=init-template-test",
            "-c",
            "user.email=init-template-test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        ],
        cwd=target,
        check=True,
    )
    (target / "scripts/init_template.sh").chmod(0o755)
    return target


@pytest.fixture
def repo(template_copy: Path, tmp_path: Path) -> Path:
    target = tmp_path / "repo"
    shutil.copytree(template_copy, target, symlinks=True)
    return target


def run_init(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / "scripts" / "init_template.sh"), *args],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )


def init_repo(repo: Path, profile: str = "minimal") -> subprocess.CompletedProcess[str]:
    return run_init(
        repo,
        "--profile",
        profile,
        "--repo",
        "acme/widgets",
        "--display",
        "Widgets",
        "--author",
        "Acme Corp",
        "--version",
        "0.1.0",
    )


def skill_dirs(repo: Path) -> list[str]:
    skills = repo / ".agents" / "skills"
    return sorted(
        path.name
        for path in skills.iterdir()
        if path.is_dir() and (path / "SKILL.md").is_file()
    )


def assert_identity_scrubbed(repo: Path) -> None:
    hits = init_template.has_tokens(repo)
    assert not hits, (
        "generated repository still contains template identity in: "
        + ", ".join(str(path.relative_to(repo)) for path in hits)
    )
    for token in IDENTITY_TOKENS:
        assert token not in (repo / "README.md").read_text(encoding="utf-8")
    readme = (repo / "README.md").read_text(encoding="utf-8")
    assert "create a repository from this template" not in readme
    assert "init_template.sh" not in readme
    assert "**Generated repository:**" in readme
    # The initializer's own tests import the removed scaffolding, so a generated
    # repository must not keep them or pytest fails during collection.
    assert not (repo / "tests" / "test_init_template.py").exists()
    changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in changelog
    assert "# Changelog (Template)" not in changelog
    diagram = repo / "docs" / "architecture.svg"
    if diagram.is_file():
        content = diagram.read_text(encoding="utf-8")
        for skill in TEMPLATE_ONLY_SKILLS:
            assert skill not in content
    agents_md = (repo / "AGENTS.md").read_text(encoding="utf-8")
    for skill in TEMPLATE_ONLY_SKILLS:
        assert skill not in agents_md
        assert not (repo / ".agents/skills" / skill).exists()
        for cli in (".claude/skills", ".qwen/skills"):
            link = repo / cli / skill
            assert not link.exists() and not link.is_symlink()


def test_slug_parsing_accepts_github_remote_forms():
    assert (
        init_template.slug_from_origin(
            "https://github.com/acme/widgets.git"
        )
        == "acme/widgets"
    )
    assert (
        init_template.slug_from_origin("git@github.com:acme/widgets.git")
        == "acme/widgets"
    )
    assert init_template.slug_from_origin("https://example.com/acme/widgets") == ""


def test_bash_executable_honors_override(monkeypatch):
    monkeypatch.setenv("INIT_TEMPLATE_BASH", "/opt/custom/bash")
    assert init_template.bash_executable() == "/opt/custom/bash"


def test_refuses_template_source_without_dry_run(repo: Path):
    subprocess.run(
        [
            "git",
            "remote",
            "add",
            "origin",
            "https://github.com/d-o-hub/github-template-ai-agents.git",
        ],
        cwd=repo,
        check=True,
    )
    before = (repo / "README.md").read_text(encoding="utf-8")

    result = init_repo(repo, "minimal")

    assert result.returncode != 0
    assert "source repository" in result.stderr
    assert (repo / "scripts" / "init_template.sh").exists()
    assert (repo / "README.md").read_text(encoding="utf-8") == before


def test_dry_run_previews_without_mutating(repo: Path):
    before = (repo / "README.md").read_text(encoding="utf-8")

    result = run_init(
        repo,
        "--profile",
        "minimal",
        "--repo",
        "acme/widgets",
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    assert "Profile: minimal" in result.stdout
    assert "Would prune skills" in result.stdout
    assert (repo / "README.md").read_text(encoding="utf-8") == before
    assert (repo / "scripts" / "init_template.sh").exists()


def test_minimal_profile_scrubs_identity_and_prunes(repo: Path):
    result = init_repo(repo, "minimal")

    assert result.returncode == 0, result.stderr
    assert_identity_scrubbed(repo)
    assert (repo / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"
    changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in changelog
    assert not (repo / ".template").exists()
    for name in (
        "init_template.sh",
        "lib/init_template.py",
        "lib/init_template_cleanup.py",
        "lib/init_template_data.py",
        "lib/init_template_rewrite.py",
    ):
        assert not (repo / "scripts" / name).exists()

    assert not (repo / ".agents/skills-manifest.toml").exists()
    assert "skills-drift" not in (repo / "do-harness.toml").read_text(encoding="utf-8")
    assert skill_dirs(repo) == sorted(CORE_SKILLS)
    rules = json.loads(
        (repo / ".agents/skills/skill-rules.json").read_text(encoding="utf-8")
    )
    assert {rule["skill"] for rule in rules["rules"]} <= CORE_SKILLS

    assert not (repo / ".github/workflows/track-do-harness-release.yml").exists()
    assert not (repo / ".github/workflows/harness-weekly.yml").exists()
    assert not (repo / ".github/workflows/dora-report.yml").exists()
    assert not (repo / ".github/workflows/refresh-python-locks.yml").exists()
    assert not (repo / ".github/workflows/refresh-vendored-skills.yml").exists()
    assert (repo / ".github/workflows/ci.yml").is_file()
    assert "init_template.sh" not in (
        repo / "agents-docs/SCRIPTS.md"
    ).read_text(encoding="utf-8")
    assert "init_template.sh" not in (repo / "QUICKSTART.md").read_text(
        encoding="utf-8"
    )

    for script in ("check-agents-md-skills.sh", "validate-links.sh"):
        check = subprocess.run(
            [str(repo / "scripts" / script)],
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
        )
        assert check.returncode == 0, f"{script}:\n{check.stdout}\n{check.stderr}"


def test_standard_profile_keeps_skill_catalog(repo: Path):
    result = init_repo(repo, "standard")

    assert result.returncode == 0, result.stderr
    assert_identity_scrubbed(repo)
    expected = sorted(set(skill_dirs(REPO_ROOT)) - TEMPLATE_ONLY_SKILLS)
    assert skill_dirs(repo) == expected
    assert not (repo / ".github/workflows/track-do-harness-release.yml").exists()
    assert not (repo / ".github/workflows/harness-weekly.yml").exists()
    assert not (repo / ".github/workflows/dora-report.yml").exists()
    assert not (repo / ".github/workflows/refresh-python-locks.yml").exists()
    assert not (repo / ".github/workflows/refresh-vendored-skills.yml").exists()
    assert (repo / ".github/workflows/ci.yml").is_file()
    assert (repo / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"


def test_full_profile_keeps_maintainer_automation(repo: Path):
    result = init_repo(repo, "full")

    assert result.returncode == 0, result.stderr
    assert_identity_scrubbed(repo)
    expected = sorted(set(skill_dirs(REPO_ROOT)) - TEMPLATE_ONLY_SKILLS)
    assert skill_dirs(repo) == expected
    assert (repo / ".github/workflows/dora-report.yml").is_file()
    assert (repo / ".github/workflows/harness-weekly.yml").is_file()
    assert (repo / ".github/workflows/refresh-python-locks.yml").is_file()
    assert (repo / ".github/workflows/refresh-vendored-skills.yml").is_file()
    for workflow in ("harness.yml", "track-do-harness-release.yml"):
        content = (repo / ".github/workflows" / workflow).read_text(encoding="utf-8")
        assert "d-o-hub/do-harness/releases" in content
    assert 'upstream = "d-o-hub/do-harness"' in (
        repo / ".agents/skills-manifest.toml"
    ).read_text(encoding="utf-8")


def test_uncommitted_changes_require_force(repo: Path):
    with (repo / "README.md").open("a", encoding="utf-8") as handle:
        handle.write("\nlocal edit\n")

    blocked = init_repo(repo, "minimal")
    assert blocked.returncode != 0
    assert "uncommitted changes" in blocked.stderr

    forced = run_init(
        repo,
        "--profile",
        "minimal",
        "--repo",
        "acme/widgets",
        "--display",
        "Widgets",
        "--author",
        "Acme Corp",
        "--version",
        "0.1.0",
        "--force",
    )
    assert forced.returncode == 0, forced.stderr
    assert_identity_scrubbed(repo)
