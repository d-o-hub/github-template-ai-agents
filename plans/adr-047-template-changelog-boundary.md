# ADR-047: Root CHANGELOG.md Is a Consumer Placeholder

## Status

Accepted (2026-12-07)

## Context

`CHANGELOG.md` at the repository root is intentionally a short placeholder for
adopting products. The template's own release history lives in
`.template/CHANGELOG-TEMPLATE.md`; `AGENTS.md`, `README.md`, `CONTRIBUTING.md`,
and ADR-043 already describe that boundary.

`release-drafter.yml` still had an `update-changelog` job that ran
`conventional-changelog -p angular -i CHANGELOG.md -s`, force-pushed
`docs/update-changelog`, and then tried to squash-merge the result. On
2026-12-06 (run `47666008504`) it rewrote the placeholder into a 566-line
consumer changelog on an orphan branch. The merge did not run only because an
empty `gh pr list` result was treated as an existing PR number; fixing that bug
alone would have published the wrong file. The job was gated by
`MAINTAINER_AUTOMATION`, which is deliberately true for this template
repository, so the defect was live.

## Decision

1. Remove `update-changelog` from `release-drafter.yml`. The remaining
   `draft-release` job may draft GitHub Releases (still gated by
   `MAINTAINER_AUTOMATION`) but must not write the root changelog.
2. Template-only changelog edits go to `.template/CHANGELOG-TEMPLATE.md`. Root
   `CHANGELOG.md` stays the consumer placeholder and is not edited by template
   maintenance.
3. Add `tests/test-template-changelog-boundary.bats` to fail if a workflow
   generates, stages, or merges root `CHANGELOG.md`, or if release-drafter
   regains an `update-changelog` job.
4. Keep `propagate-version.sh` and `bump_patch_version.sh` as consumer
   utilities (ADR-043); do not add template-only guards to them. In this
   repository, do not run the bump script for template releases: edit
   `.template/CHANGELOG-TEMPLATE.md` directly.

## Consequences

- Template maintenance cannot publish generated release notes as the adopter's
  product changelog.
- Automated changelog PRs stop, so there is no `docs/update-changelog` branch
  on the normal path.
- GitHub Releases can still be drafted from labels, but the canonical template
  history remains the template changelog.
- Adopters keep a clean, editable changelog starting point.
- A PR that changes `CHANGELOG.md` is a signal to review the template/adopter
  boundary rather than a routine template update.

## Validation

- `bats tests/test-template-changelog-boundary.bats`
- `./scripts/quality_gate.sh`
- `gh pr list --head docs/update-changelog` must show no open PR.
