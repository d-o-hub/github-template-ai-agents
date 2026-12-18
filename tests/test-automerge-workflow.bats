#!/usr/bin/env bats
# BATS tests for dependabot-auto-merge.yml workflow
# Validates: GraphQL-based auto-merge, review-thread preservation, squash

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
    WORKFLOW_FILE="$REPO_ROOT/.github/workflows/dependabot-auto-merge.yml"
}

@test "auto-merge workflow file exists" {
    [ -f "$WORKFLOW_FILE" ]
}

@test "auto-merge workflow uses enablePullRequestAutoMerge GraphQL mutation" {
    # Uses GitHub native auto-merge (handles linear history, branch updates,
    # and required checks using system privileges)
    grep -q "enablePullRequestAutoMerge" "$WORKFLOW_FILE"
}

@test "auto-merge workflow preserves unresolved review threads" {
    # Human-authored objections must not be auto-resolved.
    ! grep -q "resolveReviewThread" "$WORKFLOW_FILE"
}

@test "auto-merge workflow uses SQUASH merge method" {
    grep -q "SQUASH" "$WORKFLOW_FILE"
}

@test "auto-merge workflow checks for existing autoMergeRequest" {
    # Idempotent: if auto-merge is already enabled, don't re-enable
    grep -q "autoMergeRequest" "$WORKFLOW_FILE"
}

@test "auto-merge workflow is gated for maintainers" {
    grep -q "MAINTAINER_AUTOMATION" "$WORKFLOW_FILE"
    grep -q "vars.MAINTAINER_AUTOMATION == 'true'" "$WORKFLOW_FILE"
}

@test "auto-merge workflow recognises GraphQL Dependabot author shape" {
    # GraphQL returns bots with __typename "Bot" and a login that may omit
    # the REST-style "[bot]" suffix (observed "dependabot" on PR #1178).
    # A bare "dependabot[bot]" comparison silently skipped the auto-merge.
    grep -q "author { login __typename }" "$WORKFLOW_FILE"
    grep -q "author.__typename === 'Bot'" "$WORKFLOW_FILE"
    ! grep -q "author !== 'dependabot" "$WORKFLOW_FILE"
}

@test "auto-merge workflow uses github.graphql (not REST API)" {
    # Native auto-merge requires GraphQL, direct REST pulls.merge
    # can't satisfy required_linear_history with Dependabot tokens
    grep -q "github.graphql" "$WORKFLOW_FILE"
}

@test "auto-merge workflow has the yamllint truthy disable comment" {
    grep -q "yamllint disable-line rule:truthy" "$WORKFLOW_FILE"
}

@test "auto-merge workflow triggers on pull_request events" {
    # A `pull_request` trigger may carry a `types:` list, so match the trigger
    # key rather than the single-line form the workflow used to have.
    grep -qE "^  pull_request:" "$WORKFLOW_FILE"
}

@test "auto-merge workflow retries when CI completes" {
    # GitHub rejects enablePullRequestAutoMerge while checks are pending, which
    # is the state every pull_request run starts in, so a completion-triggered
    # retry is what actually enables auto-merge.
    grep -qE "^  workflow_run:" "$WORKFLOW_FILE"
    grep -q "types: \[completed\]" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does not fail on a rejected mutation" {
    # A red check from this job would itself keep the PR unstable forever.
    grep -q "Auto-merge not enabled yet" "$WORKFLOW_FILE"
}

@test "auto-merge workflow has pull-requests write permission" {
    grep -q "pull-requests: write" "$WORKFLOW_FILE"
}

@test "auto-merge workflow has contents write permission" {
    grep -q "contents: write" "$WORKFLOW_FILE"
}

# ──────────────────────────────────────────────────────────────
# Negative tests: verify OLD patterns are NOT present (regression guards)
# These prevent accidental reintroduction of the manual polling +
# direct REST merge approach that couldn't handle linear history.
# ──────────────────────────────────────────────────────────────

@test "auto-merge workflow does NOT contain THIS_JOB_NAME (no manual self-exclusion)" {
    # Manual check-run filtering by job name is obsolete;
    # GitHub native auto-merge handles this natively
    ! grep -q "THIS_JOB_NAME" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does NOT contain MAX_RETRIES (no manual polling timeout)" {
    # Manual polling loop with timeout is obsolete;
    # GitHub native auto-merge handles check waiting natively
    ! grep -q "MAX_RETRIES" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does NOT contain external_id (broken self-exclusion removed)" {
    ! grep -q "external_id" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does NOT contain getCombinedStatusForRef (dead legacy API removed)" {
    # Combined status API treats cancelled as failure and is no longer used
    ! grep -q "getCombinedStatusForRef" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does NOT contain listForRef (no manual check polling)" {
    # Direct check-run polling via REST API is obsolete;
    # GitHub native auto-merge handles required checks natively
    ! grep -q "listForRef" "$WORKFLOW_FILE"
}

@test "auto-merge workflow only enables merge for verified minor/patch updates" {
    # Dependabot commit footers record update-type; fetch them via REST commits
    # and refuse majors/unknown updates instead of trusting the PR title.
    grep -q "pulls.listCommits" "$WORKFLOW_FILE"
    grep -q "updated-dependencies" "$WORKFLOW_FILE"
    grep -q "version-update:semver-minor" "$WORKFLOW_FILE"
    grep -q "version-update:semver-patch" "$WORKFLOW_FILE"
    grep -q "leaving it for human review" "$WORKFLOW_FILE"
}

@test "auto-merge workflow does NOT contain pulls.merge (no direct REST merge)" {
    # Direct REST pulls.merge can't satisfy required_linear_history
    # when Dependabot token is read-only; GraphQL enablePullRequestAutoMerge
    # uses system privileges instead
    ! grep -q "pulls.merge" "$WORKFLOW_FILE"
}
