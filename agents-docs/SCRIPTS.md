# Scripts Reference

> All scripts in `scripts/` with their purpose, usage, and dependencies.
> Keep this file updated when adding or removing scripts.

## Core Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `agent-toolkit.sh` | Unified CLI — wraps all scripts under one command | `./bin/agent-toolkit help` |
| `bootstrap.sh` | Single-command first-time setup (skills + hook + validate + gate) | `./scripts/bootstrap.sh` |
| `init_template.sh` | Scaffold a product repository from the template (identity rewrite, profile cleanup, self-removal) | `./scripts/init_template.sh --profile standard --repo <owner>/<repo>` |
| `doctor.sh` | Environment diagnostics; missing or broken gate tools fail under `QUALITY_GATE_STRICT_SKIPS` | `./scripts/doctor.sh` |
| `quality_gate.sh` | Multi-language quality gate (lint, test, format) | `./scripts/quality_gate.sh` |
| `minimal_quality_gate.sh` | Fast-path quality gate for CI debugging | `./scripts/minimal_quality_gate.sh` |
| `setup-skills.sh` | Create symlinks from `.agents/skills/` to CLI dirs (prunes dangling/orphan/`*-workspace` links) | `./scripts/setup-skills.sh` |
| `skill-pin-diff.sh` | Dry-run three-way comparison (pinned upstream, local copy, proposed upstream) for a shared skill; writes nothing | `./scripts/skill-pin-diff.sh --old-upstream DIR --local DIR --new-upstream DIR` |
| `persist-ci-status.sh` | Commit the CI status artifacts, converge them onto the default branch, and publish `CI Success` for a validated artifact PR | `./scripts/persist-ci-status.sh` |
| `merge_automation_pr.sh` | Dispatch CI for a `GITHUB_TOKEN`-created PR, certify the passing run, and merge once the ruleset reports `CLEAN` | `./scripts/merge_automation_pr.sh <pr> <branch> [subject]` |
| `install-bats.sh` | Ensure `bats` exists: apt first, else the pinned bats-core release, failing loudly when neither works | `./scripts/install-bats.sh` |
| `update-all-docs.sh` | Orchestrate documentation regeneration and command verification (`--dry-run` supported) | `./scripts/update-all-docs.sh [--dry-run]` |

## Validation Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `validate-skills.sh` | Validate skill symlinks and SKILL.md files | `./scripts/validate-skills.sh` |
| `validate-git-hooks.sh` | Warn on global hooks; fail when `core.hooksPath` resolves away from the tracked `.githooks/` | `./scripts/validate-git-hooks.sh` |
| `validate-links.sh` | Validate markdown links resolve inside the repository; path traversal is checked with or without `realpath` | `./scripts/validate-links.sh` |
| `validate-config.sh` | Validate `.command-verify.conf` (command-verification settings) | `./scripts/validate-config.sh` |
| `validate-workflows.sh` | Validate JavaScript blocks in workflows via `node -c`, and scan for script-injection risks | `./scripts/validate-workflows.sh` |
| `validate-github-actions-shas.sh` | Verify every external action is pinned to a real 40-character commit SHA | `./scripts/validate-github-actions-shas.sh` |
| `yaml_validate_workflows.py` | CI guard against YAML scalar-dedent regressions (the F8-class bug) | `python3 scripts/yaml_validate_workflows.py` |
| `validate_gemini_toml.py` | Validate Gemini CLI `.toml` command files carry their required fields | `python3 scripts/validate_gemini_toml.py` |
| `check-adr-compliance.sh` | Verify ADRs are registered in `plans/_status.json` and match project patterns | `./scripts/check-adr-compliance.sh` |
| `check-invariants.sh` | Validate `plans/invariants.json` schema and verify every file-based sensor resolves | `./scripts/check-invariants.sh` |
| `check-plan-numbering.sh` | Verify `plans/` numbering stays consistent and reports the next free plan/ADR id | `./scripts/check-plan-numbering.sh` |
| `check-skill-overlap.sh` | Keyless Tier-2 inter-skill similarity (5-gram Jaccard over `SKILL.md` bodies); `--strict` gates; *(manual-only)* | `./scripts/check-skill-overlap.sh [--strict]` |
| `verify-commands.sh` | Categorize every command reported by `discover-commands.sh`; fails closed when the discoverer is missing, fails, or yields nothing to verify (`--quick` stays advisory) | `./scripts/verify-commands.sh [--force\|--json\|--quick\|--silent]` |
| `discover-commands.sh` | Extract every command from every agent config into one JSON inventory (single awk pass) | `./scripts/discover-commands.sh [-o file] [-f json]` |
| `eval-skills.sh` | Static schema + input-fixture audit of `evals/evals.json`; standalone — the gate's eval path is `run-evals.py` (`bin/agent-toolkit eval`) | `./scripts/eval-skills.sh` |
| `check_ci_status_freshness.sh` | Validate `.github/ci-status/ci-status.json` schema v3, self-consistency, freshness, and optional `gh run list` parity | `./scripts/check_ci_status_freshness.sh` |
| `update-ci-status.py` | Derive the tri-state CI status artifact; `--check` is the fail-closed gate | `python3 scripts/update-ci-status.py [--check]` |
| `loc_gate.sh` | Enforce the per-file line limits declared in `AGENTS.md` | `./scripts/loc_gate.sh` |
| `wasm_size_gate.sh` | Enforce WASM binary size limits | `./scripts/wasm_size_gate.sh` |
| `check-skill-references.sh` | Fail when a live agent/skill surface references a folded skill name (`scripts/lib/folded-skills.tsv`) | `./scripts/check-skill-references.sh` |
| `check-agents-md-skills.sh` | Verify the AGENTS.md skill table matches `.agents/skills/` (the table is hand-curated, so it is checked, not generated) | `./scripts/check-agents-md-skills.sh` |
| `check-forbidden-paths.sh` | Fail-closed commit guard over changed paths (staged → work tree+untracked → CI base diff) whose file name matches the paths.py vocabulary (`.env` variants, sops files, service-account keys, SSH keys); missing or empty `scripts/lib/paths.py` fails, not skips | `./scripts/check-forbidden-paths.sh` |
| `check-cli-parity.sh` | Cross-CLI drift guard: command and agent names across `.claude`, `.opencode`, `.gemini` are compared against their union; `.claude/commands`, `.opencode/commands`, `.gemini/commands` are required inputs, agent dirs join when present | `./scripts/check-cli-parity.sh` |
| `check-lessons-consistency.sh` | Fail when `LESSONS.md`, `lessons.jsonl` and `self-learning-rules.md` disagree on which lessons exist | `./scripts/check-lessons-consistency.sh` |
| `secretlint_gate.sh` | Runs secretlint when `.secretlintrc.json` exists; fails closed if `npx` is missing (`SKIP_SECRETLINT=true` to skip) | `./scripts/secretlint_gate.sh` |
| `detect-duplicate-prs.sh` | Detect and defuse duplicate open PRs (ADR-035 guard) | `./scripts/detect-duplicate-prs.sh` |
| `cleanup-ci-status-prs.sh` | Close stale bot PRs; dry-run uses the same identity/age selector | `./scripts/cleanup-ci-status-prs.sh --dry-run` |

## Commit and Version Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `ai-commit.sh` | Build a valid conventional commit message for an agent | `./scripts/ai-commit.sh --type <type> [--scope <scope>] --subject <subject>` |
| `validate-commit-message.sh` | Validate a commit message file against commitlint | `./scripts/validate-commit-message.sh <commit-msg-file>` |
| `check-skip-ci-marker.sh` | Reject workflow-skip markers in commit-message prose (subject-line markers stay the deliberate artifact-commit pattern); shares the marker list in `lib/skip-markers.txt` with the commitlint rule | `./scripts/check-skip-ci-marker.sh <msg-file>` or `--stdin` |
| `normalize-metrics-timestamps.sh` | Normalize `.agents/metrics/*.jsonl` timestamps to `YYYY-MM-DDTHH:MM:SSZ`; *(manual-only)* | `./scripts/normalize-metrics-timestamps.sh` |
| `propagate-version.sh` | Propagate `VERSION` to every file that references it (general-purpose; see `agents-docs/TEMPLATE_VERSIONING.md`) | `./scripts/propagate-version.sh` |
| `bump_patch_version.sh` | Bump the patch version and append a changelog entry (general-purpose consumer utility — **do not run in this repo**, see `TEMPLATE_VERSIONING.md`) | `./scripts/bump_patch_version.sh` |
| `commit-msg-hook.sh` | Git `commit-msg` hook; enforces commitlint | Installed by `bootstrap.sh` |
| `pre-commit-hook.sh` | Pre-commit hook implementation; `.githooks/pre-commit` delegates here so the logic stays linted with other sources | Installed by `bootstrap.sh` (via `core.hooksPath=.githooks`) |
| `post-commit-docs-sync.sh` | Post-commit hook that regenerates changed docs for the `learn` skill's git-hook trigger mode | Run manually, or copy into `.githooks/post-commit` (not installed by `bootstrap.sh`) |
| `sha-pin-actions.sh` | SHA-pin GitHub Actions across workflow files | `./scripts/sha-pin-actions.sh [workflow-file]` |

## Generation and Update Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `generate-available-skills.sh` | Regenerate `agents-docs/AVAILABLE_SKILLS.md` from frontmatter | `./scripts/generate-available-skills.sh` |
| `generate-skill-catalog.sh` | Regenerate the intent-classifier skill catalog | `./scripts/generate-skill-catalog.sh` |
| `generate-skills-reference.sh` | Auto-generate `agents-docs/skills-reference.md` from skill frontmatter | `./scripts/generate-skills-reference.sh` |
| `generate-skills-readme.py` | Auto-generate `.agents/skills/README.md` | `python3 scripts/generate-skills-readme.py` |
| `generate-llms-txt.sh` | Generate `llms.txt` and `llms-full.txt` for LLM context (llmstxt.org) | `./scripts/generate-llms-txt.sh` |
| `refresh_python_locks.sh` | Recompile every uv-compiled hash-locked Python manifest with the pinned CI flags | `./scripts/refresh_python_locks.sh` |
| `refresh_vendored_skills.sh` | Deterministically three-way merge vendored do-harness skills to a release tag, optionally updating the manifest pins and harness pin digest | `./scripts/refresh_vendored_skills.sh [--tag vX.Y.Z] [--update-pin]` |
| `update-agents-registry.sh` | Update `agents-docs/AGENTS_REGISTRY.md` | `./scripts/update-agents-registry.sh` |
| `docs-sync.sh` | List changed markdown files (not an actual sync) | `./scripts/docs-sync.sh` |
| `analyze-codebase.sh` | Autonomous codebase analysis and self-learning | `./scripts/analyze-codebase.sh` |
| `archive-stale-plans.sh` | Archive stale progress updates under `plans/`; *(manual-only)* | `./scripts/archive-stale-plans.sh` |

## Workflow, Metrics and Advanced Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `swarm-worktree-web-research.sh` | Swarm analysis with web research | `./scripts/swarm-worktree-web-research.sh "topic"` |
| `self-fix-loop.sh` | Auto-fix CI failures in a loop | `./scripts/self-fix-loop.sh` |
| `run-evals.py` | Static smoke runner over `evals/evals.json` — structure and `files[]` resolution. Invokes no model | `python3 scripts/run-evals.py` |
| `behavioral-eval.py` | Opt-in paired behavioral evaluation (`plan`/`run`/`compare`/`bless`) through an operator-supplied adapter. Invokes no model itself; not in the default gate | `python3 scripts/behavioral-eval.py plan --skill skill-evaluator` |
| `gh-labels-creator.sh` | Create GitHub labels | `./scripts/gh-labels-creator.sh --ci` |
| `run_act_local.sh` | Optional local GitHub Actions rehearsal via `act` (never blocks the gate) | `./scripts/run_act_local.sh` |
| `log-metric.sh` | Append a task metric entry to the correct per-agent metrics file | `./scripts/log-metric.sh '<json>'` |
| `append-abstention-metric.sh` | Record an agentic-abstention event (agent, task, reason, step); *(manual-only)* | `./scripts/append-abstention-metric.sh <agent> <task> <reason> <step> <signals>` |
| `benchmark-command-verify.sh` | Benchmark the command verification system; *(manual-only)* | `./scripts/benchmark-command-verify.sh` |

## Shared Library

| File | Purpose |
|------|---------|
| `lib/skill-validation.sh` | Shared skill validation functions (includes the `MAX_SKILL_LINES` warning threshold) |
| `lib/skill_frontmatter.py` | Dependency-free bounded frontmatter reader and spec/template field checks (`--batch` reads SKILL.md paths from stdin, one record per path) |
| `lib/optional_skills.sh` | Shared default-unlinked skill names for setup and validation |
| `lib/worktree-manager.sh` | Git worktree management functions |
| `lib/lang-checks.sh` | Project language detection plus per-language lint/test runners |
| `lib/quality-gate-report.sh` | Closing skip/drift/verdict reporting for `quality_gate.sh` |
| `lib/link-validation.sh` | Helpers sourced by `scripts/validate-links.sh`; lexical path fallback keeps traversal checks honest without GNU `realpath` |
| `lib/lint_cache.sh` | File-hash cache in `.git/lint-cache/` so linters skip unchanged files |
| `lib/command-categories.sh` | Command safety categorization (`categorize_command`), hardened keyword lists |
| `lib/command-cache.sh` | Git-diff-based cache management for command verification |
| `lib/command-invalidation.sh` | Git-diff-based cache invalidation rules (overridable in `.command-verify.conf`) |
| `lib/research-engine.sh` | Web research and resolution functions for scripts that need them |
| `lib/research_summary.py` | Aggregates batch web-research JSON outputs into `_summary.json` for `swarm-worktree-web-research.sh` |
| `lib/swarm-analysis.sh` | Swarm analysis execution and synthesis functions |
| `lib/self-fix-actions.sh` | Local remediation strategies sourced by `self-fix-loop.sh` |
| `lib/paths.py` | Path safety: forbidden-path, sensitive-prefix and traversal validation |
| `lib/skip-markers.txt` | Workflow-skip marker vocabulary GitHub honors anywhere in a commit message; single authority for the commitlint rule and `check-skip-ci-marker.sh` |
| `lib/validate_metrics.py` | Single per-agent metrics JSONL validator shared by the quality gate and `validate-metrics.yml` (`python3 scripts/lib/validate_metrics.py .agents/metrics`) |
| `lib/eval_types.py` | Python eval type definitions |
| `lib/eval_validators.py` | Python eval validation logic |
| `lib/eval_executors.py` | Python eval execution logic |
| `lib/folded-skills.tsv` | Folded skill names → successors, consumed by `check-skill-references.sh` |
| `lib/refresh_vendored_skills.py` | Upstream resolution, pin updates, and orchestration behind `refresh_vendored_skills.sh` |
| `lib/vendored_skill_merge.py` | Three-way merge, digest, and manifest helpers used by `refresh_vendored_skills.py` |

## Environment Variables

The complete environment-variable reference — defaults, readers, and effects
— lives in [`ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md). It is the
single source; this file does not duplicate the table. *(manual-only)* markers
above mean the script is not wired into the quality gate, CI workflows, or git
hooks and must be invoked by hand.

## Exit Codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Warning / non-critical failure |
| `2` | Critical failure (blocks commit) |
| `3` | Check skipped — required tool unavailable; the caller must report it, never count it as a pass |

### Skipped vs. passed checks

A gate that passes must not imply a check ran. `quality_gate.sh` records every
check it could not run in `SKIPPED_CHECKS` and prints them as one summary line,
`⚠ Skipped checks (n): ...`, on both the pass and the fail path. Skips cover an
absent optional tool (`shellcheck`, `markdownlint-cli2`, `cargo`, and `python3`
for the Gemini TOML and metrics groups) and a `package.json` script the project
does not declare (`lint`, `typecheck`, `test`).

Helper gates that run as separate processes signal the same condition with
exit code `3` (`secretlint_gate.sh` follows this protocol when stubbed in
fixtures; the real helper fails closed instead — see its row above) and the
gate translates that into a skip record. Adopters adding a helper gate should follow
the same convention instead of exiting `0` when their tool is absent.

The same rule applies one layer up. `make test` prints
`test: SKIPPED (bats is not installed ...)` rather than a silent successful
recipe, and the CI `Run BATS tests` step fails when `tests/*.bats` exist but the
runner is missing — only a repository with no BATS files reports a skip there.
`make test-py` fails when pytest is missing, and `make ci` runs both
`test-py` and `test`, so a green `ci` cannot mean the Python suite never ran.
`scripts/self-fix-loop.sh` warns when it detects a failure category whose fixer
is not installed, instead of reporting only that no fix was available.

`scripts/doctor.sh` reports the same tools the gate would skip. Its
`Quality gate tools` section lists `shellcheck`, `markdownlint-cli2`, `npx` and
`python3`, warns about each absent one by default, and reports a hard `✗` (with a
non-zero exit) under `QUALITY_GATE_STRICT_SKIPS=true` - otherwise a fresh clone
could look healthy under exactly the settings that make CI fail. Presence is not
enough either: each tool is probed (`--version`, `python3 -c 'import json'`), so
an installed-but-broken binary is always a failure - the gate finds it with
`command -v`, runs it, and fails without saying why. Tools the gate only needs
conditionally (`yamllint`, `cargo`) stay in an advisory section.

Because a skip is still exit `0`, a green run can hide one. Set
`QUALITY_GATE_STRICT_SKIPS=true` to require every check to have actually run:
the gate then prints `✗ Strict skip mode: n check(s) could not run (...)`, sets
`FAILED`, and exits `2`. The `Quality Gate` CI job runs with it enabled, so a
runner missing `shellcheck`, `markdownlint-cli2` or `npx` fails instead of
passing. Locally, leave it unset unless you are verifying the gate itself.

## Dependency Map

```mermaid
graph TD
    A[quality_gate.sh] --> B[validate-skills.sh]

    A --> D[validate-links.sh]
    A --> E[BATS tests]
    B --> F[lib/skill-validation.sh]
    C --> F
    G --> I[validate-git-hooks.sh]
    H --> A
    J[setup-skills.sh] --> K[.claude/skills symlinks]
    J --> M[.qwen/skills symlinks]
    B --> K
    B --> M
```
