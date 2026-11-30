# Configuration Reference

> Centralized configuration for AI agent template repository.
> `agents-docs/CONFIG.md` - Detailed reference for `.agents/config.sh`

## Overview

`.agents/config.sh` is the **machine-readable single source of truth** for
repository constants that have live consumers. It holds named constants and
utility functions; every entry must be read by a script, gate, or documented
skill contract. Constants with zero consumers are pruned rather than kept as
decoration — a constant nothing reads drifts instead of documenting.

## Why Separate from AGENTS.md?

| File | Purpose | Audience |
|------|---------|----------|
| `AGENTS.md` | Human-readable guidelines, style rules | AI agents (Claude, Gemini, OpenCode, etc.) |
| `.agents/config.sh` | Machine-readable constants, shell functions | Bash scripts, quality gates, CI/CD |

**Benefits:**
- Scripts can `source` constants directly (no copy-paste errors)
- Single source of truth - change in one place, applies everywhere
- `AGENTS.md` uses shell variable references (e.g., `` `${MAX_LINES_PER_SOURCE_FILE}` ``) that stay in sync
- Linting and validation tools can source the same values

## Usage in Scripts

Source the config file at the start of your script:

```bash
#!/bin/bash
# Source config.sh from script location
source "$(dirname "$0")/../.agents/config.sh"

# Now use the constants
echo "Max lines per file: $MAX_LINES_PER_SOURCE_FILE"
```

**Pattern breakdown:**
- `$(dirname "$0")` - Gets the directory where your script lives
- `/../.agents/config.sh` - Navigates up to project root, then into `.agents/`
- Works regardless of where the script is called from

## Available Constants

### File Size Limits

```bash
readonly MAX_LINES_PER_SOURCE_FILE=500     # Scripts, code files
readonly MAX_LINES_PER_SKILL_MD=250        # SKILL.md files
readonly MAX_LINES_AGENTS_MD=200           # AGENTS.md (AGENTS.md only)
readonly MAX_CONTEXT_TOKENS=4000           # Context tokens for memory retrieval
```

### Retry and Polling

```bash
readonly DEFAULT_MAX_RETRIES=3             # Max retry attempts
readonly DEFAULT_RETRY_DELAY_SECONDS=5     # Delay between retries
readonly DEFAULT_POLL_INTERVAL_SECONDS=5    # Poll check interval
readonly DEFAULT_MAX_POLL_ATTEMPTS=12       # Max polls before timeout
readonly DEFAULT_TIMEOUT_SECONDS=1800       # Operation timeout (30 min)
```

### Git / PR Configuration

```bash
readonly MAX_COMMIT_SUBJECT_LENGTH=150       # Commit subject max chars
readonly MAX_PR_TITLE_LENGTH=150              # PR title max chars
```

There is no coverage threshold constant: the template ships no coverage gate,
so a `MIN_TEST_COVERAGE_PERCENT`-style value would be an unconsumed claim.

### Directory Structure

```bash
readonly QWEN_DIR=".qwen"
```

Other agent directories (`.claude/`, `.opencode/`, `.gemini/`,
`.commandcode/`) are referenced by their literal paths where used; no script
consumes constants for them.

### Color Codes

There are no `COLOR_*` constants in `.agents/config.sh`. Colors are defined
inline in the scripts that print them (for example `quality_gate.sh`,
`self-fix-loop.sh`, `swarm-worktree-web-research.sh`), each gated on its own
`[ -t 1 ]` TTY check with `FORCE_COLOR=0` as the disable switch — see
[`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md#output-control-variables).

## Utility Functions

```bash
command_exists "docker"           # Check if command exists (returns 0/1)
count_content_lines "file.sh"     # Count non-empty, non-comment lines
is_valid_version "1.2.3"          # Validate semantic version format
is_ci                              # Check if running in CI (returns 0/1)
get_git_relative_path              # Get path from git root (e.g., "scripts/")
```

## Complete Example

```bash
#!/bin/bash
set -euo pipefail

# Source config
source "$(dirname "$0")/../.agents/config.sh"

# Use constants
file="$1"
lines=$(wc -l < "$file")

if [[ $lines -gt $MAX_LINES_PER_SOURCE_FILE ]]; then
    echo "ERROR: File too long: $lines lines (max: $MAX_LINES_PER_SOURCE_FILE)" >&2
    exit 1
fi

echo "File length OK: $lines lines"
```

## CI/CD Integration

GitHub Actions can source the same config:

```yaml
- name: Run validation
  run: |
    source .agents/config.sh
    echo "Max PR title length: $MAX_PR_TITLE_LENGTH"
    # ... validation logic
```

## Modifying Constants

When changing values in `.agents/config.sh`:

1. **Update this file** (`agents-docs/CONFIG.md`) to match
2. **Check `AGENTS.md`** - ensure variable references are consistent
3. **Run quality gate** - verify nothing breaks: `./scripts/quality_gate.sh`
4. **Commit** with message like `refactor: increase MAX_LINES_PER_SKILL_MD to 300`

Before adding a new constant, grep the whole tree for a consumer. A value that
no script or documented contract reads does not belong here.

## Reference

- `../.agents/config.sh` - The actual configuration file
- `../AGENTS.md` - Human-readable guidelines (references these constants)
- [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md) - Environment variables read by scripts and tools
