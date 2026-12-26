# Review contract

Review only the changed semantic units: the `do-harness` residual when
available, otherwise the PR diff. Do not review unrelated files.

## Review Depths

When semantic routing is active (`scripts/semantic-route.sh`), review depth selects the reasoning depth. Every depth still reports concrete defects with evidence and minimal fix rather than generic commentary.

### cheap

Used for high-confidence non-behavioral changes (e.g. docs, test assertions, comments):
- Changed-unit correctness and obvious regression
- Tests/docs coherence with implementation
- Minimal verification budget

### focused

Standard review depth (current default):
- Changed-unit logic and edge cases
- Immediate local callers and error paths
- Standard review contract

### deep

Full reasoning review for high-risk changes (public API, security, state machines, cross-file invariants):
- Public API compatibility and breaking contract changes
- Cross-file invariants and state machine transitions
- Concurrency, races, and resource lifecycle (for async code, flag: cargo-cult `spawn_blocking` on short bounded CPU, unbounded spawn fan-out without backpressure, holding locks across `.await`, or repeatedly-ready spin loops — see `.agents/skills/tokio-performance/SKILL.md`)
- Persistence, data integrity, and database schema consequences
- Security and failure-path analysis

## What to hunt

Report only defects in these categories:

- Correctness and edge cases
- Security and authorization
- Data integrity and transaction semantics
- Concurrency, races, and resource lifecycle (e.g. Tokio workload-aware offloading, lock-across-.await; see .agents/skills/tokio-performance/SKILL.md)
- Compatibility: API breaks, migrations, versioning
- Error handling and failure propagation

## Finding format

Every finding is exactly:

```
path:symbol — SEVERITY — failure mode: <what goes wrong and when>
evidence: <the specific line or construct>
smallest fix: <the minimal change>
```

- `SEVERITY` is `blocking` or `minor`. Only `blocking` stops the merge.
- `minor` findings are posted in the PR comment but do not block.

## Output budget

- At most 5 blocking findings per PR, plus at most 5 minor ones.
- No praise, no summary, no restating the diff, no suggestions outside the
  categories above.
- If nothing is found, say `no blocking findings` in one line.

## Cross-cutting checks

Before concluding, for every changed public signature or export:

**Pin revisions as immutable commit IDs.** Record the comparison base and the
reviewed head as full commit IDs (`git rev-parse <ref>`), not branch names or
symbolic refs. Verify object availability with `git cat-file -t <oid>` before
searching. Never switch branches, check out files, or touch the index to run
these checks — use `git grep <pattern> <commit-id> --` with an explicit tree
argument so results reflect the pinned revision regardless of what is
currently checked out.

**Search both trees for old and new names.** For each renamed or removed
export, search the base tree for the old name and the head tree for both the
old and new names:

```sh
git grep -nF -e <old-name> <base-oid> --
git grep -nF -e <old-name> <head-oid> --
git grep -nF -e <new-name> <head-oid> --
```

A plain `git grep` without a tree argument searches the working tree (whatever
branch is checked out), which can miss a broken import on the PR head or
report a caller already fixed on the PR. Always pass the commit ID.

**Inspect matches before reporting.** For each text match, read the matching
import, declaration, and call site to determine whether it is a real reference
to the changed symbol or an unrelated same-name export. Compare both revisions
to establish what the PR actually introduced versus what already existed.

**Treat external code search as discovery only.** `gh api search/code` and
similar external indexes may reveal candidate callers, but they are
best-effort name matching, not compiler-backed reference resolution. Confirm
any external hit against the pinned trees before reporting it.

**Cite revision and path for confirmed findings.** Every blocking finding from
this section must name the commit ID and file path where the breakage was
verified (e.g. `a1b2c3d:consumer.ts`).

**Bound the evidence.** Send the reviewer only relevant locations and short
excerpts, not raw grep output. Mark missing objects, truncated or capped
result sets, and unresolved references as incomplete coverage — escalate
material uncertainty under the existing escalation contract rather than
blocking on incomplete evidence.

**Zero matches prove nothing.** Zero text matches cannot establish
compatibility; absence of a name match is not proof that no caller exists
(dynamic imports, re-exports, aliased imports). When the search is incomplete
or the result set may be capped, say so explicitly.

**Invalidate after head change.** If the PR head is force-pushed or updated
after these checks ran, discard the evidence and re-run the searches against
the new head commit ID.

For the template's TypeScript workflow: follow named imports, import aliases,
and barrel re-exports (`export { x } from './y'`) to the actual consumer, not
just the direct importer. Verify the procedure against a plain PR diff as well
as a `do-harness` residual.

- Note removed or weakened tests that previously covered a changed unit.
- For dependency changes, rely on the dependency tooling; do not read lockfiles
  unless a finding depends on their contents.

## Do not report

- Formatting, naming, and style that sensors or linters already enforce.
- Speculative concerns without a concrete failure mode and evidence.
- Missing tests unless the behavior change is untested and risky.

## Escalate instead of blocking

Human decisions (product behavior, intentional API breaks), privileged changes
(CI, release, security policy, agent instructions), and anything you cannot
verify with evidence go to the sweep report as escalations.
