# Registration and Standards

## How to register a skill in AGENTS.md

1. **Catalog Update**: Add the skill to the "Skills" section in `AGENTS.md` following the alphabetical order within its category.
2. **Docs Sync**: Add the skill to `agents-docs/skills-reference.md`.
3. **Registry Update**: Run `./scripts/update-agents-registry.sh` if applicable.
4. **Maintenance**: Run `python3 scripts/generate-skills-readme.py` and `./scripts/generate-available-skills.sh` to update auto-generated documentation.

## Acceptance Criteria Format

Every new skill must meet these criteria before being merged:
- [ ] `SKILL.md` is under 250 lines.
- [ ] Frontmatter contains `name`, `description`, and template-local `category`.
- [ ] Optional `version` follows the recommended release-stamp policy.
- [ ] Includes `## Rationalizations` and `## Red Flags` sections.
- [ ] Contains at least 3 realistic eval cases in `evals/evals.json`.
- [ ] Successfully passes `./scripts/validate-skills.sh`.

## Versioning Conventions

- `agents-docs/SKILLS.md` is authoritative for frontmatter policy.
- `version` is recommended but optional: it stamps a skill-set release, not an
  independent per-skill SemVer line. Bump on a skill-set release, not each edit.
- A lagging stamp is legal; do not force-bump it to quiet a diff.
- `template_version` is optional too; derive it from root `VERSION` if used.
