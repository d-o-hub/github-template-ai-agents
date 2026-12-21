"""Scaffold a product repository from the AI agent template.

Invoked by ``scripts/init_template.sh``. The template source repository refuses
to run non-dry-run initialization; generated repositories get a new identity, a
product version/changelog, and (for non-Full profiles) no maintainer telemetry
state or template-release docs.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess  # nosec B404 - runs trusted local generators and git only
import sys
from pathlib import Path

from init_template_cleanup import (  # noqa: E402
    HARNESS_UPSTREAM,
    clear_telemetry,
    copy_adoption_templates,
    has_tokens,
    iter_text_files,
    profile_removals,
    prune_skills,
    remove_initializer,
)
from init_template_data import (  # noqa: E402
    CORE_SKILLS,
    NON_FULL_WORKFLOWS,
    TEMPLATE_AUTHOR,
    TEMPLATE_DISPLAY,
    TEMPLATE_NAME,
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
