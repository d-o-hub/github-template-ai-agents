"""Structural rewrites for generated repositories.

Kept separate from ``init_template`` so each module stays under the repository
line limit and the rewrite rules can be reviewed as a unit.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from init_template_data import (
    AGENTS_METRICS_BLOCK,
    AGENTS_VERSION_BLOCK,
    CONTRIBUTING_CHANGELOG_LINE,
    CORE_SKILLS,
    QUICKSTART_VERSION_BLOCK,
    README_ADOPTER_BLOCK,
    README_CTA_BLOCK,
    README_TAGLINE_BLOCK,
    README_VERSION_BLOCK,
    VERSION_DOC,
)


def replace_section(text: str, start: str, end: str, replacement: str) -> str:
    pattern = re.compile(
        rf"{re.escape(start)}.*?(?={re.escape(end)})", re.DOTALL
    )
    return pattern.sub(replacement + "\n", text, count=1)


def filter_skill_table(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    in_skills = False
    for line in lines:
        if re.match(r"^## Skills\s*$", line):
            in_skills = True
            output.append(line)
            continue
        if in_skills and re.match(r"^#{1,2} ", line):
            in_skills = False
            output.append(line)
            continue
        if in_skills and line.startswith("| **"):
            names = re.findall(r"`([a-z0-9][a-z0-9-]*)`", line)
            kept = [name for name in names if name in CORE_SKILLS]
            if not kept:
                continue
            cells = line.split("|")
            cells[2] = " " + ", ".join(f"`{name}`" for name in kept) + " "
            output.append("|".join(cells))
            continue
        output.append(line)
    return "\n".join(output) + "\n"


def rewrite_file(path: Path, root: Path, args: argparse.Namespace) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    original = text
    relative = path.relative_to(root)

    if relative == Path("README.md"):
        description = (
            args.description
            or "Product repository scaffolded from the AI agent template, with "
            "shared instructions, quality gates, and low-context-rot workflows."
        )
        text = text.replace(README_TAGLINE_BLOCK, f"> {description}\n")
        text = text.replace(
            README_CTA_BLOCK,
            "**Generated repository:** identity and profile cleanup already ran. "
            "Run `./scripts/bootstrap.sh` to configure local hooks and verify the "
            "quality gate.\n",
        )
        text = text.replace(
            README_ADOPTER_BLOCK,
            f"**Process mode:** this repository uses {args.profile.capitalize()} "
            "policy. See [Adoption profiles](agents-docs/ADOPTION_PROFILES.md) "
            "for optional packs and the cleanup checklist.\n",
        )
        text = text.replace(
            "[![Template Changelog](https://img.shields.io/badge/template-changelog-blue)]"
            "(.template/CHANGELOG-TEMPLATE.md)",
            "[![Changelog](https://img.shields.io/badge/changelog-blue)](CHANGELOG.md)",
        )
        text = text.replace(
            README_VERSION_BLOCK,
            "`VERSION` is the product's source of truth; `CHANGELOG.md` records "
            "user-visible changes. Release scripts copied from the template need "
            "deliberate adaptation before use. See "
            "[Versioning](agents-docs/VERSION.md).\n",
        )

    if relative == Path("QUICKSTART.md"):
        text = text.replace(
            QUICKSTART_VERSION_BLOCK,
            "`VERSION` is the product's version source of truth and `CHANGELOG.md` "
            "records user-visible changes. Release scripts copied from the "
            "template need deliberate adaptation before use. See "
            "[Versioning](agents-docs/VERSION.md).\n",
        )
        text = text.replace(
            "```bash\ncp .template/USE_RESTRICTIONS.md ./USE_RESTRICTIONS.md\n"
            "cp .template/EVALS.md ./EVALS.md\n```",
            "The initializer already copied `USE_RESTRICTIONS.md` and `EVALS.md` "
            "to the repository root. Edit them there.",
        )
        text = replace_section(
            text,
            "### Initialize the generated repository",
            "### Start light",
            "### Initialize the generated repository\n\n"
            "This repository was already generated from the template. Run\n"
            "`./scripts/bootstrap.sh` to configure local hooks and verify the gate.\n",
        )

    if relative == Path("CONTRIBUTING.md"):
        text = text.replace(
            CONTRIBUTING_CHANGELOG_LINE,
            "- Record user-visible changes in [`CHANGELOG.md`](CHANGELOG.md)",
        )

    if relative == Path("agents-docs/SCRIPTS.md"):
        text = text.replace(
            "see `agents-docs/TEMPLATE_VERSIONING.md`", "see `agents-docs/VERSION.md`"
        )
        text = text.replace(
            "see `TEMPLATE_VERSIONING.md`", "see `agents-docs/VERSION.md`"
        )
        text = "\n".join(
            line for line in text.splitlines() if "init_template.sh" not in line
        ) + "\n"

    if relative == Path("agents-docs/ADOPTION_PROFILES.md"):
        text = text.replace(
            "See `template-versioning/version-flow.md` for the actual release-script behavior.",
            "See `VERSION.md` for the product release-script behavior.",
        )
        text = text.replace(
            "For a new repository created from the template, prefer\n"
            "`./scripts/init_template.sh --profile minimal|standard|full --repo "
            "<owner>/<repo>`\n"
            "and then use this page to review or extend what the initializer kept. The\n"
            "checklist below remains the manual path for existing repositories and for\n"
            "deliberate follow-up cleanup.",
            "This repository was generated from the template; the initializer's profile\n"
            "cleanup has already run. Use the checklist below to review what was kept and\n"
            "to perform deliberate follow-up cleanup.",
        )

    if relative == Path("AGENTS.md"):
        text = text.replace(
            "**This repository uses Full (template maintainer) policy.** Downstream product\n"
            "repositories should choose Minimal or Standard and rewrite this file for their stack.",
            f"**This repository uses {args.profile.capitalize()} policy.** Keep this "
            "file aligned with the product's actual stack, checks, and workflows.",
        )
        text = text.replace(
            "| **Full** (current repository) | **Full** | Template orchestration, "
            "generators, metrics/DORA, CI-status maintenance |",
            "| **Full** (optional) | **Full** | Extra orchestration, generators, "
            "metrics/DORA, CI-status maintenance |",
        )
        if args.profile != "full":
            text = text.replace(
                "- Full: keep `plans/GOAP_STATE.md` current and capture reusable "
                "discoveries with `learn`.\n",
                "",
            )
            text = replace_section(
                text, "## Version Management", "## Quality Gate", AGENTS_VERSION_BLOCK
            )
            text = replace_section(
                text,
                "## Metrics & Post-Task Protocol",
                "## Recovery",
                AGENTS_METRICS_BLOCK,
            )
            text = text.replace(
                "These are template commands, not inferred product install/test commands.",
                "Replace these template commands with the product's install/test commands.",
            )
        if args.profile == "minimal":
            text = filter_skill_table(text)

    if relative == Path("agents-docs/VERSION.md"):
        text = VERSION_DOC

    if text != original:
        path.write_text(text, encoding="utf-8")


