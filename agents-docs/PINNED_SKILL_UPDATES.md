# Pinned Updates for Shared Skills

How a downstream repository keeps a shared skill current **without overwriting
its own guidance**, and how it tells an upstream fix from a deliberate local
customization. Optional for Standard and Full adopters; a Minimal repository
needs nothing from this page, because it does not pin skills.

## One registry: the skills manifest

Pinned skills are recorded in `.agents/skills-manifest.toml`, the file the
`do-harness skills drift` sensor already reads. Reuse it — do not add a second
registry. Each entry names the upstream repository, the upstream path, a
version, an immutable commit, and the digest of the managed tree:

```toml
[[skills]]
name = "pr-triage"
path = ".agents/skills/pr-triage"
upstream = "d-o-hub/do-harness"
upstream_path = ".agents/skills/pr-triage"
version = "0.11.0"
commit = "0771a34a64ebd300f1ff3bce02cf9577bd2e94dd"
content_sha256 = "c0c356157f9b6c7e7554bd2b7a5b78e9d6de872ff0cd64f748c3a38ac514f96e"
```

That revision is the one this template itself pins for `pr-triage`
(`agents-docs/HARNESS.md` → *Vendored Upstream Skills*). Pin a commit, not a
branch: a branch pin silently changes meaning. Do not pin a commit of the
project's own repository for a skill it owns — a self-referential pin only
records what `git log` already says and drift-checks against itself.

`pr-triage` is the pilot for this workflow because it carries everything a
shared skill depends on: `SKILL.md`, `scripts/`, `references/` and `evals/`.
Pinning it copies all four; a skill with scripts but no evals cannot be verified
after the update.

The digest is refreshed with the supported CLI, not recomputed by hand:

```bash
do-harness skills drift --format json   # current pins and digests, check-only
do-harness skills drift                 # exit 0 clean, 1 drift, 2 unusable manifest
```

The CLI is optional. Without it, `./scripts/skill-pin-diff.sh` still answers the
question an update raises, because it compares trees rather than digests.

## Reviewable update: three trees, one decision

An update decision needs three trees:

| Tree | How to obtain it |
|------|------------------|
| **old upstream** | `git -C <upstream> archive <pinned-commit> .agents/skills/pr-triage \| tar -x -C <old/>` |
| **current local copy** | the adopter's `.agents/skills/pr-triage` |
| **proposed upstream** | the same command for the candidate revision |

Then produce the dry-run report, which writes nothing:

```bash
./scripts/skill-pin-diff.sh --skill pr-triage \
  --old-upstream /tmp/pin/old/.agents/skills/pr-triage \
  --local .agents/skills/pr-triage \
  --new-upstream /tmp/pin/new/.agents/skills/pr-triage
```

```text
STATUS           PATH
upstream-change  SKILL.md
add              references/pagination.md
upstream-change  scripts/threads.sh

add=1 upstream-change=2 already-updated=0 local-edit=0 local-only=0
unknown-to-upstream=0 upstream-delete=0 delete-vs-local-edit=0 conflict=0 unchanged=0
review required: upstream changes are proposed, not applied.
```

Statuses that need a decision: `add`, `upstream-change`, `upstream-delete`,
`delete-vs-local-edit`, `conflict`, `unknown-to-upstream`. Statuses that need
none: `unchanged`, `local-edit`, `local-only`, `already-updated`. Exit `0` means
nothing to review, `1` means review required, `2` means bad input.

The same comparison with Git, when the upstream repository is on disk:

```bash
git -C <upstream> diff --stat <pinned-commit> <proposed-commit> -- .agents/skills/pr-triage
git -C <upstream> diff <pinned-commit> <proposed-commit> -- .agents/skills/pr-triage
git diff --no-index -- .agents/skills/pr-triage /tmp/pin/new/.agents/skills/pr-triage
```

### Applying a reviewed update

1. Confirm the changed dependencies of the skill, not only `SKILL.md`: its
   `scripts/`, `references/`, `evals/` and anything they call.
2. Copy the accepted upstream files. Keep the local `AGENTS.md`, project
   commands, policy files and any file the report lists as `local-edit` or
   `local-only` exactly as they are.
3. Resolve every `conflict` and `delete-vs-local-edit` by hand. The report never
   chooses a side; the adopter does, and the choice belongs in the PR body.
4. Refresh the manifest entry — `commit`, `version`, `content_sha256` — from
   `do-harness skills drift --format json`, or copy the digest the upstream
   release records when the CLI is unavailable.
5. Review the diff before committing. An upstream-only change should touch only
   upstream-owned files plus the manifest line.

### Rollback

Nothing here is destructive, so rollback is a normal Git revert:

```bash
git revert --no-edit <update-commit>       # keep the audit trail
# or, before committing:
git checkout -- .agents/skills/pr-triage .agents/skills-manifest.toml
```

A revert that restores the old tree must also restore the old pin; a tree with a
new digest reports drift, which is the intended signal rather than a failure.

## Unmodified shared copy versus intentional fork

- **Unmodified shared copy** — keep the skill in the manifest, re-vendor
  upstream changes, and accept upstream's `SKILL.md` wording. Local additions
  belong in the adopter's own `AGENTS.md`, not in the pinned file.
- **Intentional fork** — remove the entry from the manifest and rename the skill
  or its path. A fork is the adopter's code: it carries no pin, no drift sensor
  and no expectation of upstream merging. Say so in the PR that forks it, so the
  next maintainer does not re-vendor over the fork.

Deciding between them is a policy question, not a tooling one: if the adopter
would merge upstream changes unchanged, it is a shared copy; if a local
requirement conflicts with upstream's approach, it is a fork.

## Verification after an update

Run the inventory, link and generator checks the update can affect, plus one
behavioral example:

```bash
./scripts/validate-skills.sh
./scripts/check-skill-references.sh
./scripts/setup-skills.sh
./scripts/update-all-docs.sh
python3 scripts/run-evals.py --skill pr-triage
do-harness verify --set feedback       # opt-in
```

Then confirm pruned skills stayed absent: a skill removed during adoption must
not reappear through a generator, a registry row or a re-vendored directory.
Static validation is not behavioral proof — `run-evals.py` is a smoke check, so
report it as such.

## Compatibility test (opt-in)

`tests/test-skill-pinning.bats` covers the dry-run report against disposable
fixtures. The do-harness compatibility test in the same file runs only when the
CLI is installed: it clones the working tree into a temporary directory, checks
that the pinned tree is clean, alters a bundled helper, and requires the drift
sensor to fail. Without the CLI the test skips rather than passing silently.

## Who owns what

| Concern | Template maintainer | Adopter |
|---------|--------------------|---------|
| `.agents/skills-manifest.toml` entries for vendored skills | Owns and refreshes | Copies the format, pins the revision it uses |
| `do-harness skills drift` sensor | Wired in `do-harness.toml` | Optional; add it only when pinning skills |
| `scripts/skill-pin-diff.sh` | Ships and maintains | Runs before an update; never required at runtime |
| Local `AGENTS.md`, commands, policy | Not applicable | Owns; updates are never allowed to overwrite them |
| Fork versus shared copy | Documents the distinction | Decides and records it |

Behavioral cases for a pinned skill follow the eval maintenance workflow, so a
change to the skill's evals is reviewed there rather than here.

## Related

- [Harness](HARNESS.md) — vendored upstream skills and the drift sensor
- [Adoption Profiles](ADOPTION_PROFILES.md) — pruning skills in a downstream repository
- [Skill Evaluation Tiers](SKILL_EVAL_TIERS.md) — what static and behavioral checks prove
