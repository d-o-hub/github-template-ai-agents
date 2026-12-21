#!/usr/bin/env bash
# merge_automation_pr.sh - validate and merge a GITHUB_TOKEN-created PR.
#
# GitHub suppresses workflow triggers for events caused by GITHUB_TOKEN, so a PR
# opened by an automation workflow never receives its `pull_request` CI run.
# `workflow_dispatch` is the documented exception, but GitHub does not evaluate
# workflow_dispatch job checks for required status checks either
# (agents-docs/CI_STATUS.md#artifact-pr-certification). This script therefore:
#
#   1. dispatches ci.yml on the generated branch (a real quality gate + test run),
#   2. arms native auto-merge as a fallback,
#   3. waits for that run to succeed,
#   4. publishes the required `CI Success` commit status on the PR head SHA,
#   5. polls the merge box and squash-merges only once the ruleset says CLEAN.
#
# Publishing the status after a passing run is the same certification pattern
# scripts/persist-ci-status.sh uses; it is not a ruleset bypass. A failed run
# publishes nothing, so the PR stays blocked instead of false-green.
set -euo pipefail

readonly SCRIPT_NAME="${0##*/}"
readonly WORKFLOW="${AUTOMATION_CI_WORKFLOW:-ci.yml}"
# Caller workflows must keep timeout-minutes above these two waits plus setup
# (guarded by tests/test-merge-automation-pr.bats). A dispatched CI run under
# runner queueing took ~14 minutes for PR #1250; 600s timed out mid-run.
readonly CI_TIMEOUT_SECONDS="${AUTOMATION_CI_TIMEOUT_SECONDS:-1200}"
readonly MERGE_TIMEOUT_SECONDS="${AUTOMATION_MERGE_TIMEOUT_SECONDS:-300}"
readonly POLL_SECONDS="${AUTOMATION_POLL_SECONDS:-10}"
readonly REQUIRED_CHECK_CONTEXT="CI Success"

RUN_ID=""

usage() {
  printf 'usage: %s <pr-number> <head-branch> [squash-subject]\n' "$SCRIPT_NAME" >&2
}

if [[ $# -lt 2 || $# -gt 3 ]]; then
  usage
  exit 2
fi

readonly PR="$1"
readonly BRANCH="$2"
readonly SUBJECT="${3:-}"

pr_state=""
head_sha=""
if ! read -r pr_state head_sha < <(
  gh pr view "$PR" --json state,headRefOid --jq '[.state, .headRefOid] | @tsv' 2>/dev/null
); then
  printf 'ERROR: could not read PR #%s.\n' "$PR" >&2
  exit 1
fi

case "$pr_state" in
  MERGED)
    printf 'PR #%s is already merged.\n' "$PR"
    exit 0
    ;;
  CLOSED)
    printf 'WARNING: PR #%s closed before it could merge.\n' "$PR" >&2
    exit 0
    ;;
esac

if [[ -z "$head_sha" ]]; then
  printf 'ERROR: PR #%s has no head SHA.\n' "$PR" >&2
  exit 1
fi

dispatch_ci() {
  # workflow_dispatch is the one token-caused event GitHub still delivers.
  if gh workflow run "$WORKFLOW" --ref "$BRANCH" >/dev/null 2>&1; then
    printf 'Dispatched %s on %s for PR #%s.\n' "$WORKFLOW" "$BRANCH" "$PR"
    return 0
  fi

  printf 'WARNING: could not dispatch %s on %s; required checks may never appear.\n' \
    "$WORKFLOW" "$BRANCH" >&2
  return 1
}

enable_automerge() {
  local args=(pr merge "$PR" --squash --auto)
  if [[ -n "$SUBJECT" ]]; then
    args+=(--subject "$SUBJECT")
  fi

  if gh "${args[@]}" >/dev/null 2>&1; then
    printf 'Auto-merge enabled for PR #%s.\n' "$PR"
  else
    printf 'WARNING: could not enable auto-merge for PR #%s; polling will retry the merge.\n' \
      "$PR" >&2
  fi
}

find_dispatched_run() {
  local deadline="$1"
  local id

  # Always make at least one API attempt. Bash's SECONDS counter has
  # one-second granularity, so a zero-second timeout can otherwise skip
  # this first poll if the counter advances before the loop condition.
  while :; do
    id="$(gh run list --workflow "$WORKFLOW" --branch "$BRANCH" \
      --commit "$head_sha" --event workflow_dispatch --limit 20 \
      --json databaseId --jq '.[0].databaseId // empty' \
      2>/dev/null || true)"
    if [[ -n "$id" ]]; then
      RUN_ID="$id"
      return 0
    fi
    if (( SECONDS >= deadline )); then
      break
    fi
    sleep "$POLL_SECONDS"
  done

  printf 'WARNING: no dispatched %s run for %s appeared within %ss.\n' \
    "$WORKFLOW" "${head_sha:0:12}" "$CI_TIMEOUT_SECONDS" >&2
  return 1
}

wait_for_run() {
  local deadline=$((SECONDS + CI_TIMEOUT_SECONDS))
  local status conclusion

  if ! find_dispatched_run "$deadline"; then
    return 1
  fi

  # Poll once even when the timeout is zero; only retries are deadline-bound.
  while :; do
    if read -r status conclusion < <(
      gh run view "$RUN_ID" --json status,conclusion \
        --jq '[.status, (.conclusion // "")] | @tsv' 2>/dev/null
    ); then
      if [[ "$status" == "completed" ]]; then
        if [[ "$conclusion" == "success" ]]; then
          printf 'Dispatched run %s passed for %s.\n' "$RUN_ID" "${head_sha:0:12}"
          return 0
        fi
        printf 'WARNING: dispatched run %s concluded %s; not certifying %s.\n' \
          "$RUN_ID" "${conclusion:-unknown}" "$REQUIRED_CHECK_CONTEXT" >&2
        return 1
      fi
    fi
    if (( SECONDS >= deadline )); then
      break
    fi
    sleep "$POLL_SECONDS"
  done

  printf 'WARNING: dispatched run %s did not finish within %ss.\n' \
    "$RUN_ID" "$CI_TIMEOUT_SECONDS" >&2
  return 1
}

publish_ci_success() {
  local run_url="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-owner/repo}/actions/runs/$RUN_ID"

  if gh api --method POST "repos/{owner}/{repo}/statuses/$head_sha" \
    -f state=success \
    -f "context=$REQUIRED_CHECK_CONTEXT" \
    -f "description=Dispatched CI run $RUN_ID passed" \
    -f "target_url=$run_url" >/dev/null; then
    printf 'Published %s for %s.\n' "$REQUIRED_CHECK_CONTEXT" "${head_sha:0:12}"
    return 0
  fi

  printf 'WARNING: could not publish %s for %s; the PR stays blocked.\n' \
    "$REQUIRED_CHECK_CONTEXT" "${head_sha:0:12}" >&2
  return 1
}

merge_when_ready() {
  local deadline=$((SECONDS + MERGE_TIMEOUT_SECONDS))
  local state status

  # Always inspect the merge state once; subsequent attempts stop at deadline.
  while :; do
    if ! read -r state status < <(
      gh pr view "$PR" --json state,mergeStateStatus \
        --jq '[.state, .mergeStateStatus] | @tsv' 2>/dev/null
    ); then
      if (( SECONDS >= deadline )); then
        break
      fi
      sleep "$POLL_SECONDS"
      continue
    fi

    case "$state" in
      MERGED)
        printf 'PR #%s is already merged.\n' "$PR"
        return 0
        ;;
      CLOSED)
        printf 'WARNING: PR #%s closed before it could merge.\n' "$PR" >&2
        return 0
        ;;
    esac

    if [[ "$status" == "CLEAN" ]]; then
      local args=(pr merge "$PR" --squash)
      if [[ -n "$SUBJECT" ]]; then
        args+=(--subject "$SUBJECT")
      fi
      if gh "${args[@]}" >/dev/null 2>&1; then
        printf 'Merged PR #%s once required checks passed.\n' "$PR"
        return 0
      fi
      printf 'WARNING: PR #%s reported CLEAN but the merge was rejected; retrying.\n' \
        "$PR" >&2
    fi
    if (( SECONDS >= deadline )); then
      break
    fi
    sleep "$POLL_SECONDS"
  done

  printf 'WARNING: PR #%s did not reach CLEAN within %ss; auto-merge stays armed.\n' \
    "$PR" "$MERGE_TIMEOUT_SECONDS" >&2
  return 0
}

dispatch_ci
enable_automerge
wait_for_run
publish_ci_success
merge_when_ready
