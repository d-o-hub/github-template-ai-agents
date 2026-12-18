#!/usr/bin/env bats

# GITHUB_TOKEN-created PRs never receive `pull_request` workflows, and GitHub
# does not evaluate workflow_dispatch checks for required status checks. The
# helper must dispatch CI, certify the head SHA only after that run passes, and
# merge only once the ruleset reports CLEAN.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
    SCRIPT="$REPO_ROOT/scripts/merge_automation_pr.sh"
    MOCK_BIN="$BATS_TEST_TMPDIR/bin"
    GH_LOG="$BATS_TEST_TMPDIR/gh.log"
    export GH_LOG

    mkdir -p "$MOCK_BIN"
    : > "$GH_LOG"

    cat > "$MOCK_BIN/gh" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_LOG"
case "$1 $2" in
    'workflow run')
        if [[ "${MOCK_DISPATCH_FAIL:-false}" == "true" ]]; then
            exit 1
        fi
        ;;
    'pr view')
        case "$*" in
            *headRefOid*)
                printf '%s\t%s\n' "${MOCK_PR_STATE:-OPEN}" "${MOCK_HEAD_SHA:-deadbeef}"
                ;;
            *)
                printf '%s\t%s\n' "${MOCK_PR_STATE:-OPEN}" "${MOCK_MERGE_STATE:-CLEAN}"
                ;;
        esac
        ;;
    'run list')
        [[ -n "${MOCK_RUN_ID-12345}" ]] && printf '%s\n' "${MOCK_RUN_ID:-12345}"
        ;;
    'run view')
        printf '%s\t%s\n' "${MOCK_RUN_STATUS:-completed}" "${MOCK_RUN_CONCLUSION:-success}"
        ;;
    'api --method')
        if [[ "${MOCK_STATUS_FAIL:-false}" == "true" ]]; then
            printf 'HTTP 403: Resource not accessible by integration\n' >&2
            exit 1
        fi
        printf '{}\n'
        ;;
    'pr merge') ;;
    *)
        printf 'Unexpected gh command: %s\n' "$*" >&2
        exit 99
        ;;
esac
MOCK
    chmod +x "$MOCK_BIN/gh"
    export PATH="$MOCK_BIN:$PATH"

    export AUTOMATION_CI_TIMEOUT_SECONDS=0
    export AUTOMATION_MERGE_TIMEOUT_SECONDS=0
    export AUTOMATION_POLL_SECONDS=1
}

@test "dispatches CI, certifies the passing run, then merges" {
    run "$SCRIPT" 42 auto/generated "ci: regenerate files"

    [ "$status" -eq 0 ]
    grep -Fxq "workflow run ci.yml --ref auto/generated" "$GH_LOG"
    grep -Fxq "pr merge 42 --squash --auto --subject ci: regenerate files" "$GH_LOG"
    grep -Fq "run list --workflow ci.yml --branch auto/generated --commit deadbeef" "$GH_LOG"
    grep -Fq "run view 12345 --json status,conclusion" "$GH_LOG"
    grep -Fq "api --method POST repos/{owner}/{repo}/statuses/deadbeef" "$GH_LOG"
    grep -Fq "context=CI Success" "$GH_LOG"
    grep -Fxq "pr merge 42 --squash --subject ci: regenerate files" "$GH_LOG"

    dispatch_line="$(grep -nFx "workflow run ci.yml --ref auto/generated" "$GH_LOG" | cut -d: -f1)"
    auto_line="$(grep -nFx "pr merge 42 --squash --auto --subject ci: regenerate files" "$GH_LOG" | cut -d: -f1)"
    run_line="$(grep -nF "run list --workflow ci.yml --branch auto/generated" "$GH_LOG" | cut -d: -f1 | head -1)"
    status_line="$(grep -nF "api --method POST" "$GH_LOG" | cut -d: -f1 | head -1)"
    merge_line="$(grep -nFx "pr merge 42 --squash --subject ci: regenerate files" "$GH_LOG" | cut -d: -f1)"
    [ -n "$dispatch_line" ] && [ -n "$auto_line" ] && [ -n "$run_line" ]
    [ -n "$status_line" ] && [ -n "$merge_line" ]
    [ "$dispatch_line" -lt "$auto_line" ]
    [ "$auto_line" -lt "$run_line" ]
    [ "$run_line" -lt "$status_line" ]
    [ "$status_line" -lt "$merge_line" ]
    [[ "$output" == *"Merged PR #42 once required checks passed."* ]]
}

@test "dispatch failure fails the step instead of silently leaving a blocked PR" {
    export MOCK_DISPATCH_FAIL=true

    run "$SCRIPT" 42 auto/generated

    [ "$status" -ne 0 ]
    [[ "$output" == *"WARNING: could not dispatch ci.yml on auto/generated"* ]]
    run grep -Fq "run list" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "a failed dispatched run does not publish CI Success" {
    export MOCK_RUN_CONCLUSION=failure

    run "$SCRIPT" 42 auto/generated

    [ "$status" -ne 0 ]
    [[ "$output" == *"concluded failure; not certifying CI Success"* ]]
    grep -Fxq "pr merge 42 --squash --auto" "$GH_LOG"
    run grep -Fq "api --method POST" "$GH_LOG"
    [ "$status" -ne 0 ]
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "status publication failure fails the step and does not merge" {
    export MOCK_STATUS_FAIL=true

    run "$SCRIPT" 42 auto/generated

    [ "$status" -ne 0 ]
    [[ "$output" == *"WARNING: could not publish CI Success"* ]]
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "no dispatched run appearing fails the step" {
    export MOCK_RUN_ID=""

    run "$SCRIPT" 42 auto/generated

    [ "$status" -ne 0 ]
    [[ "$output" == *"no dispatched ci.yml run for deadbeef appeared within 0s"* ]]
    run grep -Fq "api --method POST" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "a PR that never turns CLEAN keeps auto-merge armed" {
    export MOCK_MERGE_STATE=BLOCKED

    run "$SCRIPT" 42 auto/generated

    [ "$status" -eq 0 ]
    [[ "$output" == *"WARNING: PR #42 did not reach CLEAN within 0s"* ]]
    grep -Fxq "pr merge 42 --squash --auto" "$GH_LOG"
    run grep -Fxq "pr merge 42 --squash" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "an already-merged PR is not dispatched again" {
    export MOCK_PR_STATE=MERGED

    run "$SCRIPT" 42 auto/generated

    [ "$status" -eq 0 ]
    [[ "$output" == *"PR #42 is already merged."* ]]
    run grep -Fq "workflow run" "$GH_LOG"
    [ "$status" -ne 0 ]
}

@test "rejects a missing branch argument" {
    run "$SCRIPT" 42

    [ "$status" -eq 2 ]
    [[ "$output" == *"usage: merge_automation_pr.sh"* ]]
}

@test "automation workflows delegate to the helper with actions and statuses write" {
    for workflow in \
        update-llms-txt.yml \
        version-propagation.yml \
        patch-release-on-label.yml \
        track-do-harness-release.yml \
        track-gitleaks-release.yml \
        sync-turso-skill.yml \
        refresh-python-locks.yml \
        refresh-vendored-skills.yml; do
        grep -q "merge_automation_pr.sh" "$REPO_ROOT/.github/workflows/$workflow"
        grep -q "actions: write" "$REPO_ROOT/.github/workflows/$workflow"
        grep -q "statuses: write" "$REPO_ROOT/.github/workflows/$workflow"
    done
}

@test "mutating scheduled automation is gated to the default branch and maintainer opt-in" {
    for workflow in \
        track-do-harness-release.yml \
        track-gitleaks-release.yml \
        sync-turso-skill.yml \
        refresh-python-locks.yml \
        refresh-vendored-skills.yml; do
        grep -q "github.ref_name == github.event.repository.default_branch" \
            "$REPO_ROOT/.github/workflows/$workflow"
        grep -q "vars.MAINTAINER_AUTOMATION == 'true'" \
            "$REPO_ROOT/.github/workflows/$workflow"
    done
}
