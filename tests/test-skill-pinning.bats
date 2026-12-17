#!/usr/bin/env bats
# BATS tests for pinned shared-skill updates (issue #1238).
#
# `scripts/skill-pin-diff.sh` is a dry-run three-way comparison: it must classify
# every disposable adopter fixture correctly, never write to the trees it reads,
# and preserve local bytes when upstream and local both moved. The do-harness
# compatibility test is opt-in: it runs only when the CLI is installed.

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
    SCRIPT="$REPO_ROOT/scripts/skill-pin-diff.sh"
    FIXTURES="$REPO_ROOT/tests/fixtures/skill-pinning"
}

diff_scenario() {
    local scenario="$1"
    "$SCRIPT" --skill pr-triage \
        --old-upstream "$FIXTURES/$scenario/old-upstream" \
        --local "$FIXTURES/$scenario/local" \
        --new-upstream "$FIXTURES/$scenario/new-upstream"
}

tree_digest() {
    (cd "$1" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
}

@test "skill pinning: clean install proposes every upstream file" {
    run diff_scenario clean-install
    [ "$status" -eq 1 ]
    grep -q $'^add\tSKILL.md$' <<<"$output"
    grep -q $'^add\tscripts/threads.sh$' <<<"$output"
    ! grep -q "unexpected" <<<"$output"
}

@test "skill pinning: an unchanged rerun needs no action" {
    run diff_scenario unchanged-rerun
    [ "$status" -eq 0 ]
    grep -q $'^unchanged\tSKILL.md$' <<<"$output"
    grep -q "nothing to review" <<<"$output"
}

@test "skill pinning: an upstream-only update lists every changed dependency" {
    run diff_scenario upstream-only-update
    [ "$status" -eq 1 ]
    grep -q $'^upstream-change\tSKILL.md$' <<<"$output"
    grep -q $'^upstream-change\tscripts/threads.sh$' <<<"$output"
    grep -q $'^add\treferences/pagination.md$' <<<"$output"
    grep -q "review required" <<<"$output"
}

@test "skill pinning: a local-only edit is kept and needs no upstream action" {
    run diff_scenario local-only-edit
    [ "$status" -eq 0 ]
    grep -q $'^local-edit\tSKILL.md$' <<<"$output"
    grep -q "nothing to review" <<<"$output"
}

@test "skill pinning: simultaneous edits report conflicts on both files" {
    run diff_scenario simultaneous-edits
    [ "$status" -eq 1 ]
    grep -q $'^conflict\tSKILL.md$' <<<"$output"
    grep -q $'^conflict\treferences/check-policy.md$' <<<"$output"
    grep -q "conflict=2" <<<"$output"
}

@test "skill pinning: an upstream deletion distinguishes unmodified from edited files" {
    run diff_scenario upstream-deletion
    [ "$status" -eq 1 ]
    grep -q $'^upstream-delete\tscripts/threads.sh$' <<<"$output"
    grep -q $'^upstream-delete\treferences/keep.md$' <<<"$output"
    grep -q $'^delete-vs-local-edit\treferences/legacy.md$' <<<"$output"
    grep -q $'^local-only\treferences/adopter.md$' <<<"$output"
}

@test "skill pinning: conflicts preserve local bytes and the trees stay untouched" {
    local local_tree="$FIXTURES/simultaneous-edits/local"
    local before
    before="$(tree_digest "$local_tree")"
    run diff_scenario simultaneous-edits
    [ "$status" -eq 1 ]
    [ "$(tree_digest "$local_tree")" = "$before" ]
    grep -q "Local: squash-only." "$local_tree/SKILL.md"
    [ ! -e "$local_tree/references/merge-queue.md" ]
}

@test "skill pinning: running a scenario twice leaves tracked inputs unchanged" {
    local old_before local_before new_before
    old_before="$(tree_digest "$FIXTURES/upstream-only-update/old-upstream")"
    local_before="$(tree_digest "$FIXTURES/upstream-only-update/local")"
    new_before="$(tree_digest "$FIXTURES/upstream-only-update/new-upstream")"
    run diff_scenario upstream-only-update
    run diff_scenario upstream-only-update
    [ "$(tree_digest "$FIXTURES/upstream-only-update/old-upstream")" = "$old_before" ]
    [ "$(tree_digest "$FIXTURES/upstream-only-update/local")" = "$local_before" ]
    [ "$(tree_digest "$FIXTURES/upstream-only-update/new-upstream")" = "$new_before" ]
}

@test "skill pinning: json output is machine readable" {
    run env FORCE_COLOR=0 "$SCRIPT" --skill pr-triage --format json \
        --old-upstream "$FIXTURES/local-only-edit/old-upstream" \
        --local "$FIXTURES/local-only-edit/local" \
        --new-upstream "$FIXTURES/local-only-edit/new-upstream"
    [ "$status" -eq 0 ]
    [ "$(jq -r '.review_required' <<<"$output")" = "false" ]
    [ "$(jq -r '.files[0].status' <<<"$output")" = "local-edit" ]
}

@test "skill pinning: a missing directory is a usage error, not an empty tree" {
    run "$SCRIPT" --old-upstream "$FIXTURES/clean-install/old-upstream" \
        --local "$FIXTURES/does-not-exist" \
        --new-upstream "$FIXTURES/clean-install/new-upstream"
    [ "$status" -eq 2 ]
    grep -q "not a directory" <<<"$output"
}

@test "skill pinning: the pinned manifest keeps a single registry with immutable pins" {
    MANIFEST="$REPO_ROOT/.agents/skills-manifest.toml"
    [ -f "$MANIFEST" ]
    grep -q '^name = "pr-triage"' "$MANIFEST"
    grep -q '^commit = "' "$MANIFEST"
    # A pin is an upstream commit, never a branch or a tag name.
    ! grep -qE '^commit = "(main|master|HEAD)"' "$MANIFEST"
    [ "$(grep -c '^\[\[skills\]\]' "$MANIFEST")" -ge 1 ]
}

@test "skill pinning: the adoption docs describe the dry run and rollback" {
    DOC="$REPO_ROOT/agents-docs/PINNED_SKILL_UPDATES.md"
    [ -f "$DOC" ]
    grep -q "skill-pin-diff.sh" "$DOC"
    grep -q "git revert" "$DOC"
    grep -q "0771a34a64ebd300f1ff3bce02cf9577bd2e94dd" "$DOC"
}

@test "skill pinning: do-harness reports drift after a bundled helper changes" {
    command -v do-harness >/dev/null 2>&1 || skip "do-harness CLI not installed (opt-in compatibility test)"
    work="$(mktemp -d)"
    git clone -q --depth 1 --no-hardlinks "$REPO_ROOT" "$work/repo"
    run bash -c "cd '$work/repo' && do-harness skills drift"
    [ "$status" -eq 0 ]
    printf '\n# local edit\n' >> "$work/repo/.agents/skills/pr-triage/scripts/threads.sh"
    run bash -c "cd '$work/repo' && do-harness skills drift"
    [ "$status" -ne 0 ]
    rm -rf -- "$work"
}
