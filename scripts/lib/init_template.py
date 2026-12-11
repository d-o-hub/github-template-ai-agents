"""Scaffold a product repository from the AI agent template.

Invoked by ``scripts/init_template.sh``. The template source repository refuses
to run non-dry-run initialization; generated repositories get a new identity, a
product version/changelog, and (for non-Full profiles) no maintainer telemetry
state or template-release docs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess  # nosec B404 - runs trusted local generators and git only
import sys
from pathlib import Path

from init_template_data import (  # noqa: E402
    CORE_SKILLS,
    IDENTITY_TOKENS,
    NON_FULL_WORKFLOWS,
    SKIP_DIR_NAMES,
    SKIP_SUFFIXES,
    TEMPLATE_AUTHOR,
    TEMPLATE_DISPLAY,
    TEMPLATE_NAME,
    TEMPLATE_ONLY_SKILLS,
    TEMPLATE_OWNER,
    TEMPLATE_SLUG,
)
from init_template_rewrite import rewrite_file  # noqa: E402


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)


def resolve_executable(name: str) -> str:
    """Return an absolute executable path when available."""
    return shutil.which(name) or name


def bash_executable() -> str:
    """Return a real Bash executable, not WSL's launcher on Windows.

    ``bash`` on a Windows PATH resolves to ``C:\\Windows\\System32\\bash.exe``
    (the WSL launcher) before Git for Windows' ``bin\\bash.exe``. Git Bash is
    already required for this repository's scripts, so derive it from ``git``.
    """
    override = os.environ.get("INIT_TEMPLATE_BASH")
    if override:
        return override
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            candidate = Path(git).resolve().parent.parent / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    return resolve_executable("bash")


def report_failure(
    result: subprocess.CompletedProcess[str], description: str
) -> None:
    if result.returncode != 0:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        fail(f"command failed: {description}")


def run_bash(args: list[str], cwd: Path) -> None:
    result = subprocess.run(  # nosec B603 B607 - fixed argv, trusted local scripts
        ["bash", *args],
        cwd=cwd,
        executable=bash_executable(),
        text=True,
        capture_output=True,
        check=False,
    )
    report_failure(result, " ".join(["bash", *args]))


def run_python(root: Path, script: str, *args: str) -> None:
    command = ["python3", script, *args]
    result = subprocess.run(  # nosec B603 B607 - static argv, trusted local generator
        command,
        cwd=root,
        executable=sys.executable,
        text=True,
        capture_output=True,
        check=False,
    )
    report_failure(result, " ".join(command))


def git_origin(root: Path) -> str:
    result = subprocess.run(  # nosec B603 B607 - fixed git argv, no shell
        ["git", "-C", str(root), "remote", "get-url", "origin"],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def slug_from_origin(origin: str) -> str:
    match = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", origin)
    return f"{match.group(1)}/{match.group(2)}" if match else ""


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


def git_status(root: Path) -> str:
    result = subprocess.run(  # nosec B603 B607 - fixed git argv, no shell
        ["git", "-C", str(root), "status", "--porcelain"],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def is_git_repo(root: Path) -> bool:
    result = subprocess.run(  # nosec B603 B607 - fixed git argv, no shell
        ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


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


def regenerate_docs(root: Path) -> None:
    python_generator = "scripts/generate-skills-readme.py"
    sh_generators = (
        "scripts/generate-skills-reference.sh",
        "scripts/generate-available-skills.sh",
    )
    if not (root / python_generator).is_file():
        fail(f"required generator missing: {python_generator}")
    run_python(root, python_generator)
    for script in sh_generators:
        if not (root / script).is_file():
            fail(f"required generator missing: {script}")
        run_bash([script], root)
    if (root / ".agents/skills/intent-classifier").is_dir():
        run_bash(["scripts/generate-skill-catalog.sh"], root)
    run_bash(["scripts/generate-llms-txt.sh"], root)
    diagram_generator = (
        ".agents/skills/architecture-diagram/scripts/generate_diagram.py"
    )
    if (root / diagram_generator).is_file():
        run_python(
            root,
            diagram_generator,
            "--root",
            ".",
            "--out",
            "docs/architecture.svg",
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize a product repository from the AI agent template."
    )
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument(
        "--profile", choices=("minimal", "standard", "full"), default="standard"
    )
    parser.add_argument("--name", help="Repository name (default: target repo name)")
    parser.add_argument("--display", help="Human-readable project name")
    parser.add_argument("--description", help="One-line README description")
    parser.add_argument("--repo", help="Target GitHub owner/repository")
    parser.add_argument("--author", help="Copyright holder (default: owner)")
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--force",
        action="store_true",
        help="proceed despite uncommitted changes in the target checkout",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    if not (root / "AGENTS.md").is_file() or not (root / ".agents/skills").is_dir():
        fail(f"{root} does not look like the AI agent template")

    origin = git_origin(root)
    repo_slug = (args.repo or slug_from_origin(origin)).removesuffix(".git")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_slug):
        fail("cannot determine target repository; pass --repo owner/name")
    owner, repo_name = repo_slug.split("/", 1)
    args.name = args.name or repo_name
    args.display = args.display or args.name
    args.author = args.author or owner

    source_repo = TEMPLATE_SLUG.lower() in origin.lower()
    if source_repo and not args.dry_run:
        fail(
            "this is the template source repository. Copy it first (or use "
            "GitHub's 'Use this template'), then run the initializer there. "
            "--dry-run only previews against this checkout."
        )

    if (
        not args.dry_run
        and not args.force
        and is_git_repo(root)
        and git_status(root)
    ):
        fail(
            "the target checkout has uncommitted changes. Commit or stash them "
            "first, or pass --force deliberately."
        )

    if args.dry_run:
        hits = has_tokens(root)
        print(f"Profile: {args.profile}")
        print(f"Target:  {args.display} ({repo_slug}) v{args.version}")
        print(f"Author:  {args.author}")
        print(f"Identity references found in {len(hits)} text files")
        for path in hits[:20]:
            print(f"  {path.relative_to(root)}")
        print(
            "Would remove: .template/, template-versioning docs, initializer "
            "scaffolding, telemetry state"
        )
        if args.profile != "full":
            print("Would remove maintainer workflows: " + ", ".join(NON_FULL_WORKFLOWS))
        if args.profile == "minimal":
            print(f"Would prune skills to {len(CORE_SKILLS)} core skills")
        return

    copy_adoption_templates(root)

    # Structural rewrites run before identity substitution: their match strings
    # describe the template as written (including .template/ paths).
    for path in iter_text_files(root):
        rewrite_file(path, root, args)

    replacements = [
        (TEMPLATE_SLUG, repo_slug),
        (TEMPLATE_NAME, args.name),
        (TEMPLATE_DISPLAY, args.display),
        (TEMPLATE_AUTHOR, args.author),
        ("@d-o-hub", f"@{owner}"),
        (TEMPLATE_OWNER, owner),
        (".template/CHANGELOG-TEMPLATE.md", "CHANGELOG.md"),
        (".template/EVALS.md", "EVALS.md"),
        (".template/USE_RESTRICTIONS.md", "USE_RESTRICTIONS.md"),
    ]
    for path in iter_text_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if (
            "template" not in text.lower()
            and TEMPLATE_SLUG not in text
            and TEMPLATE_OWNER not in text
        ):
            continue
        parts = HARNESS_UPSTREAM.split(text)
        for i in range(0, len(parts), 2):
            for old, replacement in replacements:
                parts[i] = parts[i].replace(old, replacement)
        new = "".join(parts)
        if new != text:
            path.write_text(new, encoding="utf-8")

    (root / "VERSION").write_text(f"{args.version}\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n"
        "All notable changes to this project are documented in this file.\n\n"
        "## [Unreleased]\n",
        encoding="utf-8",
    )

    clear_telemetry(root)
    profile_removals(root, args.profile)
    if args.profile == "minimal":
        prune_skills(root)
    remove_initializer(root)
    regenerate_docs(root)

    remaining = has_tokens(root)
    if remaining:
        fail(
            "template identity still present in: "
            + ", ".join(str(path.relative_to(root)) for path in remaining[:10])
        )

    print(f"Initialized {args.display} ({repo_slug}) with profile {args.profile}.")
    print("Next: run ./scripts/bootstrap.sh, then rewrite product docs and CI.")


if __name__ == "__main__":
    main()
