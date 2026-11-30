#!/bin/bash
# Centralized configuration for AI agent template repository
# Single source of truth for all constants
# Source this file in scripts: source "$(dirname "$0")/../.agents/config.sh"
#
# Adopter-template value set: constants here must mirror AGENTS.md's Named
# Constants block and have a live consumer (script, gate, or documented skill
# contract). Prune entries you do not consume — a constant nothing reads is
# drift, not documentation. Constants with zero consumers were pruned in the
# 2026-11 audit; re-verify with a full-tree grep before reintroducing one.
# shellcheck disable=SC2034
# ^^^ Variables are used by scripts that source this file

# ============================================================================
# FILE SIZE LIMITS
# ============================================================================

# Maximum lines per source file (scripts, code files)
readonly MAX_LINES_PER_SOURCE_FILE=500

# Maximum lines per SKILL.md file (to keep skills concise)
readonly MAX_LINES_PER_SKILL_MD=250

# Maximum lines for AGENTS.md
readonly MAX_LINES_AGENTS_MD=200

# Maximum context tokens for semantic memory retrieval
readonly MAX_CONTEXT_TOKENS=4000

# ============================================================================
# RETRY AND POLLING CONFIGURATION
# ============================================================================

# Default maximum number of retry attempts
readonly DEFAULT_MAX_RETRIES=3

# Default delay between retries (seconds)
readonly DEFAULT_RETRY_DELAY_SECONDS=5

# Default interval between poll checks (seconds)
readonly DEFAULT_POLL_INTERVAL_SECONDS=5

# Default maximum poll attempts before timeout
readonly DEFAULT_MAX_POLL_ATTEMPTS=12

# Default timeout for long-running operations (seconds)
readonly DEFAULT_TIMEOUT_SECONDS=1800

# ============================================================================
# GIT / PR CONFIGURATION
# ============================================================================

# Maximum length for commit subject line (characters)
readonly MAX_COMMIT_SUBJECT_LENGTH=150

# Maximum length for PR title (characters)
readonly MAX_PR_TITLE_LENGTH=150

# ============================================================================
# DIRECTORY STRUCTURE
# ============================================================================

# Qwen Code specific directory
readonly QWEN_DIR=".qwen"

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

# Check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
    return 0
}

# Count non-empty lines in a file (excluding comments)
count_content_lines() {
    local file="$1"
    grep -v '^\s*$' "$file" | grep -cv '^\s*#'
    return 0
}

# Validate semantic version format (x.y.z)
is_valid_version() {
    [[ "$1" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
    return 0
}

# Check if running in CI environment
is_ci() {
    [[ "${CI:-}" == "true" ]] || [[ -n "${GITHUB_ACTIONS:-}" ]]
    return 0
}

# Get relative path from git root
get_git_relative_path() {
    git rev-parse --show-prefix 2>/dev/null || echo "."
    return 0
}
