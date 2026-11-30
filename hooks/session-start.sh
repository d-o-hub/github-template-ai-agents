#!/usr/bin/env bash
# SessionStart hook — injects compact project context into agent sessions (read-only)
# Keep this thin: full doc trees belong behind progressive disclosure (skills/docs),
# not in every session start (see agents-docs/HARNESS.md).
set -euo pipefail

DOCS_ROOT="${DOCS_ROOT:-agents-docs}"
CHANGELOG="${CHANGELOG:-CHANGELOG.md}"

# --- git hook bypass warning ---
# The pre-commit and commit-msg gates only run when git resolves its hooks
# directory to this repo's .githooks/ (core.hooksPath, set by bootstrap.sh).
# Resolve by behaviour — git rev-parse --git-path hooks, canonicalised —
# rather than comparing the config string, which may be relative or absolute
# yet still correct. If it lands anywhere else, commits are escaping the gate.
if command -v git >/dev/null 2>&1 && git rev-parse --git-dir >/dev/null 2>&1; then
    RESOLVED_HOOKS="$(git rev-parse --git-path hooks 2>/dev/null || true)"
    REPO_TOP="$(git rev-parse --show-toplevel 2>/dev/null || true)"
    RESOLVED_HOOKS_ABS="$(cd "$RESOLVED_HOOKS" 2>/dev/null && pwd -P || true)"
    EXPECTED_HOOKS_ABS="$(cd "$REPO_TOP/.githooks" 2>/dev/null && pwd -P || true)"
    if [[ -n "$RESOLVED_HOOKS_ABS" && -n "$EXPECTED_HOOKS_ABS" &&
        "$RESOLVED_HOOKS_ABS" != "$EXPECTED_HOOKS_ABS" ]]; then
        printf '⚠⚠⚠ GIT HOOKS BYPASSED ⚠⚠⚠\n'
        printf 'core.hooksPath resolves to: %s\n' "$RESOLVED_HOOKS_ABS"
        printf 'The tracked hooks in .githooks/ are NOT running; commits skip the quality gate.\n'
        printf 'Fix: git config core.hooksPath .githooks\n'
    fi
fi

printf "=== Project Context ===\n"
printf "Docs root : %s\n" "$DOCS_ROOT"
printf "Canonical : AGENTS.md | skills: .agents/skills/ | plans: plans/\n"

# Top-level docs only (avoid dumping every nested markdown path)
if [[ -d "$DOCS_ROOT" ]]; then
  printf -- "--- Docs index (top-level) ---\n"
  find -- "$DOCS_ROOT" -maxdepth 1 -type f -name '*.md' | sort | head -n 30
  printf "Full map when needed: find %s -maxdepth 2 -type f -name '*.md'\n" "$DOCS_ROOT"
  if [[ -f "$DOCS_ROOT/ADOPTION_PROFILES.md" ]]; then
    printf "Adoption: %s/ADOPTION_PROFILES.md\n" "$DOCS_ROOT"
  fi
fi

# Print latest changelog entry
if [[ -f "$CHANGELOG" ]]; then
  printf -- "--- Latest Changelog Entry ---\n"
  awk '/^## /{count++; if(count==2) exit} count==1{print}' "$CHANGELOG"
fi

printf "=====================\n"
