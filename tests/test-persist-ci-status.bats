#!/usr/bin/env bats

# The artifact PR is created with GITHUB_TOKEN, so GitHub suppresses its
# `pull_request` workflows and the required `CI Success` check never runs.
# persist-ci-status.sh must publish that context itself, and only for an
# artifact the producer marked passing and validated.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
    SCRIPT="$REPO_ROOT/scripts/persist-ci-status.sh"
    WORK="$BATS_TEST_TMPDIR/repo"
    MOCK_BIN="$BATS_TEST_TMPDIR/bin"
    GH_LOG="$BATS_TEST_TMPDIR/gh.log"
    GIT_LOG="$BATS_TEST_TMPDIR/git.log"
    REAL_GIT="$(command -v git)"
    export GH_LOG GIT_LOG REAL_GIT
    export CI_STATUS_MERGE_TIMEOUT_SECONDS=0
    export CI_STATUS_MERGE_POLL_SECONDS=1

    mkdir -p "$WORK/.github/ci-status" "$MOCK_BIN"
    : > "$GH_LOG"
    : > "$GIT_LOG"

    cat > "$MOCK_BIN/git" <<'MOCK'
#!/usr/bin/env bash
if [[ "$1" == "push" ]]; then
    printf '%s\n' "$*" >> "$GIT_LOG"
    if [[ " $* " == *" HEAD:main "* ]]; then
        exit 1
    fi
    exit 0
fi
exec "$REAL_GIT" "$@"
MOCK

    cat > "$MOCK_BIN/gh" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_LOG"
case "$1 $2" in
    'pr list') ;;
    'pr create') printf 'https://github.com/owner/repo/pull/42\n' ;;
    'pr edit') ;;
    'pr view') printf 'OPEN\t%s\n' "${MOCK_MERGE_STATE:-CLEAN}" ;;
    'pr merge') ;;
    'api --method')
        if [[ "${MOCK_STATUS_FAIL:-false}" == "true" ]]; then
            printf 'HTTP 403: Resource not accessible by integration\n' >&2
            exit 1
        fi
        printf '{}\n'
        ;;
    *) printf 'Unexpected gh command: %s\n' "$*" >&2; exit 99 ;;
esac
MOCK
    chmod +x "$MOCK_BIN/git" "$MOCK_BIN/gh"
    export PATH="$MOCK_BIN:$PATH"

    cd "$WORK" || exit 1
    "$REAL_GIT" init -q -b main
    "$REAL_GIT" config user.name "Test User"
    "$REAL_GIT" config user.email "test@example.com"
    write_artifact unknown false
    touch .github/ci-status/ci-summary.md
    "$REAL_GIT" add .github/ci-status/
    "$REAL_GIT" commit -q -m "initial commit"
}

teardown() {
    cd "$REPO_ROOT" || true
}

write_artifact() {
    local status="$1" validated="$2"
    cat > .github/ci-status/ci-status.json <<JSON
{
  "schema_version": 3,
  "status": "$status",
  "validated": $validated,
  "workflow_url": "https://example.test/actions/runs/123"
}
JSON
}

@test "validated artifact publishes the required status on the artifact head" {
    write_artifact passing true

    run "$SCRIPT"
    [ "$status" -eq 0 ]

    head_sha="$("$REAL_GIT" rev-parse HEAD)"
    grep -Fq "api --method POST repos/{owner}/{repo}/statuses/$head_sha" "$GH_LOG"
    grep -Fq "state=success" "$GH_LOG"
    grep -Fq "context=CI Success" "$GH_LOG"
    grep -Fq "target_url=https://example.test/actions/runs/123" "$GH_LOG"
    [[ "$output" == *"Published CI Success status for ${head_sha:0:12}"* ]]
    [[ "$output" == *"Merged CI status PR #42."* ]]

    # Arm first, satisfy the required status second, merge third. The ordering
    # is what gives GitHub a completion event to act on.
    auto_line="$(grep -nFx "pr merge 42 --squash --auto" "$GH_LOG" | cut -d: -f1 | head -1)"
    status_line="$(grep -nF "api --method POST" "$GH_LOG" | cut -d: -f1 | head -1)"
    merge_line="$(grep -nFx "pr merge 42 --squash" "$GH_LOG" | cut -d: -f1 | head -1)"
    [ -n "$auto_line" ] && [ -n "$status_line" ] && [ -n "$merge_line" ]
    [ "$auto_line" -lt "$status_line" ]
    [ "$status_line" -lt "$merge_line" ]
}

@test "non-validated artifact does not publish CI Success" {
    write_artifact failing false

    run "$SCRIPT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"CI status artifact is not validated; not publishing CI Success."* ]]
    [[ "$output" == *"Artifact PR #42 stays blocked until a validated run publishes CI Success."* ]]
    run grep -Fq "api --method POST" "$GH_LOG"
    [ "$status" -ne 0 ]
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "status API failure warns but keeps artifact persistence successful" {
    write_artifact passing true
    export MOCK_STATUS_FAIL=true

    run "$SCRIPT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARNING: could not publish CI Success status"* ]]
    [[ "$output" == *"Auto-merge enabled for PR #42."* ]]
    [[ "$output" == *"Artifact PR #42 stays blocked until a validated run publishes CI Success."* ]]
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "validated PR that never turns CLEAN keeps auto-merge armed" {
    write_artifact passing true
    export MOCK_MERGE_STATE=BLOCKED
    export CI_STATUS_MERGE_TIMEOUT_SECONDS=1

    run "$SCRIPT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARNING: PR #42 did not reach CLEAN within 1s; auto-merge stays armed."* ]]
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "unchanged artifacts do not republish a status" {
    write_artifact passing true
    run "$SCRIPT"
    [ "$status" -eq 0 ]
    : > "$GH_LOG"

    run "$SCRIPT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"No changes to CI status artifacts; nothing to persist."* ]]
    run grep -Fq "api --method POST" "$GH_LOG"
    [ "$status" -ne 0 ]
}
