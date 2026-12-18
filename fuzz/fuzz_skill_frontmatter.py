#!/usr/bin/env python3
"""Atheris fuzz target for the bounded SKILL.md frontmatter parser.

The parser accepts untrusted Markdown, so malformed syntax must either parse
correctly, return validation issues, or raise FrontmatterError/RecursionError.
Any other exception is a finding.
"""

from __future__ import annotations

import sys
from pathlib import Path

import atheris

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "lib"))

atheris.instrument_all()

from skill_frontmatter import (  # noqa: E402
    FrontmatterError,
    read_frontmatter,
    validate_frontmatter,
)


def exercise_frontmatter(text: str, parent_name: str) -> None:
    """Parse and validate one input, allowing only documented input errors."""
    try:
        data, _body = read_frontmatter(text)
    except (FrontmatterError, RecursionError):
        return
    validate_frontmatter(data, parent_name)


def test_one_input(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    raw = fdp.ConsumeBytes(fdp.remaining_bytes())
    text = raw.decode("utf-8", errors="replace")
    exercise_frontmatter(text, "fuzz-skill")


def main() -> None:
    atheris.Setup(sys.argv, test_one_input, enable_python_coverage=True)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
