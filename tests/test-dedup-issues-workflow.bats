#!/usr/bin/env bats
# BATS tests for dedup-issues.yml workflow
# Validates: opt-in gating (ADR-032), manual dispatch escape hatch,
#            grace-period marker consistency, least-privilege permissions

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
    WORKFLOW_FILE="$REPO_ROOT/.github/workflows/dedup-issues.yml"
}

@test "dedup workflow file exists" {
    [ -f "$WORKFLOW_FILE" ]
}

@test "dedup workflow is gated behind MAINTAINER_AUTOMATION (auto-close job)" {
    # Mutating automation is disabled by default for template adopters (ADR-032)
    grep -q "vars.MAINTAINER_AUTOMATION == 'true'" "$WORKFLOW_FILE"
}

@test "dedup detection job is gated on the automatic issues trigger" {
    # The third-party LLM + rule-based detection must not label issues on
    # every open/reopen unless the maintainer opted in (ADR-032)
    grep -q "github.event_name == 'issues' && github.event.issue.user.type != 'Bot'" "$WORKFLOW_FILE"
}

@test "dedup manual workflow_dispatch with issue_number stays available" {
    # Explicit human action remains an escape hatch even when automation is off
    grep -q "github.event_name == 'workflow_dispatch' && github.event.inputs.issue_number != ''" "$WORKFLOW_FILE"
}

@test "dedup auto-close job requires the automation gate on schedule" {
    # auto-close must not run on the daily schedule without the opt-in variable
    grep -q "github.event_name == 'schedule'" "$WORKFLOW_FILE"
    grep -q "vars.MAINTAINER_AUTOMATION == 'true'" "$WORKFLOW_FILE"
}

@test "dedup grace-period marker is consistent between detection and auto-close" {
    # The detection job posts 'auto-closed after 3 days' and the auto-close
    # job searches for the same string to find the flag timestamp.
    detection_marker=$(grep -o "auto-closed after 3 days" "$WORKFLOW_FILE" | wc -l)
    [ "$detection_marker" -ge 1 ]
    # auto-close search must reference the exact same marker text
    grep -q "c.body.includes('auto-closed after 3 days')" "$WORKFLOW_FILE"
}

@test "dedup workflow does NOT request pull-requests write permission" {
    # Cross-referenced PRs are never auto-closed (ADR-032); the permission
    # would be an unused write grant that ships to every adopter.
    ! grep -q "pull-requests: write" "$WORKFLOW_FILE"
}

@test "dedup workflow does NOT close cross-referenced PRs" {
    # A PR referencing a flagged issue may be a legitimate implementation in
    # flight; only the duplicate issue itself is ever closed (ADR-032).
    ! grep -q "pulls.update" "$WORKFLOW_FILE"
    ! grep -q "pulls.get" "$WORKFLOW_FILE"
}

@test "dedup workflow has the yamllint truthy disable comment" {
    grep -q "yamllint disable-line rule:truthy" "$WORKFLOW_FILE"
}

@test "dedup workflow triggers on issues, schedule, and manual dispatch" {
    grep -q "types: \[opened, reopened\]" "$WORKFLOW_FILE"
    grep -q "schedule:" "$WORKFLOW_FILE"
    grep -q "workflow_dispatch:" "$WORKFLOW_FILE"
}

@test "dedup workflow has issues write permission" {
    # Still needed: detection labels and auto-close mutates issues
    grep -q "issues: write" "$WORKFLOW_FILE"
}

# ─── Behavioural scenarios for the auto-close decision ────────────────────────
# Each scenario runs the workflow's github-script body against
# tests/fixtures/dedup-issues/mock-autoclose.mjs, so the acceptance rules
# (pagination, disputes, label cycles, missing evidence) are exercised instead
# of merely grepped out of the YAML.

setup_autoclose_script() {
    FIXTURES="$REPO_ROOT/tests/fixtures/dedup-issues"
    TMP_DIR="$(mktemp -d)"
    SCRIPT_JS="$TMP_DIR/autoclose.js"
    python3 - "$WORKFLOW_FILE" "$SCRIPT_JS" <<'PY'
import sys

import yaml

with open(sys.argv[1], encoding="utf-8") as handle:
    workflow = yaml.safe_load(handle)
steps = workflow["jobs"]["auto-close"]["steps"]
script = next(step["with"]["script"] for step in steps if "script" in step.get("with", {}))
with open(sys.argv[2], "w", encoding="utf-8") as handle:
    handle.write(script)
PY
}

teardown() {
    [ -n "${TMP_DIR:-}" ] && rm -rf -- "$TMP_DIR"
    return 0
}

run_scenario() {
    node "$FIXTURES/mock-autoclose.mjs" "$SCRIPT_JS" "$FIXTURES/$1"
}

@test "dedup auto-close keeps the issue open for a dispute on page two" {
    setup_autoclose_script
    run run_scenario disputed-reactions-page-two.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | length' <<<"$output")" -eq 0 ]
    [ "$(jq -r '.failure' <<<"$output")" = "null" ]
}

@test "dedup auto-close honours a dispute left on the duplicate notice" {
    setup_autoclose_script
    run run_scenario disputed-notice.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | length' <<<"$output")" -eq 0 ]
    jq -r '.logs[]' <<<"$output" | grep -q "notice disputed"
}

@test "dedup auto-close starts a fresh window after the label is reapplied" {
    setup_autoclose_script
    run run_scenario relabeled-fresh-window.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | length' <<<"$output")" -eq 0 ]
    jq -r '.logs[]' <<<"$output" | grep -q "flagged too recently"
}

@test "dedup auto-close never falls back to updated_at without a notice" {
    setup_autoclose_script
    grep -q "no notice in the current cycle" "$WORKFLOW_FILE"
    ! grep -q "issue.updated_at" "$WORKFLOW_FILE"
    run run_scenario missing-notice.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | length' <<<"$output")" -eq 0 ]
}

@test "dedup auto-close leaves state unchanged when a later page fails" {
    setup_autoclose_script
    run run_scenario comments-page-two-error.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | length' <<<"$output")" -eq 0 ]
    jq -r '.logs[]' <<<"$output" | grep -q "evidence unavailable"
}

@test "dedup auto-close closes an undisputed eligible issue exactly once" {
    setup_autoclose_script
    run run_scenario eligible-close.json
    [ "$status" -eq 0 ]
    [ "$(jq -r '.closed | join(",")' <<<"$output")" = "5" ]
    [ "$(jq -r '.posted | join(",")' <<<"$output")" = "5" ]
}

@test "dedup auto-close paginates every list it decides on" {
    grep -q "per_page: PER_PAGE" "$WORKFLOW_FILE"
    grep -q "page += 1" "$WORKFLOW_FILE"
    grep -q "listForIssueComment" "$WORKFLOW_FILE"
    grep -q "issues.listEvents" "$WORKFLOW_FILE"
}

@test "dedup auto-close rechecks state and label before writing" {
    grep -q "issues.get" "$WORKFLOW_FILE"
    grep -q "current.state !== 'open'" "$WORKFLOW_FILE"
    grep -q "DUPLICATE_LABEL" "$WORKFLOW_FILE"
}

@test "dedup auto-close keeps the maintainer opt-in and ADR-032 boundaries" {
    grep -q "vars.MAINTAINER_AUTOMATION == 'true'" "$WORKFLOW_FILE"
    ! grep -q "pulls.update" "$WORKFLOW_FILE"
}
