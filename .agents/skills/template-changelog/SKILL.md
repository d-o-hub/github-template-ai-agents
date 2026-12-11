---
name: template-changelog
description: >-
  Maintain this template's own release history in
  `.template/CHANGELOG-TEMPLATE.md`. Use when recording a change to the template
  itself, updating the unreleased section, cutting a template patch/minor/major
  release, or deciding where a changelog entry belongs — even if the user just
  says "update the changelog", "add a release entry", or "cut a template
  release". Keeps root `CHANGELOG.md` clean for generated product repositories,
  leaves `VERSION` at `0.0.0`, and never creates a tag or GitHub release. Not
  for product changelogs in generated repositories, commit/PR shipping mechanics
  (use git-github-workflow), or README work (use readme-best-practices).
category: documentation
version: "0.3.1"
license: MIT
---

# Template Changelog

Keep the template's release history separate from the product changelog that
adopters inherit.

## When to Use

- Recording a merged change to the template in
  `.template/CHANGELOG-TEMPLATE.md`.
- Cutting a template release by adding a `## [X.Y.Z] - YYYY-MM-DD` heading.
- Deciding whether a change belongs under Added, Changed, Deprecated, Removed,
  Fixed, or Security.
- Auditing whether template history leaked into root `CHANGELOG.md`.

Do not use this skill for:

- A generated product repository's `CHANGELOG.md`.
- Creating git tags, GitHub Releases, or release notes for the template.
- Shipping the change (commit/PR/merge); use `git-github-workflow`.

## Source of Truth

| File | Role | Rule |
|------|------|------|
| `.template/CHANGELOG-TEMPLATE.md` | Template release history | The only file a template release edits |
| `CHANGELOG.md` | Adopter/product placeholder | Never write template history here |
| `VERSION` | Consumer placeholder (`0.0.0`) | Never bump for a template release |
| `agents-docs/TEMPLATE_VERSIONING.md` | Contributor policy | Read before changing the release process |

Current policy: template versions are changelog headings only. Do not create
`vX.Y.Z` tags or GitHub Releases. The legacy `v0.2.17` tag predates this policy
and is not a pattern to repeat.

## Required Inputs

- The change or merged PR(s) to record.
- For a release: the next version and whether it is patch, minor, or major.
- Today's date for a release heading.

## Steps

### 1. Confirm this is the template repository

```bash
test -f .template/CHANGELOG-TEMPLATE.md
grep -E '^## \[[0-9]+\.[0-9]+\.[0-9]+\]' .template/CHANGELOG-TEMPLATE.md | head -1
cat VERSION
```

Stop if `.template/CHANGELOG-TEMPLATE.md` is missing or `VERSION` is not
`0.0.0`: you are probably in a generated product repository.

### 2. Record unreleased changes

Add one bullet under `## [Unreleased]` in the matching Keep a Changelog section.
Create the section only when needed.

```markdown
## [Unreleased]

### Added

- short user-visible description of the template change (#1234).
```

Rules:

- Describe what adopters get, not the raw commit subject.
- Cite the PR or issue in parentheses.
- Group related changes into one bullet; do not paste a commit log.
- Leave out internal-only noise unless adopters must act on it.

### 3. Cut a release

1. Read the latest released heading; never derive the next version from
   `VERSION`.
2. Choose the bump:
   - patch: compatible fixes, docs, CI, or dependency hygiene
   - minor: a new skill, workflow, or template capability
   - major: a restructure that requires adopters to migrate
3. Insert the new heading immediately below `## [Unreleased]`.
4. Move the curated entries under the new heading, grouped as
   Added/Changed/Deprecated/Removed/Fixed/Security.
5. Leave `## [Unreleased]` present and empty.
6. Change no other file.

Result:

```markdown
## [Unreleased]

## [0.3.2] - 2026-12-11

### Fixed

- ...
```

Do not:

- create a git tag or GitHub Release
- bump `VERSION`, `README.md`, or `sonar-project.properties`
- run `scripts/bump_patch_version.sh` here (consumer utility; it writes
  `0.0.1`)
- add compare-link URLs for template versions

### 4. Verify

```bash
bats tests/test-template-changelog-boundary.bats
.github/ci-tools/node_modules/.bin/markdownlint-cli2 .template/CHANGELOG-TEMPLATE.md
./scripts/quality_gate.sh
git diff --name-only
```

A release commit must show only `.template/CHANGELOG-TEMPLATE.md`. If another
file changed, split it into a separate change.

### 5. Keep generated repositories clean

`scripts/init_template.sh` must continue to:

- remove `.template/` and this template-only skill,
- replace root `CHANGELOG.md` with a clean product placeholder containing
  `## [Unreleased]`,
- remove the template-versioning docs.

When changing initializer behavior, update `tests/test_init_template.py` so
template history cannot leak into a generated codebase.

## Rationalizations

| Rationalization | Reality |
|-----------------|---------|
| "Root CHANGELOG.md is the obvious place" | It ships to every adopter. Template history there is noise; ADR-047 keeps it in `.template/CHANGELOG-TEMPLATE.md`. |
| "A release needs a tag and GitHub release" | This template's release surface is the changelog heading only; no tags or GitHub Releases are created. |
| "VERSION should match the template release" | `VERSION=0.0.0` is the consumer placeholder. The latest `## [X.Y.Z]` heading is the template version. |
| "Just generate entries from git log" | Commit subjects include CI and internal noise. Curate adopter-visible changes and cite the PR. |
| "The skill should stay in generated repos" | Adopters have a product changelog, not template history. The initializer removes this skill and `.template/`. |

## Red Flags

- [ ] Editing root `CHANGELOG.md`, `VERSION`, `README.md`, or Sonar files in a
  template release.
- [ ] Running `scripts/bump_patch_version.sh` in the template repository.
- [ ] Creating a `vX.Y.Z` tag or GitHub Release for the template.
- [ ] Deriving the next template version from `VERSION` instead of the latest
  changelog heading.
- [ ] Copying raw commit subjects or internal CI churn into adopter-facing
  entries.
- [ ] Leaving a generated repository with `.template/` or template history in
  `CHANGELOG.md`.

## References

- `agents-docs/TEMPLATE_VERSIONING.md` — canonical contributor policy and
  pitfalls.
- `agents-docs/template-versioning/version-flow.md` — script behavior and the
  template/consumer boundary.
- `plans/adr-047-template-changelog-boundary.md` — root changelog boundary.
- `tests/test-template-changelog-boundary.bats` — regression guard.
- `scripts/lib/init_template.py` — generated-repository cleanup.

## See Also

- `git-github-workflow` — commit, PR, CI, and merge mechanics.
- `readme-best-practices` — README and public documentation work.
- `skill-creator` — creating or updating skills.
