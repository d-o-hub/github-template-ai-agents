# ADR-048: First-Run Template Initializer and Profile-Aware Scaffolding

## Status

Accepted (2026-12-09)

## Context

Creating a repository from this template currently means copying the Full
maintainer checkout and then following the manual cleanup checklist in
`agents-docs/ADOPTION_PROFILES.md`. That path leaves predictable defects:

- template identity (`d-o-hub/github-template-ai-agents`, the display name, the
  contributing author) survives in docs, CODEOWNERS, issue templates, and
  historical records;
- root `VERSION` remains the `0.0.0` consumer placeholder and `CHANGELOG.md`
  remains a placeholder until the adopter notices;
- template-release history, telemetry, and CI-status artifacts can be mistaken
  for product state;
- Minimal and Standard adopters must manually prune skills, workflows, and
  generated documentation, with no check that the result still passes the gate.

The template's own quality gate requires Bash 4 (`mapfile`, associative
arrays). Ubuntu runners provide Bash 5; macOS ships Bash 3.2. Porting every
gate script to Bash 3.2 is a separate, larger change, so the initializer cannot
promise a full gate run on macOS or Windows.

## Decision

1. Add `scripts/init_template.sh` as a thin wrapper around
   `scripts/lib/init_template.py`, with data and text rewrites split into
   `init_template_data.py` and `init_template_rewrite.py`.
2. Support three profiles: `minimal`, `standard`, and `full`. Minimal keeps the
   22-skill core catalog and prunes `skill-rules.json` entries; Standard keeps
   the complete skill catalog; Full keeps the maintainer automation suite.
3. Refuse non-dry-run execution when the checkout's `origin` names this
   template repository, regardless of `--force`. Refuse a dirty Git checkout
   unless `--force` is supplied deliberately. `--dry-run` previews identity
   hits and planned removals without writing.
4. Rewrite every template identity token to the target owner/repository,
   including bare `d-o-hub` references, so historical records cannot leak the
   template owner. Reset `VERSION` to the requested product version and start a
   fresh `CHANGELOG.md`. Copy `EVALS.md` and `USE_RESTRICTIONS.md` to the root
   before removing `.template/`.
5. Remove `.template/`, template-versioning docs, template telemetry/CI-status
   state, and all initializer scaffolding from the generated repository. Remove
   optional maintainer workflows for non-Full profiles, using the same list of
   files documented in `ADOPTION_PROFILES.md`.
6. Add `tests/test_init_template.py` for profile behavior, identity scrubbing,
   source-repository refusal, dirty-checkout handling, and dry-run safety.
7. Add `.github/workflows/test-init-template.yml` as a canary:
   - Ubuntu runs the initializer for all three profiles and then
     `./scripts/bootstrap.sh`, proving the generated repository passes the full
     gate.
   - macOS and Windows run the initializer and a focused identity/skill smoke
     check only. They do not claim the Bash 4 gate works there.

## Consequences

- A generated repository starts with product identity, a product version, a
  clean changelog, and no template-release history.
- Minimal adopters get a smaller skill inventory that still passes inventory
  and link checks; Standard and Full keep the full catalog.
- The initializer is template-only: it deletes itself after a successful run,
  so generated repositories carry no dead scaffold code.
- `--dry-run` is the only safe way to inspect the template source in place.
- macOS and Windows canary coverage is intentionally narrower than Ubuntu;
  gate portability remains an explicit separate project.
- Adopters still own product CI, rulesets, and documentation rewrites; the
  initializer removes template state, it does not infer a product test suite.

## Validation

- `pytest tests/test_init_template.py`
- `./scripts/quality_gate.sh` on the template checkout
- Canary: initialize each profile on Ubuntu, commit, then
  `./scripts/bootstrap.sh`
- Canary: initialize Minimal on macOS and Windows, then assert no template
  identity tokens remain and the core skill count matches
