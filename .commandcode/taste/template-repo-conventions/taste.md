# Template Repo Conventions

- For template repos, `VERSION=0.0.0` is intentional (consumer-side default); template's own version lives in `.template/CHANGELOG-TEMPLATE.md`. Confidence: 0.85
- A template release changes only `.template/CHANGELOG-TEMPLATE.md`; `README.md` links to the changelog instead of displaying a version badge. Remove any version badges that reappear. Confidence: 0.90
- `scripts/propagate-version.sh` and `scripts/bump_patch_version.sh` are general-purpose utilities for downstream consumers — never modify them for template-specific needs. Confidence: 0.85
- New skills must be added to `.agents/skills/<name>/` AND symlinked to `.claude/skills/` and `.qwen/skills/` via `./scripts/setup-skills.sh`. Confidence: 0.80
- Skill `SKILL.md` must stay under 250 lines, include `## Rationalizations` table and `## Red Flags` checklist. Confidence: 0.80
- After adding a new skill, run `./scripts/generate-llms-txt.sh` to keep `llms-full.txt` in sync. Confidence: 0.75
- Never add `.commandcode/` to `.gitignore` — it holds taste/learnings and must be committed. `.mimicode/` is different: it is local agent tooling state and is deliberately gitignored (`.gitignore` lines 1–2 list `.qoder/` and `.mimicode/`). Confidence: 0.95
- Always fix all pre-existing CI issues and warnings — never discuss/leave them be; use the `goap-agent` skill as orchestrator with a swarm of agents, and encode this workflow in `agents.md`. Confidence: 0.85
