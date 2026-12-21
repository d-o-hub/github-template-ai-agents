# Environment Variables Reference

> Reference doc - not loaded by default.

Complete reference for the environment variables this template's scripts and
tools read. Every entry names its reader; this is the single complete
reference — `agents-docs/SCRIPTS.md` links here instead of keeping a second
table.

## Table of Contents

- [Quality Gate Variables](#quality-gate-variables)
- [Git Hook Variables](#git-hook-variables)
- [Validation Variables](#validation-variables)
- [Git-GitHub Workflow Variables](#git-github-workflow-variables)
- [Self-Fix Loop Variables](#self-fix-loop-variables)
- [Docs Sync Variables](#docs-sync-variables)
- [Web Resolver Variables](#web-resolver-variables)
- [CI-Status Variables](#ci-status-variables)
- [Swarm Research Variables](#swarm-research-variables)
- [CI/CD Detection Variables](#cicd-detection-variables)
- [Output Control Variables](#output-control-variables)
- [Generated-Output Variables](#generated-output-variables)

---

## Quality Gate Variables

Read by `./scripts/quality_gate.sh` and its helper libraries. A check the gate
could not run is recorded and printed in the `⚠ Skipped checks (n)` summary —
it never counts as a pass, and strict skip mode turns it into a failure.

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `SKIP_TESTS` | `false` | `scripts/lib/lang-checks.sh` | Skip the per-language test runs |
| `SKIP_LINT` | `false` | `scripts/lib/lang-checks.sh` | Skip the JavaScript `lint` script, `shellcheck`, and `markdownlint-cli2`; each skip is recorded |
| `SKIP_LINKS` | `false` | `scripts/quality_gate.sh` | Skip `validate-links.sh` (recorded as `links:validate-links`) |
| `SKIP_CLIPPY` | `false` | `scripts/lib/lang-checks.sh` | Skip Rust clippy |
| `SKIP_SECRETLINT` | `false` | `scripts/secretlint_gate.sh` | Skip the secretlint scan when `npx` is unavailable; without it a missing `npx` fails the gate |
| `SECRETLINT_VERSION` | `14.1.0` | `scripts/secretlint_gate.sh` | Pinned secretlint release run via `npx -p secretlint@<version>` |
| `SECRETLINT_TIMEOUT_SECONDS` | `600` | `scripts/secretlint_gate.sh` | Bound on the secretlint run where `timeout` exists, so a stalled npm fetch cannot hang the gate |
| `SKIP_GLOBAL_HOOKS_CHECK` | `false` | `scripts/quality_gate.sh` | Skip validation of global git hooks configuration |
| `QUALITY_GATE_STRICT_SKIPS` | `false` | `scripts/quality_gate.sh`, `scripts/doctor.sh` | Treat any check the gate could not run as a failure (exit 2) |

`QUALITY_GATE_STRICT_SKIPS=true` is how CI runs the gate: a runner without
`shellcheck`, `markdownlint-cli2`, or `npx` fails instead of passing.
`./scripts/doctor.sh` honours the same variable, so the diagnostics cannot
report a healthy environment that CI would reject. Locally, leave it unset
unless you are verifying the gate itself.

Example:

```bash
SKIP_TESTS=true ./scripts/quality_gate.sh      # quick lint/format check
QUALITY_GATE_STRICT_SKIPS=true ./scripts/quality_gate.sh
```

Without `SKIP_SECRETLINT=true` a missing `npx` fails the gate: having
committed to `.secretlintrc.json` means a scan that never ran is not a pass.

---

## Git Hook Variables

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `SKIP_GLOBAL_HOOKS_CHECK` | `false` | `scripts/validate-git-hooks.sh` | Suggested escape hatch when a global hooks path is intentional; commit anyway after review |
| `SKIP_COMMIT_MSG_CHECK` | `false` | `scripts/commit-msg-hook.sh` | Skip the commitlint validation in the `commit-msg` hook (not recommended) |

---

## Validation Variables

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `MAX_SKILL_LINES` | `250` | `scripts/lib/skill-validation.sh` | Warning threshold for lines per `SKILL.md`; must be numeric |
| `MAX_SKILL_OVERRIDE` | *(unset)* | `scripts/loc_gate.sh` | Override the SKILL.md cap discovered from `AGENTS.md`/`.agents/config.sh`; leading zeros are normalized |
| `MAX_WASM_SIZE_BYTES` | `1048576` | `scripts/wasm_size_gate.sh` | Upper bound for WASM artifacts; must be numeric |

`MAX_SKILL_LINES` is a warning, not a failure — legitimate long skills can
raise it per run (`MAX_SKILL_LINES=999`) instead of editing the declared limit.

---

## Git-GitHub Workflow Variables

These belong to the `git-github-workflow` skill's atomic-commit pattern — no
script in `scripts/` reads them, and the quality gate never has. The
authoritative usage is
`.agents/skills/git-github-workflow/references/IMPLEMENTATION_ATOMIC_COMMIT.md`.

| Variable | Default | Documented by | Effect |
|----------|---------|---------------|--------|
| `ATOMIC_COMMIT_TIMEOUT` | `1800` | `git-github-workflow` skill reference | CI wait timeout in seconds for the commit→push→PR→verify cycle |
| `ATOMIC_COMMIT_BASE_BRANCH` | `main` | `git-github-workflow` skill reference | Target branch for the PR |
| `ATOMIC_COMMIT_NO_ROLLBACK` | `0` | `git-github-workflow` skill reference | Set `1` to keep the branch state for debugging instead of rolling back a failed cycle |

Example — an agent session running the `/atomic-commit` command
(`.opencode/commands/atomic-commit.md`) with non-default settings:

```bash
ATOMIC_COMMIT_TIMEOUT=3600 ATOMIC_COMMIT_NO_ROLLBACK=1
# Tell the agent: run /atomic-commit with these settings; keep the branch
# state for debugging if a phase fails.
```

---

## Self-Fix Loop Variables

Read by `scripts/self-fix-loop.sh` (each also has a CLI flag that takes
precedence).

| Variable | Default | Effect |
|----------|---------|--------|
| `SELF_FIX_LOOP_MAX_RETRIES` | `5` | Max fix iterations |
| `SELF_FIX_LOOP_TIMEOUT` | `1800` | Per-iteration timeout in seconds |
| `SELF_FIX_LOOP_POLL_INTERVAL` | `30` | Seconds between CI polls |
| `SELF_FIX_LOOP_AUTO_RESEARCH` | `1` | Use web research on failures |
| `SELF_FIX_LOOP_STRICT_VALIDATION` | `1` | Require ALL checks to pass |

---

## Docs Sync Variables

Read by `scripts/post-commit-docs-sync.sh` — the `learn` skill's git-hook
trigger mode. The hook is not installed by `bootstrap.sh`; run it manually or
copy it to `.githooks/post-commit`.

| Variable | Default | Effect |
|----------|---------|--------|
| `DOCS_SYNC_ENABLED` | `true` | Set to any value other than `true` to exit before doing anything |
| `DOCS_SYNC_QUIET` | `false` | Suppress progress messages |
| `DOCS_SYNC_LLM_TXT` | `true` | Regenerate `llms.txt`/`llms-full.txt` when markdown changed |

---

## Web Resolver Variables

Read by the resolver application under `tools/web-doc-resolver`
(`scripts/constants.py`, `scripts/semantic_cache.py`) and by the research
scripts that call it (`scripts/lib/research-engine.sh`,
`scripts/swarm-worktree-web-research.sh`).

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `WEB_RESOLVER_PROFILE` | `quality` | `scripts/lib/research-engine.sh`, `scripts/lib/swarm-analysis.sh` | Resolver cascade profile passed as `--profile` |
| `WEB_RESOLVER_MAX_CHARS` | `8000` | resolver constants + research scripts | Upper bound on resolved content length |
| `WEB_RESOLVER_MIN_CHARS` | `200` | resolver constants + research scripts | Lower bound below which a source is rejected |
| `WEB_RESOLVER_TIMEOUT` | `30` | resolver constants | Per-request timeout in seconds |
| `WEB_RESOLVER_EXA_RESULTS` | `5` | resolver constants | Results requested from the Exa provider |
| `WEB_RESOLVER_TAVILY_RESULTS` | `5` | resolver constants | Results requested from the Tavily provider |
| `WEB_RESOLVER_DDG_RESULTS` | `5` | resolver constants | Results requested from the DuckDuckGo fallback |
| `WEB_RESOLVER_CACHE_DIR` | `~/.cache/do-web-doc-resolver` | resolver constants | Base cache directory |
| `WEB_RESOLVER_CACHE_TTL` | `86400` | resolver constants | Cache entry TTL in seconds |
| `WEB_RESOLVER_SEMANTIC_CACHE_DIR` | `~/.cache/do-web-doc-resolver/semantic` | `scripts/semantic_cache.py` | Semantic cache directory |
| `WEB_RESOLVER_CACHE_TTL_DAYS` | `30` | `scripts/swarm-worktree-web-research.sh` | Day-based TTL exported to swarm child agents; must be numeric |

Provider API keys (`EXA_API_KEY`, `TAVILY_API_KEY`, `SERPER_API_KEY`,
`FIRECRAWL_API_KEY`, `MISTRAL_API_KEY`) are optional and documented in
`tools/web-doc-resolver/.env.example`.

---

## CI-Status Variables

Read by the CI-status freshness validator, the status writer, and the
persistence helper.

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `CI_STATUS_PATH` | `.github/ci-status/ci-status.json` | `scripts/check_ci_status_freshness.sh` | Artifact to validate; lets a test point at a fixture |
| `CI_STATUS_MAX_AGE_SECONDS` | `86400` | `scripts/check_ci_status_freshness.sh` | Max accepted age of `last_run` before the check fails |
| `CI_STATUS_BRANCH` | `main` | `scripts/check_ci_status_freshness.sh` | Branch for the optional `gh run list` comparison |
| `CI_STATUS_RUN_LIMIT` | `5` | `scripts/check_ci_status_freshness.sh` | Recent workflow runs fetched when `gh` is authenticated |
| `CI_STATUS_WORKFLOW` | `ci.yml` | `scripts/check_ci_status_freshness.sh` | Only this workflow's runs count as freshness evidence |
| `CI_STATUS_GH_RUNS_JSON` | *(unset)* | `scripts/check_ci_status_freshness.sh` | Inject the `gh run list` payload instead of fetching it; keeps the parity check testable without a live repository |
| `CI_STATUS_ALLOWED_SKIPS` | *(empty)* | `scripts/update-ci-status.py` | Allowlist of job ids whose skip is tolerated; a skipped required job otherwise yields `unknown` |
| `CI_STATUS_TIMESTAMP` | *(run time)* | `scripts/update-ci-status.py` | ISO-8601 run completion time written as `last_run` when backfilling provenance |
| `CI_STATUS_SYNC_BRANCH` | `ci/ci-status-update` | `scripts/persist-ci-status.sh` | Branch used for the ruleset-safe status artifact PR |
| `AUTOMATION_CI_WORKFLOW` | `ci.yml` | `scripts/merge_automation_pr.sh` | Workflow dispatched on the generated branch before merging |
| `AUTOMATION_CI_TIMEOUT_SECONDS` | `1200` | `scripts/merge_automation_pr.sh` | Max wait for the dispatched run to appear and finish; caller workflow timeouts leave room for this plus the merge wait |
| `AUTOMATION_MERGE_TIMEOUT_SECONDS` | `300` | `scripts/merge_automation_pr.sh` | Max wait for the PR merge box to report `CLEAN` |
| `AUTOMATION_POLL_SECONDS` | `10` | `scripts/merge_automation_pr.sh` | Poll interval for run and merge state |

---

## Swarm Research Variables

Read by `scripts/swarm-worktree-web-research.sh`.

| Variable | Default | Effect |
|----------|---------|--------|
| `WORKTREE_BASE` | `.worktrees` | Directory swarm worktrees are created under |
| `GITHUB_TIMEOUT` | `3600` | GitHub Actions wait timeout in seconds |
| `GITHUB_MERGE_METHOD` | `squash` | Merge method for swarm PRs |
| `GITHUB_FAIL_ON_WARNING` | `1` | Treat CI warnings as failures |

---

## CI/CD Detection Variables

Set automatically by CI providers; scripts detect them rather than asking you
to set them.

| Variable | Default | Effect |
|----------|---------|--------|
| `CI` | not set | `true` inside most CI providers |
| `GITHUB_ACTIONS` | not set | Any non-empty value marks a GitHub Actions run |

```bash
if [ -n "${GITHUB_ACTIONS:-}" ]; then
    echo "Running in GitHub Actions"
fi
```

---

## Output Control Variables

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `FORCE_COLOR` | auto (TTY check) | `scripts/quality_gate.sh`, `scripts/self-fix-loop.sh`, and other scripts with inline color helpers | `0` disables ANSI colors; any other value forces them on when the gate's `[ -t 1 ]` check would not |

```bash
FORCE_COLOR=1 ./scripts/quality_gate.sh | cat  # Force colors through pipe
FORCE_COLOR=0 ./scripts/quality_gate.sh        # Disable colors in terminal
```

---

## Generated-Output Variables

| Variable | Default | Read by | Effect |
|----------|---------|---------|--------|
| `LLMS_TXT` | `llms.txt` | `scripts/generate-llms-txt.sh` | Output path for the short LLM context file |
| `LLMS_FULL_TXT` | `llms-full.txt` | `scripts/generate-llms-txt.sh` | Output path for the full LLM context file |

Both exist so tests and `./scripts/update-all-docs.sh --dry-run` can generate
into a temporary directory and diff without touching the committed files.

---

## Combining Variables

```bash
# Quick quality check (no tests, no clippy)
SKIP_TESTS=true SKIP_CLIPPY=true ./scripts/quality_gate.sh

# Full CI run: every check must actually run
CI=true QUALITY_GATE_STRICT_SKIPS=true ./scripts/quality_gate.sh
```

---

## See Also

- `./scripts/quality_gate.sh` - Quality gate documentation
- `agents-docs/SCRIPTS.md` - Script reference (links here for variables)
- `.agents/skills/git-github-workflow/references/IMPLEMENTATION_ATOMIC_COMMIT.md` - Atomic-commit pattern
- `TROUBLESHOOTING.md` - Common issues and solutions
