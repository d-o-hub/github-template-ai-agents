#!/usr/bin/env bats
# BATS tests for the PR review-feedback workflows.
#
# Covers issue #1239: `auto-merge-non-deps.yml` must inspect every page of
# review threads and comments before granting approval, and
# `auto-resolve-comments.yml` must not resolve anything on its own.
#
# The behavioural tests extract each workflow's github-script body and run it
# against tests/fixtures/pr-review-feedback/mock-graphql.mjs, so the mocked
# GraphQL responses (including multi-page and failing pages) drive real
# decisions rather than grep matches.

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
    FIXTURES="$REPO_ROOT/tests/fixtures/pr-review-feedback"
    AUTOMERGE="$REPO_ROOT/.github/workflows/auto-merge-non-deps.yml"
    RESOLVE="$REPO_ROOT/.github/workflows/auto-resolve-comments.yml"
    TMP_DIR="$(mktemp -d)"
    extract_script "$AUTOMERGE" "$TMP_DIR/auto-merge.js" "auto-merge"
    extract_script "$RESOLVE" "$TMP_DIR/summary.js" "summarize-outdated"
}

teardown() {
    [ -n "${TMP_DIR:-}" ] && rm -rf -- "$TMP_DIR"
    return 0
}

extract_script() {
    python3 - "$1" "$2" "$3" <<'PY'
import sys

import yaml

with open(sys.argv[1], encoding="utf-8") as handle:
    workflow = yaml.safe_load(handle)
steps = workflow["jobs"][sys.argv[3]]["steps"]
script = next(step["with"]["script"] for step in steps if "script" in step.get("with", {}))
with open(sys.argv[2], "w", encoding="utf-8") as handle:
    handle.write(script)
PY
}

run_automerge() {
    node "$FIXTURES/mock-graphql.mjs" "$TMP_DIR/auto-merge.js" "$FIXTURES/$1"
}

run_summary() {
    node "$FIXTURES/mock-graphql.mjs" "$TMP_DIR/summary.js" "$FIXTURES/$1"
}

@test "review feedback: human comment on page two of a bot thread blocks the merge" {
    run run_automerge human-comment-on-later-page.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.resolved | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.comments' <<<"$output")" -eq 1 ]
}

@test "review feedback: human thread on page two blocks the merge" {
    run run_automerge human-thread-on-later-page.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.resolved | length' <<<"$output")" -eq 0 ]
}

@test "review feedback: an outdated human thread is never resolved by auto-merge" {
    run run_automerge outdated-human-thread.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.resolved | length' <<<"$output")" -eq 0 ]
    jq -r '.logs[]' <<<"$output" | grep -q "outdated"
}

@test "review feedback: an unknown author never grants approval" {
    run run_automerge unknown-author.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    jq -r '.logs[]' <<<"$output" | grep -q "unknown author"
}

@test "review feedback: a failed second comment page never grants approval" {
    run run_automerge failed-comments-page.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.resolved | length' <<<"$output")" -eq 0 ]
    jq -r '.failure' <<<"$output" | grep -q "cannot verify review threads"
}

@test "review feedback: fully inspected bot-only threads are resolved and armed" {
    run run_automerge all-bot.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.resolved | join(",")' <<<"$output")" = "T1,T2" ]
    [ "$(jq -r '.enabled | join(",")' <<<"$output")" = "PR_1" ]
    [ "$(jq -r '.comments' <<<"$output")" -eq 0 ]
}

@test "review feedback: an already armed auto-merge is disabled on human feedback" {
    run run_automerge armed-auto-merge-human.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.disabled | join(",")' <<<"$output")" = "PR_1" ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
}

@test "review feedback: auto-merge paginates threads and per-thread comments" {
    grep -q "reviewThreads(first: 100, after: \$after)" "$AUTOMERGE"
    grep -q "comments(first: 100, after: \$after)" "$AUTOMERGE"
    grep -q "pageInfo { hasNextPage endCursor }" "$AUTOMERGE"
    grep -q "cannot verify review threads" "$AUTOMERGE"
}

@test "review feedback: auto-merge keeps the opt-in label gate and squash merge" {
    grep -q "contains(github.event.pull_request.labels.\*.name, 'automerge')" "$AUTOMERGE"
    grep -q "enablePullRequestAutoMerge" "$AUTOMERGE"
    grep -q "SQUASH" "$AUTOMERGE"
}

@test "review feedback: the outdated-thread workflow grants no write permission" {
    ! grep -q "pull-requests: write" "$RESOLVE"
    ! grep -q "issues: write" "$RESOLVE"
    grep -q "pull-requests: read" "$RESOLVE"
}

@test "review feedback: the outdated-thread workflow performs no mutations" {
    ! grep -q "resolveReviewThread" "$RESOLVE"
    ! grep -q "addComment" "$RESOLVE"
    ! grep -q "Ardiannn08/resolve-outdated-comment" "$RESOLVE"
}

@test "review feedback: the summary reports outdated human threads without resolving" {
    export GITHUB_STEP_SUMMARY="$TMP_DIR/summary.md"
    run run_summary summary-outdated.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.resolved | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.enabled | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.disabled | length' <<<"$output")" -eq 0 ]
    grep -q "Unresolved and outdated: 2" "$GITHUB_STEP_SUMMARY"
    grep -q "src/app.py:12" "$GITHUB_STEP_SUMMARY"
    grep -q "@octocat" "$GITHUB_STEP_SUMMARY"
    ! grep -q "src/lib.py" "$GITHUB_STEP_SUMMARY"
}
