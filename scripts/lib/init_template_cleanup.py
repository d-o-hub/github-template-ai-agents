"""Filesystem cleanup and identity scanning for generated repositories.

Kept separate from ``init_template`` so each module stays under the repository
line limit and cleanup rules can be reviewed as a unit.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from init_template_data import (
    CORE_SKILLS,
    IDENTITY_TOKENS,
    NON_FULL_WORKFLOWS,
    SKIP_DIR_NAMES,
    SKIP_SUFFIXES,
    TEMPLATE_ONLY_SKILLS,
)


def iter_text_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in SKIP_DIR_NAMES and not name.endswith(SKIP_SUFFIXES)
        ]
        for filename in filenames:
            path = Path(dirpath) / filename
            if path.is_symlink() or not path.is_file():
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            if b"\0" in raw[:8192]:
                continue
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            yield path


# Keep the release source and skill provenance when changing the template owner.
HARNESS_UPSTREAM = re.compile(r"(\bd-o-hub/do-harness(?![\w.-]))")


def has_tokens(root: Path) -> list[Path]:
    hits = []
    for path in iter_text_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if any(token in HARNESS_UPSTREAM.sub("", text) for token in IDENTITY_TOKENS):
            hits.append(path)
    return hits


def copy_adoption_templates(root: Path) -> None:
    template_dir = root / ".template"
    for name in ("EVALS.md", "USE_RESTRICTIONS.md"):
        source = template_dir / name
        if source.is_file():
            shutil.copy2(source, root / name)


def remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def remove_template_skill_references(root: Path) -> None:
    """Drop template-only skill names from hand-curated documentation."""
    agents_path = root / "AGENTS.md"
    if not agents_path.is_file():
        return
    content = agents_path.read_text(encoding="utf-8")
    updated = content
    for skill in TEMPLATE_ONLY_SKILLS:
        updated = updated.replace(f", `{skill}`", "")
        updated = updated.replace(f"`{skill}`, ", "")
        updated = updated.replace(f"`{skill}`", "")
    if updated != content:
        agents_path.write_text(updated, encoding="utf-8")


def remove_initializer(root: Path) -> None:
    """Drop template-only scaffolding from the generated product repository."""
    for relative in (
        "scripts/init_template.sh",
        "scripts/lib/init_template.py",
        "scripts/lib/init_template_cleanup.py",
        "scripts/lib/init_template_data.py",
        "scripts/lib/init_template_rewrite.py",
        "tests/test_init_template.py",
    ):
        remove_path(root / relative)
    for skill in TEMPLATE_ONLY_SKILLS:
        for cli in (".agents/skills", ".claude/skills", ".qwen/skills"):
            remove_path(root / cli / skill)
    remove_template_skill_references(root)


def clear_telemetry(root: Path) -> None:
    for directory in (
        root / ".agents" / "metrics",
        root / "agents-docs" / "metrics-archive",
        root / "agents-docs" / "dora-reports",
    ):
        if not directory.is_dir():
            continue
        for entry in directory.iterdir():
            if entry.name == ".gitkeep":
                continue
            if entry.is_file() or entry.is_symlink():
                entry.unlink()
    for name in ("dora-metrics.jsonl", ".agents/metrics.jsonl"):
        remove_path(root / name)
    remove_path(root / ".github" / "ci-status" / "ci-status.json")
    remove_path(root / ".github" / "ci-status" / "ci-summary.md")


def prune_skills(root: Path) -> None:
    # Minimal removes all four upstream skills. The CLI rejects an empty manifest.
    remove_path(root / ".agents/skills-manifest.toml")
    contract = root / "do-harness.toml"
    if contract.is_file():
        blocks = contract.read_text(encoding="utf-8").split("\n\n")
        retained = [block for block in blocks if 'name = "skills-drift"' not in block.splitlines()]
        content = "\n\n".join(retained).replace('  "skills-drift",\n', "")
        contract.write_text(content, encoding="utf-8")

    skills_dir = root / ".agents" / "skills"
    if not skills_dir.is_dir():
        return
    for skill in skills_dir.iterdir():
        if not skill.is_dir() or skill.name == ".agents":
            continue
        if not (skill / "SKILL.md").is_file():
            continue
        if skill.name not in CORE_SKILLS:
            remove_path(skill)
    for cli in (".claude/skills", ".qwen/skills"):
        link_dir = root / cli
        if not link_dir.is_dir():
            continue
        for link in link_dir.iterdir():
            if link.is_symlink() and not link.exists():
                link.unlink()
    rules_path = skills_dir / "skill-rules.json"
    if rules_path.is_file():
        data = json.loads(rules_path.read_text(encoding="utf-8"))
        if isinstance(data.get("rules"), list):
            data["rules"] = [
                rule
                for rule in data["rules"]
                if rule.get("skill") in CORE_SKILLS
            ]
            rules_path.write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf-8"
            )


def profile_removals(root: Path, profile: str) -> None:
    for name in (
        ".template",
        ".commandcode/taste/template-repo-conventions",
        "agents-docs/template-versioning",
        "agents-docs/TEMPLATE_VERSIONING.md",
        ".github/ci-status/ci-status.json",
        ".github/ci-status/ci-summary.md",
    ):
        remove_path(root / name)
    if profile != "full":
        for workflow in NON_FULL_WORKFLOWS:
            remove_path(root / ".github" / "workflows" / workflow)
