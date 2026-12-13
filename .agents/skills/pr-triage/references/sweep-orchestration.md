# Sweep orchestration (`do-harness pr sweep`)

`do-harness pr sweep` runs the loop in `SKILL.md` as one deterministic, sequential
command — no model calls, no auto-merge, one PR at a time in merge order
(stack parents first, then oldest-first). The skill stays the repair
guidance for whatever the sweep reports.

Privilege boundary:

- Default is `--dry-run`: one read-only inventory and a full report, zero
  mutations. Exactly one target is required (`--all` or `--pr N`).
- `--execute` authorizes only owned/bot branch updates (`gh pr
  update-branch`, pinned to the captured head) and auto-merge disarm.
- `--execute --merge` additionally authorizes eligible direct merges
  (`gh pr merge N --squash --match-head-commit SHA`), verified no-tree-effect
  closures, and duplicate-cluster supersede closures — each only for
  authorized own/bot PRs and only after the #466 receipt revalidation.
- Drafts, hold labels, closed/conflicting PRs, external authors, and unknown
  identities are reported as blocked/skipped and never modified. `external` is
  a `404` from the collaborator endpoint (a real third party); `unknown_identity`
  is a `403` or unreadable answer, and it is never treated as owned. Findings
  collection always stays `--issues plan`; untracked findings block with the
  explicit `pr findings --issues create` next action.
- **Author policy.** Who may be merged is declared, not inferred: `--author-policy
  <owned|owned-or-external-green>` on `pr sweep`, or `[pr] author_policy` in
  `do-harness.toml`. The default `owned` is the boundary above. The opt-in
  `owned-or-external-green` additionally merges an external author's PR **when
  the readiness snapshot has zero blockers** — the same gate an owned merge
  passes, so required-check identity, conversation dispositions, findings, merge
  state, and ancestry all still apply. It never widens writing: an external
  branch is merged, never updated, disarmed, commented at, closed, or pushed,
  and a PR needing one of those writes is reported (`external_behind`,
  `external_auto_merge_armed`, `external_blocked`). An unknown value is a usage
  error (exit 2, no `gh` call); an unreadable one in `do-harness.toml` is a
  config error, never a silent default. Only widen this when the human has asked
  for it by name — a sweep run is never the place to discover the policy. Prefer
  the **flag** over the file key: `Config` rejects unknown keys, so a
  `do-harness.toml` carrying `[pr]` fails every command on a binary that predates
  it. Upgrade the binaries first, then commit the key.
- After every merge the sweep waits for exact-merge main verification (bounded
  at 900 s); an empty or pending run list is not a pass. A post-merge
  regression or an unknown deadline halts the whole sweep. Receipts are never
  cached approvals: every PR is re-collected from scratch and revalidated.
- Audit/resume state is versioned under the resolved git metadata directory
  (`pr-triage/sweep-state-v1.json`); an uncertain prior mutation is reconciled
  before it is repeated.

Blocked PRs are reported with precise reasons and an explicit next action —
fix the code in an authorized work session, apply an authorized settings
change, or escalate — never silently cleared.
