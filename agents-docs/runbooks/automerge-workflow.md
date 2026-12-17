# Auto-Merge Workflow (Opt-In)

This template ships with an opt-in, label-gated auto-merge workflow for
non-Dependabot PRs:

- File: `.github/workflows/auto-merge-non-deps.yml`
- Label: `automerge`
- Effect: When the label is applied to a PR and CI is green, the PR is
  squash-merged automatically. Maintainer-side friction from "Update
  Branch" clicks is removed.

## When to use

- Trivial docs/comments-only changes
- Cherry-pick fixes that you've already reviewed locally
- Dependabot-style automation for non-bot authors

## When NOT to use

- Architectural changes requiring human review
- PRs with unresolved human review feedback — the workflow refuses and
  posts a PR comment explaining why
- PRs that should wait for additional maintainer approval

## How it works

1. Apply the `automerge` label to a PR.
2. The `auto-merge-non-deps.yml` workflow fires on the `labeled` event.
3. The workflow re-checks the label and `isDraft == false` (defense in
   depth against race conditions between `if:` evaluation and the
   GraphQL call).
4. The workflow reads every page of review threads and every page of
   comments per thread, then categorises each unresolved thread by
   author type. Threads with any human-authored comment — an outdated
   anchor does not prove a fix — are human feedback; threads where every
   comment is from a bot/app/org author are auto-resolvable. An unknown
   author type or a thread without comments is treated as human.
5. If any unresolved human thread exists, the workflow refuses to
   auto-merge, disables an auto-merge request left armed by an earlier
   run, and posts a PR comment listing the human authors.
6. If any page of the inventory cannot be read, the workflow treats that
   as a refusal: it disables an armed auto-merge, posts a comment with the
   error, and fails the step. A truncated read is never an approval.
7. Otherwise, the workflow resolves the bot/app threads and calls
   `enablePullRequestAutoMerge` with `mergeMethod: SQUASH`.
8. GitHub merges the PR automatically once all required checks pass.

## Outdated-thread summary (read-only)

`.github/workflows/auto-resolve-comments.yml` used to resolve outdated
threads on every push and review comment, which answered human reviewers
without asking them. It now runs as a read-only summary: it paginates the
review threads, counts unresolved/outdated threads and lists the outdated
ones that still carry human or unknown authors in the step summary.
Resolving a thread stays a human decision.

## Trust boundary

Only GitHub users with `triage`+ access can apply labels (the default
permission model for outside collaborators). The label is intentionally
NOT listed in `.github/labeler.yml`, so the auto-labeler cannot apply
it based on file-path rules. The label write itself acts as the
explicit opt-in.

## Caveats

- Removing the `automerge` label does NOT auto-disable an enabled
  auto-merge. A maintainer must click `Disable auto-merge` in the
  PR UI.
- For Dependabot PRs, see `.github/workflows/dependabot-auto-merge.yml`.
  That workflow does NOT differentiate bot vs human review threads; it
  silently resolves all unresolved threads. Track parity as follow-up.
