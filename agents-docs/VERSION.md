# Version Management

> Single source of truth: `VERSION` file at project root.
>
> **Template note:** in a template repository, `VERSION` is intentionally
> pinned to `0.0.0`. The template's own release history is tracked in
> `.template/CHANGELOG-TEMPLATE.md`; `README.md` links to that file and does not
> display a version badge.

## Overview

Version propagation is fully automated for consumer repositories. You only edit the `VERSION` file — everything else updates automatically.

In a **template** repository, `VERSION` is intentionally pinned to
`0.0.0`. The template's own release history lives in
`.template/CHANGELOG-TEMPLATE.md`; a template release edits only that file.
`README.md` links to the changelog and does not display a version badge, so
there is no badge to keep in sync with `VERSION`. Downstream consumer
repositories reset `VERSION` to their own version on first use.

## How It Works

```
VERSION (single source)
  ├── pre-commit hook (local dev)
  │     └── scripts/propagate-version.sh
  │
  └── GitHub Actions (CI)
        └── .github/workflows/version-propagation.yml
```

## Bumping Version

```bash
# Edit VERSION file only
echo "0.3.0" > VERSION

# Commit - pre-commit hook propagates automatically
git add VERSION
git commit -m "chore: bump version to 0.3.0"
```

In a consumer repository, the pre-commit hook detects the VERSION change and
runs `propagate-version.sh`, which updates:
- `README.md` - version badge (consumer repositories; this template has none)
- `CHANGELOG.md` - adds `[Unreleased]` section if missing; in a template this is
  a consumer utility, not a template-history writer

For the template's own version history (the human-readable record of
template releases), edit `.template/CHANGELOG-TEMPLATE.md` directly. A template
release changes only that file. Do **not** run `./scripts/bump_patch_version.sh`
here; it is a downstream-consumer utility (see `TEMPLATE_VERSIONING.md`). Root
`CHANGELOG.md` remains the adopter placeholder (ADR-047). Do not add template
version badges to docs; link to `.template/CHANGELOG-TEMPLATE.md` instead.

## Manual Propagation

```bash
./scripts/propagate-version.sh
```

## Versioned Files

| File | Pattern | Updated By |
|------|---------|------------|
| `VERSION` | `0.0.0` (template) or project version (consumer) | Manual edit |
| `README.md` | `version-X.Y.Z` badge (consumer repos) | propagate-version.sh |
| `.template/CHANGELOG-TEMPLATE.md` | template release history | Manual edit in this repository |
| `CHANGELOG.md` | `[Unreleased]` section | Consumer placeholder; do not edit for template changes |

## CI Workflow

On push to `main` that changes `VERSION`:
1. `.github/workflows/version-propagation.yml` triggers
2. Runs `propagate-version.sh`
3. Commits and pushes any remaining updates

This catches cases where the pre-commit hook was skipped or failed.

## Adding New Versioned Files

If a new file needs version references:
1. Add it to `FILES_TO_UPDATE` array in `scripts/propagate-version.sh`
2. Add appropriate `sed` patterns for the file's version format
3. Update this documentation

## Lessons

- Never manually edit version strings in multiple files — always use `VERSION` + propagate
- The pre-commit hook re-stages propagated files automatically (`git add`)
- CI workflow is a safety net for missed propagations
