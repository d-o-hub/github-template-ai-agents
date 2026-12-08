# Template Versioning (contributor doc, absorbed from template-version-management skill)

## When to Use

- Bumping the template's own release version (e.g., 0.2.16 → 0.2.17)
- Answering "what's the template version" / "why is VERSION 0.0.0" / "where does the template version come from"
- Reviewing PRs that touch `VERSION` or `.template/CHANGELOG-TEMPLATE.md`
- Onboarding contributors to the template's version flow

## The Mental Model

```
.template/CHANGELOG-TEMPLATE.md  →  template release history (the canonical source)
README.md              →  links to the changelog; no version number
VERSION                →  consumer-side default (0.0.0 for templates,
                          project version for downstream consumers)
CHANGELOG.md           →  consumer placeholder; never edited for template changes
scripts/propagate-version.sh
                       →  reads VERSION, propagates to README + CHANGELOG.md
                       →  general-purpose; works for any consumer project
scripts/bump_patch_version.sh
                       →  reads VERSION, appends a new entry to
                          .template/CHANGELOG-TEMPLATE.md, then runs propagate-version.sh
                       →  general-purpose; downstream consumers use it on
                          their own CHANGELOG.md, not .template/CHANGELOG-TEMPLATE.md
```

**Key rule:** a template release changes **only**
`.template/CHANGELOG-TEMPLATE.md`. Do not touch `README.md`,
`sonar-project.properties`, `VERSION`, plan files, or source files in a release
commit. The template's release number is not the product version, and the
template displays no version badge that would need synchronizing.

The scripts are primary for downstream consumers. They are designed for
consumer codebases and must keep their `VERSION`-based design unchanged. The
template's *own* version and changelog live in `.template/CHANGELOG-TEMPLATE.md`;
the scripts and the template version are decoupled by design. Release automation
in this repository must not regenerate root `CHANGELOG.md`; that file belongs to
the adopting product (ADR-047). The release-drafter workflow only drafts GitHub
Releases.

## Required Inputs

- The current template version (read from `.template/CHANGELOG-TEMPLATE.md` `## [X.Y.Z]` heading)
- The desired next template version (e.g., "bump patch")

## Steps

### 1. Verify the current state

```bash
# Template version (canonical)
grep -E "^## \[[0-9]+\.[0-9]+\.[0-9]+\]" .template/CHANGELOG-TEMPLATE.md | head -1

# Consumer-side VERSION (should be 0.0.0 in a template repo)
cat VERSION
```

### 2. Bump the template version

Edit `.template/CHANGELOG-TEMPLATE.md` directly:

1. Add `## [X.Y.Z] - YYYY-MM-DD` at the top of the released sections, below
   `## [Unreleased]`.
2. Add the curated Added/Changed/Removed/Fixed entries under that heading.
3. Leave `VERSION` at `0.0.0` and leave every other file untouched.

That is the entire release change. Do **not** update a README badge, Sonar
version, plan status, or source file as part of the release commit.

Do **not** use `scripts/bump_patch_version.sh` here. It is a downstream-consumer
utility: it derives the new version from `VERSION` (pinned to `0.0.0` in a
template repo), so running it here writes a bogus `0.0.1` placeholder instead of
bumping the template release. It also does not reset `VERSION` afterwards, which
earlier revisions of this document claimed it did. See Common Pitfalls.

### 3. Do not reintroduce a version badge

`README.md` links to `.template/CHANGELOG-TEMPLATE.md`; it does not display a
template version number. If a stale `Template Version` badge appears in any
file, remove the badge rather than bumping it. If a user-facing snippet shows
`Template version: X.Y.Z`, delete the version number or point at the changelog.

### 4. Keep consumer propagation separate

Consumer repositories still use `VERSION` and `scripts/propagate-version.sh`. If
a downstream file needs version references, add it to `FILES_TO_UPDATE` in that
script and document it in `agents-docs/VERSION.md`. Do not add template version
badges to docs; link to the changelog instead.

### 5. Run the quality gate

```bash
./scripts/quality_gate.sh
```

This catches broken version references and propagation drift.

## Common Pitfalls

- **Editing `VERSION` to "fix" the template version.** `VERSION=0.0.0` is intentional; the template's version is in `.template/CHANGELOG-TEMPLATE.md`.
- **Touching `README.md`, `sonar-project.properties`, or plan files in a release commit.** A template release is changelog-only. Keep unrelated changes in separate, non-release PRs.
- **Running `scripts/bump_patch_version.sh` in this repository.** It is a
  downstream-consumer utility and it derives everything from `VERSION`, which is
  pinned to `0.0.0` here. Measured in a sandbox, running it writes `0.0.1` into
  `VERSION`, propagates that placeholder through the consumer version targets,
  and prepends a bogus `## [0.0.1]` entry to `.template/CHANGELOG-TEMPLATE.md`.
  Cut a template release by editing only `.template/CHANGELOG-TEMPLATE.md` and
  leave `VERSION` at `0.0.0`. Fixing this *inside* the script is the wrong
  move — see the next pitfall.
- **Automating root `CHANGELOG.md` in this repository.** A workflow that runs
  `conventional-changelog` against the template checkout replaces the adopter
  placeholder with template commits. That is a product changelog, not template
  history. Keep generation in consumer repositories; template entries go to
  `.template/CHANGELOG-TEMPLATE.md`. `tests/test-template-changelog-boundary.bats`
  enforces this (ADR-047).
- **Adding a "Template Version" badge to a doc file.** Link to
  `.template/CHANGELOG-TEMPLATE.md` instead.
- **Modifying `scripts/propagate-version.sh` or `bump_patch_version.sh` to read from `.template/CHANGELOG-TEMPLATE.md`.** They are general-purpose utilities for downstream consumers. Keep their `VERSION`-based design.
- **Guarding a template-only hazard inside a consumer script.** A template
  concern does not belong in a script that ships to every adopting repository,
  even when the hazard is real and the fix is a three-line guard. Put the
  template-side answer in this file instead.
- **Manually editing a README version badge.** In a consumer repository, run
  `propagate-version.sh`; this template has no version badge to edit.
- **Forgetting to reset `VERSION` to `0.0.0` after a template release.**
  `VERSION` never changes in this repository, so there is nothing to reset.
  Downstream consumers do set their own `VERSION`.

## References

- `template-versioning/version-flow.md` — Detailed flow diagram of version propagation
- `template-versioning/scripts-inventory.md` — Inventory of version-related scripts
- `.template/CHANGELOG-TEMPLATE.md` — Canonical template release history
- `plans/adr-047-template-changelog-boundary.md` — Root changelog boundary
- `agents-docs/VERSION.md` — Version management documentation (template + consumer)
- `scripts/propagate-version.sh`, `scripts/bump_patch_version.sh` — General-purpose consumer utilities
- `.github/workflows/version-propagation.yml` — CI workflow on `VERSION` changes
