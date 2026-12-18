# Harness Engineering

> Reference doc - not loaded by default. Link from AGENTS.md or a skill as needed.

`coding agent = AI model(s) + harness`

The harness is everything around the model: AGENTS.md, MCP servers, skills, sub-agents,
hooks, and back-pressure mechanisms. Harness engineering is the practice of tuning these
surfaces to improve output quality and reliability.

## Core Principle: Iterate on Failure

Do not design the ideal harness upfront. Add configuration **only when the agent actually
fails**. When a failure occurs, engineer a solution so it cannot happen the same way again.
Throw away what does not help - more config is not always better.

A mistake seen **twice** earns both halves: a guide line so it is not repeated, and a
sensor so it cannot pass unnoticed. One alone is a half-loop — feedforward-only agents
never learn whether a rule worked, feedback-only agents keep making the same mistake.

## Sensor Contract (`do-harness.toml`)

Guides are feedforward: `AGENTS.md`, `agents-docs/`, `.agents/skills/`. Sensors are
feedback: the deterministic commands that decide whether a change is admissible. They
live in `do-harness.toml` at the repository root, which is the **sensor contract** — the
single place that says what this repository actually runs.

**Installation is pinned.** `do-harness` is a separate binary, not a repository
dependency; `./scripts/quality_gate.sh` remains the required gate and never calls it.
Do **not** use the upstream `curl … | sh` installer anywhere, in CI or locally: it
tracks `main`, which contradicts this repository's rule that every executed dependency
is pinned. Pin a release tag **and** verify the published SHA-256 digest instead —
`.github/workflows/harness.yml` does exactly that, and the `do-harness.toml` comments
record which release the contract was written against. The weekly drift run is
`.github/workflows/harness-weekly.yml`, a schedule-only caller of the same job;
it exists separately because GitHub never registered the cron when it was added
to `harness.yml` after that workflow was created.

**Keep its state out of the tree with `--output`.** `verify` writes evidence into
`.do-harness/` by default, and `distill`/`learn` write `.agents/events/`. Do not try to
ignore those with a `.gitignore` edit: `.gitignore` is in the `FORBIDDEN_PATHS`
vocabulary that `scripts/check-forbidden-paths.sh` enforces, that guard is fail-closed by
design with no skip variable, and `tests/quality-gate-skips.bats` asserts the gate exits 0
on a clean tree — so the edit both stops the gate and turns that suite red.

Point the evidence at the already-ignored `.cache/` directory instead. This was verified
to leave no `.do-harness/` behind at all:

```bash
do-harness verify --set feedback --output .cache/do-harness/evidence.json
```

`.cache/` is already gitignored and already excluded from the linters, so nothing new
enters the repository and no policy change is needed.

```bash
# EV is the one flag that matters for tidiness; set it once per shell.
EV="--output .cache/do-harness/evidence.json"

do-harness verify --set feedback $EV      # the edit loop: guide + format integrity
do-harness verify --simulate              # the exact plan, nothing executed
do-harness verify --set verification --changed $EV   # only sensors the diff selects
do-harness verify --set main --record $EV # before calling work done
do-harness verify --set main --record --strict $EV   # same, but reject weak evidence
do-harness explain --changed              # which sensors the diff selects
do-harness status --set verification      # evidence freshness; runs nothing
do-harness lint                           # read the guides back against the sensors
```

The skills CLI is the feedforward half of the same loop — pick guidance without
reading the whole catalog, and prove the vendored copies still match upstream:

```bash
do-harness skills suggest --query "review this pull request" --limit 5
do-harness skills drift                   # vendored skills vs their pinned digests
do-harness eval --skill pr-triage         # behavioral evals for one skill
```

`skills suggest` ranks `.agents/skills/*/SKILL.md` by frontmatter metadata only
(offline, deterministic); read only the selected `SKILL.md` and the references it
names. Install and pinning follow the rule documented above: pinned release tag
plus SHA-256 digest, never the upstream `curl | sh` installer.

CI runs the `verification` set plus `lint` in `.github/workflows/harness.yml`. That
workflow is deliberately **not** part of the `CI Success` aggregate: the harness is a
developer loop, and `CI` remains the required gate. Promoting it is a separate decision
that needs the contract to be stable first.

It also does not run on every push. The sensors name the same commands `CI` already runs,
so a run per push would buy a 6 MB download to re-learn what `CI` just proved. It fires
when `do-harness.toml`, the workflow itself, a sensor script it names (`scripts/lib/**`,
`scripts/check-*.sh`, `scripts/validate-*.sh`), or a linter config the sensors invoke
(`.yamllint.yml`, `.markdownlint-cli2.jsonc`, `.shellcheckrc`) changes, on
`workflow_dispatch`, and weekly on a cron — the calendar run exists because only time
reveals a pinned release that disappeared, a digest that stopped matching, or a linter
pin that no longer resolves. A failed weekly run files one idempotent issue instead of
only going red in the Actions tab, which nobody watches; that is the same pattern
`audit-actions.yml` uses for its own drift checks.

Every sensor is exercised by CI, not merely declared: the linters and validators run in
the `quality-gate` job of `ci.yml` — most via `scripts/quality_gate.sh`, `yamllint` as
its own pinned step — the test suites (`pytest`, BATS, every `tests/*.sh` suite,
including the commitlint rules) run in the `test` job, and the metrics validator runs in
`validate-metrics.yml`. The YAML authority is `.yamllint.yml` (`extends: default`,
line-length 120, indentation 2 spaces): the gate step, the `yamllint` job in
`yaml-lint.yml`, and the `yamllint` sensor all run the same
`yamllint -c .yamllint.yml .github/`, so YAML policy moves in exactly one file. Warnings
(including `truthy`) do not fail the gate; errors do.

Four signal sets exist: `feedback` (fast, the edit loop: guide and format integrity plus
`links`), `verification` (repository contracts: workflows, action pins, links, ADRs,
plan numbering, CLI parity, invariants, file size), `main` (everything, including
`pytest` and BATS), and `release` — `main` plus the guards that certify a release
candidate: `secretlint`, `forbidden-paths`, `commitlint-rules`, and `metrics`.
`--changed` narrows a set to sensors whose `when-changed` globs match the diff, which is
what keeps a loop fast.

`do-harness lint` is the drift detector: it reports skills no sensor names and guides
that reference a path with no `SKILL.md`. The `skill-without-sensor` warnings are
advisory — most skills are inferential guidance with no computational check, and that
is legitimate (`do-harness lint` on this repository: 0 errors, 52 advisory warnings).
The `skill-without-contract` **error** is not: it means a guide points at a skill
directory that does not exist.

`--strict` enforces strong evidence — non-zero on a skip or on a beat with no timing or
exit code — so it only makes sense together with `--record`, which is what persists those
fields. `--strict` alone reports `error: weak evidence` even when every sensor passed,
which reads like a failure and is not one. Two more traps worth knowing: `argv` is
executed directly with no shell, so a glob in `argv` reaches the program unexpanded and
needs `bash -c`; and `bats -j` exits 0 having executed zero tests when GNU parallel is
absent, so the `bats` sensor runs serially and names `tests/*.bats` exactly as CI does.

### Rules that keep the contract honest

- **A sensor must name a command the repository already runs.** Copying a sensor from
  another stack produces a red gate that means "no toolchain", not "bad change". This
  repository is shell + Python + Markdown + YAML, so its sensors are exactly the
  validators it ships plus the linters CI installs.
- **Never let a check report success for "never ran".** A skipped required job, an
  unrunnable sensor, and a stale evidence artifact are all *missing* verification, not a
  pass. The bare `pytest` at the root is the cautionary case: it collected nested tool
  suites, died on their module layout, and made the default invocation disagree with CI.
  `pytest.ini` now pins `testpaths`, and every sensor names the same path CI runs.
- **Static validation is not behavioral proof.** `verify` proves structure, not skill
  effectiveness. Do not describe an exit 0 as evidence that a skill works.
- **Add a sensor when a failure escapes**, not when a hypothetical one might. A sensor
  nobody reads is a cost.

## Vendored Upstream Skills

Four skills are managed from [`d-o-hub/do-harness`](https://github.com/d-o-hub/do-harness)
(the same project whose CLI backs the sensor contract): `harness` (the
feedforward/feedback self-correction loop), `pr-triage` (end-to-end GitHub PR
triage and merge), `issue-to-pr` (open issues and plan tasks to focused PRs), and
`skill-distiller` (compress verified traces into skills). They are copied from the
release recorded in the skills manifest, then adapted to this repository's gates: the
required `version:`/`category:` frontmatter, the `## Rationalizations` and
`## Red Flags` sections, a third eval case, and no folded-skill references.

`.agents/skills-manifest.toml` pins each managed tree with an upstream commit and
a `content_sha256` digest. The `skills-drift` sensor in `do-harness.toml` runs
`do-harness skills drift` (offline, check-only) so a local edit to a vendored
skill surfaces as drift instead of silently diverging:

```bash
do-harness skills drift                  # one line per managed skill
```

`./scripts/refresh_vendored_skills.sh [--tag vX.Y.Z] [--update-pin]` merges
upstream changes since each recorded commit into the local tree with a
deterministic three-way merge, preserving the local adaptations above. It
refreshes the manifest pins and digests on success and aborts before writing
on any conflict so a maintainer resolves it by hand. With `--update-pin` it
also rewrites `.github/do-harness-pin.json` from the release's `checksums.txt`
when the target tag is newer.

A downstream repository that pins one of these skills rather than vendoring all
four follows [Pinned Updates for Shared Skills](PINNED_SKILL_UPDATES.md): the
same manifest entry, a three-tree dry-run comparison, and a reviewed update that
never overwrites local guidance.

## Keeping the Harness Current

`.github/workflows/track-do-harness-release.yml` runs weekly (and on demand):
it compares the tag in `.github/do-harness-pin.json` against the latest
`d-o-hub/do-harness` release, runs
`./scripts/refresh_vendored_skills.sh --tag "$LATEST" --update-pin`, reads the
digest for the musl asset from that release's `checksums.txt`, and opens a
`ci(harness): bump do-harness pin ...` pull request when the upstream version is newer.
`.github/workflows/refresh-vendored-skills.yml` runs weekly to refresh the
vendored skills against the latest release tag. Both workflows are gated by
the default branch and `MAINTAINER_AUTOMATION=true`, and delegate merging to
`scripts/merge_automation_pr.sh` so a `GITHUB_TOKEN`-created PR waits for a
dispatched CI run before reaching `CLEAN`. Harness Sensors verifies the digest
and runs the verification set.

## AGENTS.md Guidelines

- Keep under **200 lines** (`MAX_LINES_AGENTS_MD` in `AGENTS.md`); human-written (never auto-generated — LLM-generated files hurt quality)
- Concise and universally applicable - every instruction costs tokens
- Use progressive disclosure: detailed docs in `agents-docs/`, not the root file

## Skills (Single Canonical Source)

All skills live in `.agents/skills/`. Claude Code and Qwen Code use symlinks
(`.claude/skills/`, `.qwen/skills/`) created by `./scripts/setup-skills.sh`.
OpenCode and Gemini CLI read skills directly from `.agents/skills/` - no symlinks needed.
See `agents-docs/SKILLS.md`.

## MCP Servers

- Only connect servers you actively use and trust
- Tool descriptions inject into the system prompt - each one consumes instruction budget
- Prefer well-known CLIs (GitHub, Docker, databases) over MCP
- Write thin CLI wrappers with concise output rather than verbose MCP responses
- Never connect to untrusted MCP servers - they are a prompt injection vector
- **MCP Tool Search** (Claude Code v2.1+): Reduces MCP context overhead by ~85%
  via on-demand tool loading. Enable in settings to avoid loading all tool schemas
  at session start.

## Observability

Track agent behavior for debugging and cost control:

- **Task-level**: Use `./scripts/log-metric.sh '<json>'` after every task (see `AGENTS.md` Post-Task Protocol). Entries go to `.agents/metrics/metrics-{agent}.jsonl`.
- **Session-level**: Use `claude --verbose` for detailed session tracing
- **Monthly**: Run `dora-report` skill for aggregated metrics
- **Cost attribution**: Add `session_id` to metrics entries to group work by session

## Supported AI Agents

| Agent | Skills Location | Sub-agents | Parallel Capabilities |
|-------|-----------------|------------|----------------------|
| Claude Code | `.claude/skills/` (symlinks) | `.claude/agents/` | Agent Teams, Agent View, Dynamic Workflows, Worktrees |
| Gemini CLI | `.agents/skills/` (direct) | `.gemini/agents/` | Sub-agents |
| OpenCode | `.agents/skills/` (direct) | `.opencode/agents/` | Sub-agents |
| Qwen Code | `.qwen/skills/` (symlinks) | - | - |

For Agent Teams, Dynamic Workflows, and Worktrees details, see `AGENT_TEAMS_GUIDE.md`.

## Further Reading

| Topic | File |
|---|---|
| Skills | `agents-docs/SKILLS.md` |
| Sub-Agents | `agents-docs/SUB-AGENTS.md` |
| Hooks | `agents-docs/HOOKS.md` |
| Back-Pressure | `agents-docs/CONTEXT.md` |
