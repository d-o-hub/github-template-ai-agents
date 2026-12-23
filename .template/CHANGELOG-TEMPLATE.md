# Changelog (Template)

All notable changes to this template will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- `refresh-python-locks.yml` pushes and opens its PR with the optional
  `AUTOMATION_TOKEN` secret, so default-setup CodeQL can run and auto-merge is
  not left blocked (#1262). Without the secret it falls back to `GITHUB_TOKEN`
  and logs a warning.

## [0.5.0] - 2026-12-18

### Added

- `fuzz/fuzz_skill_frontmatter.py` and `.clusterfuzzlite/` add an Atheris fuzz
  target, digest-pinned ClusterFuzzLite builder, and `.github/workflows/fuzz.yml`
  to exercise `scripts/lib/skill_frontmatter.py` with hash-locked
  `fuzz/requirements.lock`; the workflow runs Atheris on parser changes and
  smoke-tests the ClusterFuzzLite image (OpenSSF Scorecard Fuzzing) (#1248).
- `scripts/refresh_python_locks.sh` and `.github/workflows/refresh-python-locks.yml`
  recompile the four uv hash-locked Python manifests weekly and after manifest
  pushes, then open or update a PR and merge through certified CI (#1248).
- `scripts/refresh_vendored_skills.sh` and
  `scripts/lib/refresh_vendored_skills.py` deterministically three-way merge
  vendored do-harness skills to a release tag (preserving local adaptations,
  aborting on conflicts) and optionally rewrite the manifest pins and
  `.github/do-harness-pin.json`; `.github/workflows/refresh-vendored-skills.yml`
  runs it weekly and delegates merging to `scripts/merge_automation_pr.sh` (#1248).

### Changed

- Dependabot now tracks github-actions, npm CI tools, and all four pip
  manifests (including `/fuzz`) with release cooldown, grouped minor/patch
  updates, separate security groups, and scoped commit messages. Auto-merge
  now checks the commit's `version-update` metadata and merges only verified
  minor/patch updates; majors and unknown metadata wait for maintainer review
  (#1248).
- `track-do-harness-release.yml`, `track-gitleaks-release.yml`, and
  `sync-turso-skill.yml` open or update SHA-pin/branch PRs and delegate to
  `scripts/merge_automation_pr.sh`; gitleaks major bumps stay open for review.
  Scheduled and mutating jobs are gated by the default branch and
  `MAINTAINER_AUTOMATION=true` with job-scoped write permissions (#1248).
- Tooling and action pins refreshed: setup-node v7.2.0, setup-python v7.1.0,
  setup-go v7.1.0, `peter-evans/create-pull-request` v8.1.4,
  `github/codeql-action` v4.39.7, `reviewdog/action-actionlint` v1.85.1,
  bats-core v1.14.0, Ruff 0.17.7, Black 26.12.0, pytest 9.2.0, and PyYAML 6.0.5
  (#1248).

### Fixed

- Stale action pin comments now match their pinned releases
  (`actions/upload-artifact` v7.0.2, `actions/checkout` v7.0.1) (#1248).

## [0.4.0] - 2026-12-14

### Added

- `template-changelog` skill for maintaining this template's own release
  history in `.template/CHANGELOG-TEMPLATE.md`, keeping root `CHANGELOG.md`
  clean for generated products, and cutting changelog-only releases without
  tags or GitHub Releases. The initializer removes the template-only skill from
  generated repositories (#1219).

### Changed

- `make ci` now runs the Python test suite (`test-py`) in addition to BATS, so
  a green local `ci` covers the suites CI runs (#1225).
- Skill validation now treats a `SKILL.md` over 250 lines as an error, warns at
  220 lines, and reports reference-file line counts. The `pr-triage` guidance
  moved to `references/sweep-orchestration.md` to stay under the limit
  (#1222, #1223).

### Fixed

- `pr-triage`'s merge guard now rejects a base that moved since the review
  receipt, preventing a merge against an advanced or retargeted base (#1230).
- The weekly harness drift check runs from a schedule-only
  `harness-weekly.yml`; the previous cron in `harness.yml` never registered
  with GitHub. Minimal and Standard repositories prune the caller with the rest
  of the harness automation (#1231).

## [0.3.1] - 2026-12-11

### Added

- four skills vendored from `d-o-hub/do-harness` (`harness`, `pr-triage`,
  `issue-to-pr`, `skill-distiller`), pinned in `.agents/skills-manifest.toml`
  and guarded by the new `skills-drift` sensor (`do-harness skills drift`)
  (#1210).
- `track-do-harness-release.yml`: weekly check that compares the pinned
  tag in `.github/do-harness-pin.json` against the latest upstream release and opens a pin-bump PR
  with the digest read from the release's `checksums.txt` (#1210).

### Changed

- harness pin bumped from `v0.7.0` to `v0.10.0` (no breaking changes upstream)
  (#1210).
- CI tool installs are hash-locked: npm tools use a committed lockfile and
  `npm ci`, pip tools use `--require-hashes`, and the skills/tools loop fails
  closed when a manifest lacks a lock. OpenSSF Scorecard Pinned-Dependencies
  now reports 10/10 (#1215).
- workflow `GITHUB_TOKEN` write permissions are scoped to the jobs that need
  them instead of the whole workflow (#1212).

### Fixed

- the locked CI tools were refreshed to patched `markdown-it`, `smol-toml`,
  `js-yaml`, and `katex` releases, clearing the Dependency Review and Trivy
  findings (#1215).

## [0.3.0] - 2026-12-10

### Added

- one-time repository initializer (`scripts/init_template.sh`) that sets the
  repository identity, version state, and adoption profile, with Linux, macOS,
  and Windows smoke tests (#1194).
- OpenSSF Scorecard and dependency-review workflows for supply-chain scoring
  and blocked vulnerable dependency changes (#1193).
- community health files: `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `CODEOWNERS`,
  and structured bug/feature issue forms (#1191).

### Changed

- template releases are changelog-only: a release edits only
  `.template/CHANGELOG-TEMPLATE.md`; `VERSION`, `README.md`, and Sonar
  properties stay untouched (#1186).
- README refreshed: decorative checkmarks removed, CI-status artifacts
  clarified, and the adopter-facing sections tightened.
- GOAP state archived by round; DORA reporting now counts archived rounds
  (#1195).
- Python development tooling is pinned in `requirements-dev.txt` and installed
  from the hash-locked `requirements-dev.lock`; Dependabot tracks updates and
  tests guard drift (#1192, #1197, #1205).

### Removed

- Windsurf and Cursor support (`.windsurf/`, `.cursor/`, `.cursorrules`) and
  the redundant `GEMINI.md`/`QWEN.md` instruction files. Gemini CLI and Qwen
  Code now load `AGENTS.md` through `context.fileName` (#1202).
- orphaned PR verification guides and the oversized PR template, replaced by
  a concise checklist (#1190).

### Fixed

- OpenSSF Scorecard can inspect `SECURITY.md` and the workflows in repository
  archives; the security policy links directly to the private advisory form
  (#1203).
- the vendored `web-doc-resolver` no longer depends on vulnerable Pillow,
  requests, or pytest releases, and its pickle-based cache is replaced by a
  JSON-backed SQLite cache; Scorecard's vulnerability scan reports zero
  findings (#1206).

## [0.2.17] - 2026-12-08

### Added

- pinned do-harness sensor contract adopted by CI as the harness evidence
  channel (#1145).
- executable-invariants registry `plans/invariants.json` with canonical
  checker `scripts/check-invariants.sh`, integrated into the ADR compliance
  gate (#1039).
- forbidden-path and CLI-parity gate validators with shared helpers and
  deduplicated test suites (#1125, #1123).
- opt-in paired behavioral evaluation runner (`scripts/behavioral-eval.py`)
  with a versioned adapter contract, redacted machine-readable artifacts, a
  `workflow_dispatch`-only workflow, and an explicit reviewed
  baseline-blessing path. Default quality gates remain offline and
  credential-free (#1073).
- portable `nested-build-isolation` skill for diagnosing nested build and test
  subprocesses under coverage or instrumentation (#1042).
- optional `do-context-shield` privacy guidance with eval coverage (#1062).

### Changed

- template changelog boundary enforced: the release-drafter changelog job is
  removed, so root `CHANGELOG.md` stays the adopter placeholder and template
  history is recorded only here (ADR-047).
- harness trigger scoping: the sensor-contract run fires on contract changes
  only instead of every push (#1147).
- harness pin bumped from `v0.6.0` to `v0.7.0` (no breaking changes upstream)
  (#1154).
- wave-1 CI lessons distilled into the skills: Codacy counts each new Rust
  `unsafe` expression even under a module-level `allow(unsafe_code)`, and
  parallel atomic PRs are checked for shared paths before they are opened
  (#1155).
- skill consolidation continued per the audit distillation: `codacy`,
  `docs-hook`, and document-rendering-and-locators folded into their
  successors (#1132); migration-refactoring references consolidated into one
  catalog (#1133); git-github-workflow sources split under the 500-line cap
  (#1135).
- web-doc-resolver extracted from the skill into `tools/` as a standalone
  application; research scripts call the resolver CLI entrypoint instead of
  the library module (#1126, #1136).
- `turso-db` synced with Turso docs v0.8.4 (#1149); `memory-context` retrieves
  source text and verifies freshness through the CSM contract (#1047).
- web research migrated to the Firecrawl v2 SDK and diagnostic endpoint, with
  a vendored contract test guarding the request shape.
- maintainer-audit batch applied across secrets, hooks, cleanup, Make targets,
  and skill routing (#1120); repository-specific workflow state removed.

### Removed

- deprecated `dynamic-catalog.sh` shim deleted; the canonical generator
  `scripts/generate-skill-catalog.sh` is the only catalog entry point (#1156).
- retired `jules-delegator` skill and the Jules journal directory removed
  (#1170, #1165).

### Fixed

- Dependabot PR titles satisfy the mandatory `type(scope): subject` rule:
  `commit-message.include: "scope"` makes them `ci(deps): ...` instead of
  `ci: ...`, so title lint no longer blocks dependency updates (#1178).
- Dependabot auto-merge recognises GraphQL bot authors: the API returns the
  login `dependabot` with `__typename: Bot` instead of `dependabot[bot]`, so
  the old comparison skipped every Dependabot PR instead of arming merge.
- bot-created automation PRs no longer strand: the llms, version-propagation,
  and patch-release workflows dispatch CI on the generated branch and publish
  the required `CI Success` status only after that run passes before merging.
- template gates made deterministic and bounded (#1143).
- dependabot gate fixes: dependency-bot PRs unblocked from template-side
  gates (#1138) and auto-merge allowed to run once checks finish (#1140).
- workflow version-pin tests now recognise the codeql-action `v4.39.1` and
  actionlint `v1.80.6` SHAs pinned by the Dependabot bump in #1065, which had
  left `main` with two false test failures.
- sensitive-path validation extended to more credential prefixes and suffixes:
  access keys, client secrets, workload identity, service accounts,
  encryption/master keys, and passcode/API app tokens (#1030, #1054, #1061,
  #1070, #1088, #1092, #1166).
- SSRF URL validation normalizes shorthand IPv4 forms (#1079).
- gate output reports skipped checks explicitly and skill validation runs
  faster (#1080).
- commitlint confines workflow-skip markers to the subject line (#1152).
- security workflows no longer depend on blocked `pull_request_target`
  triggers (#1159).

## [0.2.16] - 2026-10-20

### Added

- turso-db skill synced with latest Turso docs (v0.8.2).

### Changed

- separate maintainer policy from adopter defaults in template.
- age LESSON-049 against what has since merged in docs.
- distill open-PR security learnings into skills in docs.
- correct LESSON-046 and record the Codacy check latency in docs.

### Performance

- eliminate nested subshell fork overhead in scripts.
- eliminate awk subshell in detect-duplicate-prs.sh loop.
- eliminate process forks in duplicate prs detection loop.

### Fixed

- block .yarn, .composer, .helm, .serverless, and .gitmodules in path validation.
- block .sops.yaml and .sops.json sensitive suffix patterns in paths.
- fail SSRF checks closed and block IPv6-embedded IPv4 ranges.
- match octal IPv4 normalization in async SSRF guard.
- expand sensitive file suffix protections in paths.
- normalize octal IPv4 formats in SSRF URL validation.
- block .bunrc and .pnpmrc in path validation.
- expand path validation for pip, bundle, and sops.
- block .ppk and .keytab in path validation.
- block backup credential files in path validation.
- add identity token prefixes to path validation.
- harden path validation for api_secret and app_key.

- Resolver base installs now avoid eager optional-ML imports, use their declared
  search dependency, follow the httpx client/timeout contract, and accept first
  writes to empty caches. The quick start invokes the real CLI with supported
  flags; transport, redirect, cache, and minimal-dependency regressions cover it.
- Jules retrieval guidance distinguishes default patch inspection from local
  `--apply`, verified with native CLI help. Skill-based blind grading and real
  runtime dogfooding are documented with historical results retained (LESSON-048).
- Jules handoffs now require local verification after diff review and commit-
  policy validation before authorized shipping; examples no longer hardcode a
  security scope or treat agent-created branches as automatic rewrite permission.
- The creator frontmatter eval now explicitly asks about optional/version
  policy and drops an unrelated body-limit assertion. Selected paired behavioral
  findings, including exclusions and residual misses, are recorded in
  `plans/skill-behavioral-spot-check.md` separately from static checks.
- Adopter instructions now separate Full template maintenance from Minimal/
  Standard product defaults, cover copied CI/telemetry cleanup, and require
  product-specific CI commands. Version-flow guidance matches the actual scripts.
- Skill setup and validation share the default-unlinked manifest. Frontmatter
  field and authoring errors now fail validation; routing output counts actual
  rules in both tracked configurations. Static eval contracts require three
  typed cases and consistent bucket/fixture checks, without claiming model proof.
- CI-status cleanup recognizes both Actions author identities, shares its
  conservative age selector with dry-run, and uses portable timestamp conversion.
- Skill authoring/evaluator guidance distinguishes static checks from manual
  behavioral evidence; Jules/voice evals gain stronger boundary assertions, and
  malformed architecture/Codeberg metadata now uses spec-compatible strings.
- LESSON-046's root cause was wrong and has been corrected. It attributed a
  missing `Codacy Static Code Analysis` check to `[skip ci]` on the PR head and
  prescribed `git commit --amend` plus a force-push. Its own evidence refutes it:
  #952 carries no skip directive and never received a check, while #973 has a
  byte-identical title to #956 and received one 26 minutes after creation.
  `[skip ci]` is neither necessary nor sufficient. Codacy was not posting status
  checks at all on 2026-10-01/02 and has posted consistently since 2026-10-03,
  which matches Codacy's documented "Status checks" setting in the GitHub
  integration. The amend-and-force-push remedy is retracted; `codacy pull-request
  <n> --reanalyze` re-reports without rewriting history.
- `agents-docs/WORKFLOW.md` gains a *Waiting for CI* section recording the
  measured 8–26 minute latency of the required Codacy check and the procedure to
  follow while it is absent. Nothing in the repository previously said how long to
  wait, which is what led to a correct integration being misread as a broken one.

## [0.2.15] - 2026-10-04

### Fixed

- Eval fixtures now resolve. Eleven eval cases across four skills named a
  `files[]` path that was never committed — `src/routes/profile.ts`,
  `migrations/20260101_add_settings.sql`, `src/db.py`, `pyproject.toml` — so
  `run-evals.py` reported them as missing inputs and the catalogue showed 4 of
  54 skills failing. Each now points at a real fixture under `evals/files/`,
  following the agentskills.io convention that `files` names input fixtures
  relative to the skill root. Two cases naming a credential-shaped path
  (`pyproject.toml`, `.env.example`) are refused by `scripts/lib/paths.py`
  before the eval runs; those declare `"files": []` and describe the artefact in
  `prompt` instead. No denylist behaviour changed. (#972)
- `skill-creator`'s schema reference no longer teaches a dangling fixture. Its
  `evals.json` example used `"files": ["path/to/input/file.md"]`, a path that
  does not exist, so every skill authored from it inherited a failing eval. The
  example now uses `"files": []`, and the reference documents that fixtures live
  under `evals/files/` and must be committed. (#972)
- Eval suite reports 54/54 skills passing, 71 evals passing, 0 failing (was
  50/54 and 11 failing). (#972)
- Eval fixture content is scanner-safe. The new fixtures deliberately do not
  contain live vulnerable code: the SQL-injection fixture implements the safe
  form and documents the injectable one, the credential fixture uses
  unremarkable literals, and the migration stays portable SQL. A realistic
  provider key was tried first and reverted — GitHub push protection blocks the
  push outright, and live vulnerable fixtures would become a permanent security
  finding in every repository that inherits this template. (#972)
- Skill directories are no longer hidden from the eval and catalog generators by
  the sensitive-prefix denylist. `run-evals.py --skill secrets-management`
  reported the skill as "not found" although its `evals.json` existed, and
  `.agents/skills/README.md` published 53 of 54 skills. Only substring-prefix
  matching is dropped; exact credential names, hidden names, and key/certificate
  formats stay refused, and traversal is unaffected.
- `quality-gate` no longer runs behind a path filter. A plans-only or docs-only
  PR left it skipped, which ADR-040's fail-closed artifact recorded as
  `unknown`, so `CI Success` failed and merging such a PR turned `main` red. The
  now-unreferenced change-detection job is removed rather than left as
  decoration.
- Lesson records agree again across `LESSONS.md`, `lessons.jsonl` and
  `self-learning-rules.md` (46/46), with the ids that existed only in the
  runtime index given records of their own.
- Live agent configuration no longer routes to skills that ADR-038 deleted.
  `task-decomposition`, `triz-analysis`, `agent-coordination`, `testdata-builders`
  and `anti-ai-slop` were still named by Gemini commands, OpenCode agents and
  commands, Claude agents, and a self-contradictory `Not for` line in
  `testing-strategy` that shipped into six generated catalogs.

### Changed

- Documentation no longer claims this template runs behavioural evals.
  `AGENTS.md` listed `run-evals.py --skill <name>` as a "Mandatory monthly
  report"; `reports/` has never held a report, the script is in neither CI nor
  `quality_gate.sh`, and it invokes no model. Across 218 cases, none declares a
  `type`; the default branch reports prompt *length* rather than content, so a
  case with an empty `assertions` list still reports PASS, and roughly 200 skip
  with "No scripts directory found". `AGENTS.md` now points at
  `scripts/eval-skills.sh`, which is a real gate. The same correction applies to
  `skill-evaluator`'s `check_structure.py` docstring — which told every adopting
  repository that "behavioural eval execution lives in scripts/run-evals.py" —
  and to the `run-evals.py` row in `agents-docs/SCRIPTS.md`.
  `agents-docs/SKILL_EVAL_TIERS.md` already recorded Tier 3 paired trials as *Not
  implemented*; the surrounding claims now match it.
- `SKILL_EVAL_TIERS.md` no longer attributes `total_tokens` to
  `run-evals.py`. That field is a hardcoded `0` in `scripts/lib/eval_types.py`;
  real token accounting lives in `skill-creator/scripts/run_loop.py`.
- `scripts/update-agents-md.sh` is replaced by
  `scripts/check-agents-md-skills.sh`. The old script exited 1 on every
  invocation — its section-end probe was a `grep | cut | awk` pipeline under
  `set -euo pipefail` — and its only caller hid that behind `|| true`. Repairing
  the crash alone would have been worse: its output shape
  (`| Skill | Description | Category |`, with heuristic categories) does not
  match the hand-curated `Category | Skills` table it would have overwritten.
  The `AGENTS.md` table is now verified rather than generated; adopters who
  relied on regeneration should edit the table by hand.
- Template change records moved out of `CHANGELOG.md` and into this file.
  `CHANGELOG.md` is the consuming project's changelog and ships to every
  repository generated from this template; it was empty at 0.2.14 and had
  accumulated template-maintenance entries that do not belong to an adopter.

### Added

- `scripts/eval-skills.sh` verifies that every path in a non-empty
  `evals[].files` exists under the skill root. The agentskills.io convention is
  that `files` names real input fixtures, but nothing checked it, so a case could
  name a path that was never committed and the harness reported it as a missing
  input — indistinguishable from a real regression. Covered by
  `tests/eval-skills.bats`. (#972)
- Eval fixtures are excluded from Codacy analysis (`**/evals/files/**` in
  `.codacy.yml`), the same treatment `tests/**` already gets. They are eval input
  data rather than code the template ships or executes. Per-rule suppression in
  `sonar-project.properties` was tried first and measured not to reach Codacy's
  own engines. (#972)
- `scripts/check-skill-references.sh` with `scripts/lib/folded-skills.tsv`:
  fails when a live agent or skill surface names a folded skill, exempting lines
  that document the fold as history.
- `scripts/check-lessons-consistency.sh`: cross-checks the lesson catalog
  against both of its indexes and accepts the archive as a legitimate home for a
  superseded lesson.
- `tests/eval-skills.bats`: regression suite for the fixture-existence check.
- Both new checks, plus the `AGENTS.md` table check, run in `quality_gate.sh`.

### Removed

- `scripts/update-agents-md.sh` (see Changed). Use
  `./scripts/check-agents-md-skills.sh` to verify the table.

### Notes

- ADR-038 promised a changelog note for adopters who referenced the skill names
  it removed. The ten folded names and their successors are listed in
  `scripts/lib/folded-skills.tsv` and enforced by
  `scripts/check-skill-references.sh`; run that script to see the mapping for
  your own references.

## [0.2.14] - 2026-09-20

### Added

- feat(ci): flag same-jules-task sibling prs in guard (#874)
- docs(jules): restore true dates on bolt entries (#873)
- feat(ci): auto-close subset duplicate prs in guard (#871)
- feat: apply external optimizations to do-web-doc-resolver (#855)
- feat(ci): add duplicate pr guard workflow and detector (#845)
- docs(plans): record adr-034 ci status persistence redesign (#844)

### Fixed

- fix(security): block private key prefixes in path validation (#879)
- fix(ci): self-heal missing superseded-candidate label in duplicate guard (#869)
- fix(security): harden path validation for token, api_key, and env suffixes (#864)
- fix(security): harden path validation for service accounts and custom SSH keys (#854)
- fix(tests): reduce test complexity and fix markdown generator lint (#849)

### Changed

- ci: update ci status artifacts [skip ci] (#882)
- ci: update ci status artifacts [skip ci] (#881)
- chore(metrics): log 2026-09-13 pr triage session (#880)
- perf(scripts): eliminate sed subshells for string capitalization (#878)
- ci: update ci status artifacts [skip ci] (#876)
- chore(metrics): log 2026-09-12 guard hardening session (#875)
- ci: update ci status artifacts [skip ci] (#872)
- ci: update ci status artifacts [skip ci] (#870)
- ci: update ci status artifacts [skip ci] (#868)
- chore(metrics): log 2026-09-12 pr triage session (#867)
- ci: update ci status artifacts [skip ci] (#866)
- perf(skills): eliminate subshells in dynamic-catalog loop (#862)
- ci: update ci status artifacts [skip ci] (#865)
- ci: update ci status artifacts [skip ci] (#860)
- chore(metrics): log 2026-09-09 pr triage session (#859)
- ci: update ci status artifacts [skip ci] (#858)
- perf(tests): eliminate subshells in validate-skills test (#852)
- ci: update ci status artifacts [skip ci] (#857)
- ci: bump reviewdog/action-actionlint in the github-actions group (#853)
- ci: update ci status artifacts [skip ci] (#850)
- ci: update ci status artifacts [skip ci] (#848)
- chore(metrics): log 2026-09-06 pr triage and ci status session (#847)
- ci: update ci status artifacts [skip ci] (#846)

### Added

- feat(harness): add Agent Teams, Dynamic Workflows, and Worktrees guide (`AGENT_TEAMS_GUIDE.md`)
- feat(harness): add behavioral defaults reference doc (`BEHAVIORAL_DEFAULTS.md`)
- feat(harness): add observability section to HARNESS.md

### Changed

- refactor(harness): trim AGENTS.md from 200 to 155 lines; move detailed sections to agents-docs/
- docs(harness): add MCP Tool Search guidance to HARNESS.md and CONTEXT.md
- docs(harness): add parallel capabilities column to Supported AI Agents table
- docs(agent-coordination): add native capabilities vs. custom coordination comparison table
- fix(paths): harden path validation by protecting critical root files
- refactor(template): move `templates/` to `.template/` for cleaner root structure
- fix(portability): replace `realpath --relative-to` with portable function in setup-skills.sh
- fix(portability): add Bash 4+ guard for `declare -A` in lint_cache.sh with graceful fallback
- fix(portability): wrap `python3` calls in `command -v` guards in quality_gate.sh
- fix(portability): remove GNU `xargs -r` flag from loc_gate.sh, eval-skills.sh, discover-commands.sh, lint_cache.sh
- fix(portability): replace GNU `date -d` with portable date detection in archive-stale-plans.sh
- fix(hooks): remove install-hooks.sh (superseded by bootstrap.sh + .githooks/)
- fix(template): remove hardcoded org fallback in cleanup-ci-status-prs.sh
- fix(hooks): downgrade global hooks check from error to warning in validate-git-hooks.sh
- fix(ci): add skill existence condition to sync-turso-skill.yml workflow
- perf(ci): add concurrency groups to markdown-lint, yaml-lint, commitlint, gitleaks workflows
- fix(template): derive PROJECT_NAME from git in .envrc instead of hardcoding
- fix(template): read VERSION from file in agent-toolkit.sh instead of hardcoding

### Fixed

- fix(refs): replace broken task-decomposition/github-readme skill references with goap-agent/readme-best-practices
- docs(agents): regenerate AGENTS.md skills table from catalog (17 categories, 56 skills)
- fix(version): agent-toolkit.sh reads VERSION file instead of hardcoding
- feat(validate): extend link-check to top-level docs and agents-docs/
- fix(links): resolve broken relative links in agents-docs/MIGRATION.md and AGENTS_REGISTRY.md
- chore: gitignore eval workspaces; remove 354 committed eval artifacts
- docs: align AGENTS.md line-limit guidance to 200 in CONTRIBUTING.md
- docs: sync QUICKSTART bootstrap output with bootstrap.sh
- chore: fix .gitignore malformed pattern and dedupe entries
- chore: remove duplicate comment block in quality_gate.sh

## [0.2.13] - 2026-09-06

### Security

- fix(security): harden path validation for VPN configs, keychains, and DB histories (#834)
- fix(security): expand path validation sensitive pattern matching (netrc/npmrc variants) (#823)
- fix(security): expand path validation forbidden list for sensitive configs (#826)
- fix(security): harden path validation in skill readme generator (#832)
- fix(security): sanitize backslash-newline line continuations in command categorization (#798)
- fix(security): update codeql-action sha pin in security-scan workflow (#820)
- fix(security): remediate sonar new-code security findings (curl proto, npm/pip pinning) (#837)
- fix(security): pin python tool deps in setup-repo action (#838)

### Fixed

- fix(ci): unblock ci status artifact persistence loop (#839)
- fix(ci): scope ci status freshness check to the ci gate workflow (#841)
- fix(tests): rotate codeql sha pins in workflow versions test (#836)

### Changed

- perf: eliminate subshells and grep forks in scripts and tests (#800, #803, #811, #816, #830)
- ci: bump the github-actions group and markdownlint-cli (#804, #827)

### Added

- feat(turso-db): sync with latest Turso docs (v0.7.2) (#801)
- docs(dora): update monthly DORA performance report (#825)

## [0.2.12] - 2026-08-20

### Added

- docs(plans): record round 3 PR triage and ci status persistence fix (#794)
- feat(turso-db): sync with latest Turso docs (v0.7.2) (#765)
- feat: sync features and fixes from upstream repository (#753)
- docs(adr): add adr-031 for per-agent metrics architecture
- test(log-metric): add bats tests for per-agent metrics helper
- docs(dora): correct metrics.jsonl status and triz suggestions
- docs(dora): add july 2026 dora and agentic metrics report
- docs(dora): correct F+followup batch merged count to 12 and closed count to 4
- docs(repo): add automerge workflow quickstart (#744)
- docs: update GOAP state to reflect all tasks completed (#729)
- feat(do-wdr): add semantic cache query normalization (#727)
- test(do-wdr): add cascade error handling tests (#726)

### Fixed

- fix(ci): prevent false-green ci status artifacts (#796)
- fix(ci): disable footer-max-line-length for squash merge bodies (#784)
- fix(ci): register unit pytest marker in do-web-doc-resolver (#785)
- fix(ci): persist ci status via automerge PR when main push is blocked (#786)
- fix(security): block database credentials and legacy shell profiles in path validation (#775)
- fix(security): harden skill discovery path validation (#773)
- fix(security): harden path validation with credential patterns (#770)
- fix(security): prevent access to development vaults ide settings and shell configs (#768)
- fix(tests): make turso-db skill version assertion version-agnostic
- fix(ci): harden reusable template automation (#760)
- fix(security): harden forbidden paths and credential pattern validation (#762)
- fix(tests): update stale codeql-action SHA pin in workflow versions test (#766)
- fix(ci): repair monthly DORA report workflow output path
- fix(security): harden eval paths and align workflow tests (#758)
- fix(tests): resolve 3 pre-existing test failures
- fix(workflows): repair YAML indentation + fatal disable on refusal (#746)
- fix(workflows): grant contents: write to auto-merge-non-deps workflow (#745)
- fix(do-wdr): deduplicate _l1_clear helper after squash-merge collision (#741)
- fix(security): harden path validation with credential patterns and cloud directories (#733)
- fix: markdownlint issues in GOAP_STATE.md (#728)
- fix(do-wdr): improve error handling and type safety (#725)
- fix(security): align async and sync ssrf protection by blocking unspecified ipv6

### Changed

- perf: replace dirname subshell in setup-skills loop (#792)
- ci: bump dtolnay/rust-toolchain (#780)
- ci: bump the github-actions group with 6 updates (#779)
- perf: replace find subshells with bash globbing in doctor.sh (#782)
- perf: eliminate find subshell in skills reference generation (#777)
- perf: eliminate grep and cut subshells in loc_gate.sh (#761)
- ci: bump actions/stale from 10.4.0 to 11.0.0 (#764)
- ci: bump the github-actions group with 5 updates (#763)
- perf(scripts): eliminate text-matching process forks in bash loop (#756)
- perf: eliminate subshells in metrics validation loops (#755)
- ci: bump <https://github.com/igorshubovych/markdownlint-cli> (#757)
- chore(metrics): log session wrap-up entry to per-agent metrics file
- refactor(metrics): replace single metrics file with per-agent files
- ci(CODEOWNERS): refine patterns + add /jules/ gate (#752)
- ci(CODEOWNERS): gate workflows + ADR + auto-merge docs (#751)
- perf(analyze-codebase): single-pass grep in check_todo_density (#750)
- ci(workflows): add yaml-validate guard for F8-class regressions (#749)
- ci(workflows): refine automerge to refuse on human review threads (#743)
- ci(workflows): opt-in label-gated auto-merge for non-Dependabot PRs (#742)
- perf: eliminate subshell in update-agents-md.sh (#731)
- ci: bump actions/labeler from 6.2.0 to 7.0.0 (#736)
- ci: bump the github-actions group with 6 updates (#735)
- perf: eliminate grep process forks in adr compliance check

## [0.2.11] - 2026-07-20

### Added

- feat(do-web-doc-resolver): backport synthesis and quality scoring (#700)
- feat: upgrade do-web-doc-resolver to asynchronous architecture (#685)
- feat: implement open GitHub issues #668, #669, #670 (#673)
- feat(skills): add metadata blocks and Codacy trigger rules
- feat(skills): enrich Codacy integration across existing skills
- feat: Add Context-Aware Voice & Context Profiles for Agent Writing (#662)
- feat(skills): add avoid-ai-writing skill (#641)
- feat(turso-db): sync with latest Turso docs (v0.6.1) (#657)
- feat(turso-db): sync with latest Turso docs (v0.6.1) (#621)
- feat(cli): add agent-toolkit unified CLI interface
- feat(evals): complete Month 4 evals
- feat(evals): complete Month 3 evals
- feat(diagram): modernize architecture SVG with 2026 design
- feat(evals): complete Month 2 evals
- feat(evals): complete Month 1 evals with correct workspace structure
- feat(skills): add eval results, trigger tests, and scoped linting
- feat(skills): add negative triggers to all 46 remaining skills
- feat(skills): optimize descriptions with pushy language and trigger tests
- feat(skills): optimize all skills based on agentskills.io best practices (#604)
- feat(dx): add general-purpose dev experience improvements (#603)
- feat(dx): add general-purpose dev experience improvements
- feat(do-web-doc-resolver): add 2026 LLM-Readable-Doc standards (#592)
- feat(template): adopt P0 action-pin lifecycle, handoff schema, CI-debugging ADRs
- feat(skills): add template-version-management skill
- feat(turso-db): sync with latest Turso docs (v0.6.1)
- feat: add agent eval and policy templates inspired by MiMo-Code
- feat(skills): enforce skill authoring workflow across template codebase (#554)
- feat(ci): add ci status freshness check (#523)
- feat(convention): implement layered PR title guard rails (#511)
- feat(turso-db): sync with latest Turso docs (v0.6.1) (#516)
- feat: Add SessionStart hook for agent context injection (#509)
- feat: Adapt opencode-processing-skills concepts into agent structure (#506)
- feat(scripts): add bootstrap.sh and doctor.sh entry points (#498)
- feat(ci): add Codacy CI workflow, findings triage report, and update DORA metrics
- feat: port external resolver improvements (#481)
- feat(turso-db): sync with latest Turso docs (v0.6.1) (#419)
- feat(turso-db): sync with latest Turso docs (v0.6.1) and fix SonarCloud issues
- feat: add static analysis / linter agent skill (#392)
- feat: fix auto-regeneration CI workflow, add May 2026 DORA report
- feat: add llms.txt support, sync SKILL.md versions, prevent merge conflicts
- Add llms.txt and llms-full.txt with generation script
- feat: add llms.txt and llms-full.txt with generation script
- feat: add mandatory agentic metrics reporting protocol with enhanced schema (#394)
- feat(quality): add core agent skills with automation and compliance tests
- feat(quality): add DORA automation and fix markdown linting
- feat(quality): add DORA automation and enhance core skill compliance
- feat(quality): add core agent skills and compliance tests
- feat(quality): add core agent skills for anti-slop, creation, evaluation, and dora reporting
- Add GitHub Actions workflow for quality gate
- feat: add ci-status.json and ci-summary.md as ci state artifacts
- feat: add ci status artifacts to change workflow
- feat: add ci-status.json and ci-summary.md as CI state artifacts

### Fixed

- fix(security): harden forbidden paths with pattern SSH blocking (#704)
- fix(security): fix dynamic ssh blocking and test failures (#706)
- fix(security): harden command categorization and path validation
- fix(template): implement improvement recommendations (ADR-030) (#702)
- fix(security): harden forbidden paths validation (#701)
- fix(security): harden command categorization against environment variable injection (#698)
- fix(security): block unspecified ipv6 address in ssrf protection
- fix(security): implement case-insensitive forbidden path validation (#689)
- fix(ci): add firecrawl-py to test dependencies
- fix(ci): add missing requests dependency for test_ssrf_repro.py
- fix(ci): replace hashFiles job-level if with step-level file check
- fix(template): improve portability and restructure templates folder
- fix: resolve pre-existing issues — missing visual_resolver stub and 6 oversized SKILL.md files
- fix(tests): create .templates/ dir in test setup for CHANGELOG-TEMPLATE.md
- fix(deps): add pytest to requirements.txt for CI test execution
- fix(security): harden command categorization and path validation (#687)
- fix(security): harden command keywords and forbidden paths (#683)
- fix(security): prevent command masking bypass in categorization (#678)
- fix: implement codebase improvement plan — 10 findings resolved (#680)
- fix(security): prevent path validation bypass for nested forbidden paths (#677)
- fix(security): harden forbidden paths and command categorization (#675)
- fix(ci): fix bash regex CR/LF bug in validate-skills.sh; add missing evals.json for agentic-abstention
- fix(security): harden forbidden paths and command categorization (#665)
- fix(security): expand restricted command and path coverage (#659)
- fix: harden command categorization regex and expand keyword coverage (#654)
- fix(security): harden command categorization and reduce false positives (#629)
- fix(security): harden command categorization and path validation (#624)
- fix(ci): add ignore patterns for bot-generated merge commits
- fix(security): harden command categorization and path validation (#615)
- fix(tests): exclude eval workspaces from SKILL.md check, update auto-merge flag
- fix(lint): resolve markdown lint failures in CI
- fix(ci): resolve pre-existing issues and document unfixable CI staleness
- fix(ci): filter eval workspace dirs from skill validation (#611)
- fix(ci): use --auto instead of --admin for bot PR auto-merge (#612)
- fix(evals): cleanup workspaces and add Codacy config
- fix(evals): move skills-evaluation to .agents/skills/
- fix(evals): move workspaces to .agents/skills/ and update docs
- fix(evals): restructure workspaces to match skill-evaluator spec
- fix(security): harden command categorization against multi-line obfuscation (#607)
- fix(skills): add Use when phrasing to 5 remaining skills
- fix(tests): rewrite workflow tests to match current ci.yml
- fix(ci): fix markdown lint and shellcheck warnings
- fix(ci): remove local codacy workflow, adopt path-filter + ci-success aggregator (#601)
- fix(security): harden path validation in run-evals.py (#600)
- fix(tests): align workflow logic tests with skip ci requirement
- fix(ci): harden status update automerge logic
- fix(template): pin LC_ALL=C for deterministic skills sort
- fix(commitlint): disable body-max-line-length rule (#584)
- fix(ci): drop unused Dependabot ecosystems (docker, terraform)
- fix(security): harden command categorization and expand dangerous keywords [skip ci]
- fix(ci): remove invalid `workflows: write` permission
- fix(ci): restrict metrics auto-merge to safe files only
- fix(ci): grant workflows:write to metrics-conflict-resolver
- fix(ci): make Codacy upload optional when no project token
- fix(ci): exclude skill symlink dirs from Codacy analysis
- fix(ci): add --force-file-permissions to Codacy analyze
- fix(ci): skip Codacy uncommitted-files check + ignore test artifacts
- fix(ci): replace Codacy composite action with direct Docker invocation
- fix(docs): make README the sole template-version badge
- fix(example): add .gitignore to monorepo-bun-turbo example
- fix(pr-565): restore regressions, fix SonarCloud, improve AGENTS.md structure
- fix(security): harden utility scripts against option injection
- fix(security): harden command categorization against path prefixes (#559)
- fix(ci): yaml lint fixes for release-drafter
- fix(ci): fix release-drafter - correct action SHA and use PR for changelog
- fix(security): harden glob-to-regex conversion in matches_pattern (#546)
- fix(ci): allow required checks to run on auto-generated PRs (#541)
- fix(security): add eval and exec to dangerous keywords (#536)
- fix(metrics): prevent merge conflicts on metrics.jsonl (#533)
- fix(scripts): add portable skill symlink paths (#527)
- fix(workflows): validate final eof script blocks (#528)
- fix(docs): keep dry-run generation non-mutating (#524)
- fix(ci): use gh pr view to get PR number after gh pr create
- fix(ci): disable commitlint body-max-length and enforce at PR level (#519)
- fix(security): harden scripts against injection (#505)
- fix(repo): resolve conflicts, fix gemini config, and remove redundant command (#508)
- fix(ci): enforce conventional commits for all contributors including bots (#507)
- fix(security): resolve 9 SonarCloud security hotspots (#489)
- fix(ci): pin setup-go action to commit SHA in codacy.yml (#490)
- fix(security): resolve remaining Codacy triage findings
- fix(security): update vulnerable deps, fix shell=True Popen, add SonarPython exclusion
- fix(ci): skip update-ci-status job on Dependabot PRs to prevent auto-merge block
- fix(ci): update codeql-action version comments from v4.35 to v4.36
- fix(test): make quality_gate commitlint check conditional and fix drift test MD022
- fix(ci): exclude auto-merge check from self-detection using name filter
- fix(ci): accept cancelled checks in auto-merge and add yamllint convention to AGENTS.md
- fix(ci): resolve yamllint line-length violation and improve test precision
- fix(ci): ensure ci-status label exists before PR creation
- fix(ci): prevent duplicate CI status PRs with concurrency guard, stale exemption, and author fix
- fix(ci): use PR author login for Dependabot auto-merge guard
- fix: fix commitlint CI scoping and remaining SonarCloud issues (15+ code smells)
- fix: address SonarCloud issues across 9 files (30+ code smells)
- fix: resolve CI status PR clutter and enhance cleanup script (#451)
- fix: address remaining SonarCloud issues across 9 files (40+ code smells)
- fix: address SonarCloud issues in validate-links.sh, swarm-worktree, and run-evals.py
- fix: address SonarCloud code smells across 12 shell scripts
- fix: address SonarCloud issues in Python and shell config files
- fix: address SonarCloud code smells in non-skill shell scripts
- fix: address remaining SonarCloud code smells across 9 shell scripts
- fix(security): harden utility scripts against option injection and fix CI regressions
- fix(ci): prevent merge conflicts from duplicate ci-status update PRs (#411)
- fix: resolve remaining CI failures in quality gate and workflows
- fix: use locale-independent sort in generate-llms-txt.sh to prevent CI drift
- fix: resolve markdownlint md012 and relax commitlint subject-case
- fix(ci): add setup-skills step to quality gate and test workflows
- fix(workflow): remove nonexistent automated label from pr create
- fix(quality-gate): warn instead of fail when gitignored llms files are missing on main
- fix: add files filter to generate-llms-txt pre-commit hook
- fix: handle multi-line YAML descriptions in generate-llms-txt.sh
- fix: add cleanup trap and error checking to quality_gate.sh
- fix: add cleanup trap and error checking in quality_gate.sh
- fix: resolve merge conflict - merge PR #394 changes with PR #393 changes
- fix: resolve merge conflict - merge main changes with PR changes
- fix: resolve merge conflict with PR #394 - include both Post-Task Protocol and llms.txt

### Changed

- perf(analysis): use native bash arrays in orphan cache detection (#705)
- Bolt: Optimize find existence checks in quality gate (#707)
- cleanup
- perf: eliminate jq subshells in verify-commands.sh loops (#695)
- test(security): add regression tests for unspecified ipv6 ssrf
- ci: bump the github-actions group with 2 updates (#697)
- perf: eliminate wc -l subprocesses in bash loop contexts (#690)
- chore: move CHANGELOG-TEMPLATE.md to .templates/ and update all references
- chore: remove project-specific unfixable-tests.md from template plans/
- chore: add .gitignore rules to prevent temp files in repo root
- chore: remove stray pr_body.txt temp file from repo root
- perf: eliminate grep process forks in bash loop (#688)
- ci: bump dtolnay/rust-toolchain (#682)
- ci: bump dorny/paths-filter in the github-actions group (#681)
- perf: eliminate subshells in docs-sync.sh while read loop (#679)
- chore: Update metrics, learnings, lessons, workflow, and GOAP state
- docs(agents): restructure AGENTS.md — split out teams-guide and behavioral-defaults; enrich docs with MCP Tool Search and observability
- chore: resolve merge conflicts with main
- perf: eliminate grep process forks in codebase analysis (#671)
- I have improved the scripts' performance by replacing external pattern-matching subshells with native Bash string matching. (#666)
- ci: bump <https://github.com/igorshubovych/markdownlint-cli> (#667)
- ci: regenerate llms.txt and llms-full.txt [skip ci]
- perf: eliminate grep process fork in test-workflow-validation.sh (#655)
- perf: eliminate awk and grep subshells in validate-skills.sh (#660)
- ci: bump the github-actions group with 3 updates (#656)
- 🛡️ Sentinel: harden path validation by protecting critical root files (#632)
- Bolt: optimize heading detection in validate-skills.sh (#633)
- Bolt: [eliminate subshells in metrics.jsonl validation] (#631)
- 🛡️ Sentinel: [MEDIUM] Harden command categorization regex (#630)
- perf(quality-gate): replace python subshells with batched jq (#628)
- 🛡️ Sentinel: [security improvement] Harden command categorization and forbidden paths (#626)
- I've made some performance improvements to eliminate subshells in the `validate-skills.sh` loop. (#627)
- Bolt: perf: eliminate subshells in validate-skills loop (#625)
- 🛡️ Sentinel: [MEDIUM] Harden command categorization (#622)
- perf(scripts): eliminate subshells and optimize json parsing (#623)
- ci: bump dtolnay/rust-toolchain (#620)
- ci: bump actions/checkout from 4.2.2 to 7.0.0 (#618)
- ci: bump peter-evans/create-pull-request from 6.1.0 to 8.1.1 (#617)
- ci: bump dorny/paths-filter from 3.0.3 to 4.0.1 (#619)
- ci: bump release-drafter/release-drafter in the github-actions group (#616)
- 🛡️ Sentinel: harden sha-pin-actions.sh against option injection (#614)
- chore: bump version to 0.2.11 and generate changelog (#613)
- refactor(skills): remove duplicate scripts, consolidate redundant skills, clean dangling symlinks
- ci: regenerate llms.txt and llms-full.txt (#609)
- I've made a performance improvement by eliminating unnecessary parsing of search results when counting lines. (#606)
- docs(plans): update eval schedule with Month 1 results and session summary
- docs(plans): add monthly skill evaluation schedule
- I’ve hardened the command categorization and added support for versioned interpreters to improve security. (#597)
- refactor(skills): merge redundancies, enhance skill-creator/evaluator, fix 60 lint errors
- perf(scripts): replace basename subshell with native bash expansion (#590)
- 🛡️ Sentinel: [HIGH] Harden command categorization and expand keyword lists (#589)
- chore(template): auto-generate skills-ref, expand analyzer, relocate orphans, document scaffolds
- chore(metrics): log pre-existing-failure audit round 2
- chore(metrics): log final merge-all-validate cycle
- perf: eliminate subshells in bash scripts [skip ci]
- chore(metrics): log GOAP+swarm pre-existing-failure remediation
- style(ci): trim log line to fit yamllint 120-char limit
- docs(agents): add Always-Fix Pre-Existing Issues rule + playbook
- chore(taste): record template-repo conventions learned this session
- chore(git): remove .commandcode and .mimocode from gitignore
- chore(lint): exclude .commandcode/ from markdownlint
- chore(metrics): log template-version-management skill creation
- chore(metrics): log swarm improvements and propagate-version bug discovery
- ci: bump turbo (#571)
- changelog
- ci: bump release-drafter/release-drafter (#569)
- ci: bump actions/checkout (#568)
- perf: use bash parameter expansion in command categorizer
- chore: add metrics entry for PR #558 cleanup
- chore(template): unify constants, fix dead docs, upgrade actions, clean artifacts
- perf(scripts): replace cut pipeline with native parameter expansion (#555)
- docs(template): add CommandCode to agent compatibility and config
- Bolt: [bash loop optimizations] (#547)
- ci: split ci-and-labels into focused workflows, add schema validation and release-drafter (#544)
- chore(repo): remove duplicate SECURITY.md and rename ruleset file (#542)
- chore(skills): split codacy skill into analysis-cli and cloud-cli (#539)
- Bolt: optimize audit log rotation and line counting (#538)
- perf: optimize bash string manipulation and loops in library scripts (#532)
- chore(scripts): normalize bash shebangs (#525)
- 🛡️ Sentinel: [HIGH] Harden command categorization against obfuscation (#521)
- docs(agents): add LESSON-034 for gh pr create --json limitation
- test(ci): add BATS tests for update-llms-txt workflow auto-merge
- docs(agents): update commit body-max-length reference to reflect disabled state
- docs(plans): add ADR-010 for automated PR auto-merge pattern
- docs(agents): add LESSON-031/032/033 for CI and PR management learnings
- 🛡️ Sentinel: harden utility scripts against injection and traversal (#517)
- ci: bump the github-actions group across 1 directory with 2 updates (#513)
- ci: bump actions/checkout from 4.2.2 to 6.0.3 (#514)
- ci: bump actions/setup-go from 5.0.0 to 6.4.0 (#515)
- chore(plans): update GOAP_STATE with completed mission summary
- chore(docs): normalize setup docs to bootstrap.sh + doctor.sh (#504)
- Remove 'Available Skills' section from README
- docs(readme): rewrite hero and add why/compatibility/architecture/adoption sections
- 🛡️ Sentinel: [MEDIUM] Fix option injection in utility scripts (#501)
- Remove Codacy badge from README
- perf: batch lint invocations in quality_gate.sh (#485)
- 🛡️ Sentinel: [MEDIUM] Harden command categorization (#484)
- perf: eliminate find subshell in generate-available-skills.sh (#480)
- docs: fix remaining 118->117 count inconsistencies in Codacy triage report
- docs: fix MD034 bare URL and update Codacy finding counts to 151
- docs: document SonarPython S101 suppression limitation in Codacy
- docs: fix MD031 blank line before code fence in LESSON-028
- docs: fix MD031 markdownlint violations in LESSON-028 code blocks
- 🛡️ Sentinel: [MEDIUM] Harden Bash scripts against octal interpretation (#479)
- docs: split LESSON-024 Related Discoveries into standalone LESSON-025/026/027
- docs: update June 2026 DORA report, append session metrics, document act status
- docs: add LESSON-024 documenting session discoveries from GOAP followups
- test: add ADR compliance regression tests to quality gate drift suite
- docs: update GOAP_STATE.md with ADR-007 registration status
- docs: fix MD022 markdownlint, register ADR-007, update GOAP_STATE.md
- docs: fix LESSON-023 reference in ADR-007 to use relative path
- docs: add ADR-007 for Dependabot auto-merge ruleset requirements and negative regression tests
- docs: add LESSON-023 documenting Dependabot auto-merge GraphQL rewrite
- refactor(ci): replace manual Dependabot auto-merge with GraphQL-based native merge
- refactor(ci): remove dead getCombinedStatusForRef call from auto-merge workflow
- docs: fix MD031 markdownlint error in AGENTS.md yamllint convention section
- test: update CodeQL SHA in workflow version tests to match merged Dependabot
- test: add auto-merge workflow validation tests and fix Dependabot pre-commit label
- ci: bump the github-actions group across 1 directory with 2 updates (#458)
- ci: add commitlint config validation to quality gate and fix 14 yamllint truthy warnings
- ci: bump <https://github.com/shellcheck-py/shellcheck-py> (#456)
- test: refactor commitlint checks for stricter key-value matching and add dependabot exemption test
- ci: add dependabot commitlint exemption, LESSON-022, and workflow tests
- ci: add scheduled cleanup workflow, ci-status label, and duplicate-cleanup tests
- docs: add LESSON-020 and LESSON-021 from dependabot auto-merge fix session
- docs: update DORA report for June 2026 with actual metrics
- chore: update agent metrics for issue #475 fix
- chore(ci): update ci-status.json to passing after successful CI run
- 🛡️ Sentinel: harden shell scripts against injection and expansion (#466)
- chore: migrate from .markdownlintrc to .markdownlint-cli2.jsonc format (#452)
- docs: update agent metrics for SonarCloud fixes session (#448)
- refactor: reduce cognitive complexity in Python test and validator files
- docs: update agent metrics for PR #414
- perf(wasm): batch stat calls to eliminate loop subshells in wasm_size_gate.sh
- docs: add LESSON-018/019, fix pre-commit config, init DORA report for June 2026
- ci: regenerate llms.txt and llms-full.txt (#397)u
- docs: add LESSON-017 - CI symlink dependency for validate-skills
- test: add quality gate drift test for missing gitignored llms files on main
- ci: add regenerated llms.txt and llms-full.txt
- ci(workflow): add workflow_dispatch trigger to update llms context files
- refactor: remove space-collapse gsub from skill-index awk for consistency
- test: fix 4 pre-existing test failures in quality gate, loc_gate, and generate-llms-txt
- chore: merge AGENTS.md with llms.txt reference
- test: simple content
- test: verify update mechanism
- Bolt: [performance improvement] (#391)
- 🛡️ Sentinel: [security improvement] Harden WASM size gate against injection (#390)
- Replace empty GEMINI.md and QWEN.md stubs with agent guidance (#389)
- Remove npm cache from Node.js setup in workflow
- 🛡️ Sentinel: [security improvement] Harden utility scripts against injection (#379)
- Bolt: [performance improvement] (#378)

## [0.2.10] - 2026-05-29

### Added

- feat(quality): add codacy static analysis skill (#376)

## [0.2.9] - 2026-05-19

### Added

- feat(turso-db): sync with latest Turso docs (v0.6.0) (#338)
- feat(do-web-doc-resolver): integrate optimizations and bugfixes from reference repository (#329)
- feat: adopt template practices from do-web-doc-resolver (#320)
- feat: add jules-delegator skill for task delegation (#304)
- feat: add .claude-plugin/ manifest for Claude Code marketplace (#300)
- feat(docs): centralize reference checklists in agents-docs/ (#299)

### Fixed

- fix: harden shell scripts against option injection (#339)
- fix(security): harden utility scripts and address review feedback
- fix(security): harden utility scripts and fix bash compatibility
- fix(security): harden utility scripts against injection
- fix: harden utility scripts against structural and option injection
- fix: harden shell scripts against injection and improve portability
- 🔒 [security fix] Unsafe command execution via tesseract and docling (#317)
- fix(security): harden scripts against injection and improve portability
- fix(security): harden scripts against injection
- fix(security): address PR feedback on ai-commit.sh and sentinel.md
- fix(security): prevent structural and option injection in ai-commit.sh
- fix: explicitly add missing 0.2.7 entry to .templates/CHANGELOG-TEMPLATE.md
- fix: resolve jules-delegator CI issues and harden doc scripts
- fix: resolve jules-delegator CI issues and harden doc scripts
- fix(security): prevent message injection in ai-commit.sh (#307)
- 🛡️ Sentinel: Fix option injection in utility scripts (#290)
- fix: address further PR feedback for patch version bump script
- fix: address PR feedback for patch version bump script

### Changed

- Fix badge link for template version in README
- Update README.md
- Remove template version badge
- Update version from 0.2.8 to 0.0.0
- Add Changelog link to Quick Links section
- CodeRabbit Generated Unit Tests: Add unit tests (#344)
- ci: bump the github-actions group with 2 updates (#342)
- 🛡️ Sentinel: [security improvement] harden scripts against structural and option injection (#343)
- sync orchestration and management tools from do-gist-hub (#340)
- 🛡️ Sentinel: [security improvement] (#341)
- Enhance sync-turso-skill workflow with error handling
- 🛡️ Sentinel: [security improvement] Harden swarm-worktree-web-research script (#337)
- perf: optimize command invalidation by pre-parsing JSON (#336)
- chore: remove .gemini/skills symlinks (#335)
- Hi, Jules here! I've optimized the performance by eliminating subshells in the `generate-available-skills.sh` loop.
- chore: [Jules Audit] 2026-05-14 — no actionable findings\n\nIncludes a test patch to stabilize do-web-doc-resolver tests.
- perf: remove subshells in quality gate linting loops
- perf: eliminate subshells in validate-config.sh loop
- Bolt: Eliminate redundant process forks and subshells (#325)
- ci: bump the github-actions group with 2 updates (#323)
- 🛡️ Sentinel: [security improvement] (#324)
- ⚡ Bolt: eliminate jq subshells in verify-commands loop (#322)
- 🛡️ Sentinel: [security improvement] Harden research engine score comparison (#321)
- test: improve content quality scoring tests and observability (#319)
- refactor: cleanup imports and fix accessibility
- refactor(tests): remove unused MagicMock and pytest imports
- 🧹 remove unused MagicMock and pytest imports in tests/test_run_evals.py
- 🧪 Improve content quality scoring tests and observability
- perf: optimize form label accessibility check
- perf: eliminate subshells and bash loop in validate_skill_file
- perf: eliminate subshells and bash loop in validate_skill_file
- perf: address review comments in update-agents-md.sh
- perf: replace bash loop with batched awk in update-agents-md.sh
- refactor(agents): replace spec-driven dev with GOAP/ADR
- refactor(agents): replace spec-driven dev with GOAP/ADR
- refactor(agents): replace spec-driven development with GOAP and ADRs
- ci: update github actions to node 24
- ci: update github actions to support node.js 24 and eliminate deprecation warnings
- refactor(gemini): use direct .agents/skills/ instead of symlinks (#305)
- Migrate Gemini commands to TOML format (#298)
- Add anti-rationalization tables to SKILL.md template (#297)
- ⚡ Bolt: Optimize eval-skills.sh validation via single-pass AWK (#289)
- chore: update script to use semantic commit formatting without emojis

## [0.2.8] - 2026-05-07

### Added

- feat(template): add language-agnostic AI agent contracts from self-learning memory (#282)
- feat: add automatic patch version bump script
- feat: update script to use semantic commit formatting without emojis

### Fixed

- fix(security): validate VERSION format in propagate-version.sh (#280)

### Changed

- Backport mature skills from do-web-doc-resolver (#283)
- Bolt: implement timestamp-based fast-path for lint cache (#276)
- Bolt: optimize setup-skills.sh performance (#285)
- Sentinel: [HIGH] Harden verify-commands against shell injection (#284)
- Update init_skill.py with functional template logic (#287)
- chore: revert previous bad bump to 0.2.8
- ci: bump github/codeql-action in the github-actions group (#277)
- perf(synthesis): optimize pairwise similarity in conflict check (#268)
- perf(synthesis): optimize pairwise similarity in conflict check (#278)
- perf: optimize link validation via batched awk processing (#279)

## [0.2.7] - 2026-04-29

### Added

- feat(testing): add language-agnostic contract testing layer
- feat(security): add Gitleaks for secret scanning and pre-commit hooks
- feat(security): add explicit agent permission boundaries
- Create gh-jules-setup.sh

### Fixed

- fix(security): prevent path traversal in evaluation framework
- fix(quality-gate): remove duplicate headers and handle Windows symlinks
- fix(security): implement fail-closed policy for SSRF DNS resolution
- fix(security): prevent command injection in docling and ocr providers
- fix(security): harden gh-labels-creator against argument injection

### Changed

- refactor(agents-md): prioritize instructions to overcome compliance ceiling
- perf(scripts): optimize command discovery with awk and batched jq
- perf(scripts): optimize validate-links.sh with single-pass awk
- ci: bump actions and commitlint-github-action

## [0.2.6] - 2026-04-26

### Added

- Synchronized `turso-db` skill with latest Turso docs (v0.5.3).
- Switched to custom GraphQL script for resolving bot threads in CI.

### Fixed

- Used verified actions/checkout SHA that resolves correctly in CI.

### Changed

- Optimized GitHub Action workflow validation script (`scripts/validate-workflows.sh`) to run significantly faster.
- Upgraded GitHub Actions dependencies to resolve Node.js 20 deprecation warnings.
- Hardened and optimized GitHub Actions workflows.

## [0.2.5] - 2026-05-14

### Added

- New High-Impact Skills:
  - `accessibility-auditor`: WCAG 2.2 compliance checking and accessibility audits.
  - `cicd-pipeline`: CI/CD pipeline design for GitHub Actions, GitLab, and Forgejo.
  - `code-review-assistant`: Automated PR analysis and quality checks.
  - `database-devops`: Database design, migrations, and safety patterns.
  - `migration-refactoring`: Automated framework migrations (React, Flask, etc.).
  - `testing-strategy`: Comprehensive testing patterns and strategies.
- `git-github-workflow` command: A full atomic git workflow with CI verification and automatic rollback.
- Enhanced `PULL_REQUEST_TEMPLATE.md` with comprehensive quality checklists and impact assessment.

### Fixed

- `docs-hook` skill: Added missing `docs-sync.sh` script and standardized evaluation format.

### Changed

- Improved skill-rules configuration and standardized metadata.
- Cleanup of temporary test artifacts and validation files from the repository.

## [0.2.4] - 2026-05-10

### Changed

- Internal version bump and dependency updates.

## [0.2.3] - 2026-04-20

### Changed

- Internal version bump and minor documentation fixes.

## [0.2.2] - 2026-04-06

### Fixed

- Corrected `csm` CLI flag from `--output` to `--output-format` in memory-context skill
- Added missing `version` and `template_version` fields to memory-context SKILL.md

## [0.2.1] - 2026-04-03

### Changed

- Bumped version to 0.2.1 across all files

## [0.2.0] - 2026-03-15

### Fixed

- GitHub Actions workflows using non-existent action versions (checkout@v5, setup-python@v6)
- yaml-lint.yml using unstable actionlint version tag
- ci-and-labels.yml using deprecated actions-rust-lang action
- gh-labels-creator.sh interactive prompt blocking CI execution
- Inconsistent branch references between workflow files
- Documentation inconsistencies across multiple files

### Changed

- Standardized action versions to stable releases (checkout@v4, setup-python@v5)
- Replaced deprecated rust-toolchain action with dtolnay/rust-toolchain@stable
- Added --ci flag support to gh-labels-creator.sh for non-interactive CI runs
- Updated README.md version badge to 0.2.0
- Updated all documentation to reference Qwen Code support
- Improved CONTRIBUTING.md with comprehensive guide
- Cleaned up AGENTS_REGISTRY.md formatting

### Added

- develop branch support in ci-and-labels.yml workflow
- .qwen/skills/ symlinks for Qwen Code support
- .github/dependabot.yml with 2026 best practices:
  - GitHub Actions weekly updates (grouped)
  - Docker weekly updates (exclude pre-releases)
  - Terraform monthly updates (grouped providers)
  - Docker Compose and pre-commit monthly updates
- Dependabot security updates auto-merge support
- OpenCode agent format documentation in SUB-AGENTS.md
- Supported AI Agents table in HARNESS.md

## [0.1.0] - 2026-03-14

### Added

- Initial template release
- Core skills (9 initial skills)
- Scripts for setup, validation, and quality gates
- Comprehensive documentation in `AGENTS.md` and `agents-docs/`

[Unreleased]: https://github.com/your-org/your-project/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/your-org/your-project/releases/tag/v0.1.0
