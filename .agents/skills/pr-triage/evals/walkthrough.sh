#!/usr/bin/env bash
# pr-triage walkthrough: exercises the deterministic skill scripts against a
# fake gh and a local git repo. Proves merge ordering, no-effect detection,
# check classification, thread listing/resolution, state upsert/clear, and the
# harness `pr no-effect` command. Leaves graded residue under the sandbox root.
set -euo pipefail

root="${DO_HARNESS_ROOT:?DO_HARNESS_ROOT required}"
skill="$root/.agents/skills/pr-triage"
# Grader fixtures come from the controller's copy of this skill, found through
# the script's own path: `evals/` is controller-owned and never mirrored into
# the workspace, so `$skill/evals/...` does not exist here.
grader="$(cd "$(dirname "$0")/.." && pwd)"

command -v jq >/dev/null 2>&1 || {
  echo "pr-triage evals require jq" >&2
  exit 1
}

# Fake gh on PATH; fixtures ship with the skill's grader copy.
mkdir -p "$root/bin"
cp "$grader/evals/fake_gh.sh" "$root/bin/gh"
chmod +x "$root/bin/gh"
export PATH="$root/bin:$PATH"
export FAKE_GH_FIXTURES="$grader/evals/fixtures"
# Fake do-harness on PATH; the no-effect wrapper delegates to it. Pin
# DO_HARNESS_BIN to the fake only for the no-effect runs below so the harness
# merge-impact report stays hermetic; later sections keep the real binary.
cp "$grader/evals/fake_do_harness.sh" "$root/bin/do-harness"
chmod +x "$root/bin/do-harness"

# Fixture repository with a change branch and an empty branch.
repo="$root/repo"
mkdir -p "$repo"
cd "$repo"
git init -q -b main
git config user.email "eval@example.com"
git config user.name "Eval"
printf 'one\n' > a.txt
git add a.txt
git commit -q -m base
git remote add origin "$repo"

git switch -q -c feature
printf 'two\n' > a.txt
git commit -qam change
git update-ref refs/pull/7/head feature
git update-ref refs/pull/9/head feature

git switch -q -c empty main
git commit -q --allow-empty -m empty
git update-ref refs/pull/8/head empty

# CI policy: the pass fixture's docs job is an allowlisted skip, and `required`
# is declared because a skip is only classifiable once the required set is
# known: with no declaration the classifier refuses to call a skipped check
# acceptable and reports UNKNOWN (exit 3) by design, which is what made this
# fixture grade as a failure instead of a pass.
mkdir -p "$repo/.git/pr-triage"
printf 'required = ["verify"]\nallow_skips = ["docs"]\n' \
  > "$repo/.git/pr-triage/checks-policy.toml"

# 1. Merge ordering: stacks first, oldest-first, drafts and hold excluded.
"$skill/scripts/list-prs.sh" > "$root/pr_list.tsv"
python3 - "$root/pr_list.tsv" "$root/pr_list_order.txt" <<'PY'
import sys

rows = [line.split("\t") for line in open(sys.argv[1]).read().splitlines() if line]
order = [row[0] for row in rows]
bases = [row[1] for row in rows]
assert order == ["2", "5", "1"], f"merge order: {order}"
assert bases == ["feature-a", "main", "main"], f"bases: {bases}"
open(sys.argv[2], "w").write(",".join(order))
PY

# 2. No-effect: the wrapper delegates to the harness merge-impact report. PR 7
# is a real tree change (has-effect); PR 8 is an empty commit with a verified
# base (no-effect). The fake harness is pinned via DO_HARNESS_BIN.
DO_HARNESS_BIN="$root/bin/do-harness" "$skill/scripts/no-effect.sh" 7 > "$root/no_effect_has.txt"
DO_HARNESS_BIN="$root/bin/do-harness" "$skill/scripts/no-effect.sh" 8 > "$root/no_effect_empty.txt"

# 2b. No-effect branch proof: every decision is driven by fake harness JSON.
# Each run records its TSV line and exit code; the missing-binary case runs in
# a clean PATH without the shim and proves no shell fallback remains.
no_effect_case() { # <mode> <pr> <residue>
  local mode="$1" pr="$2" residue="$3"
  set +e
  DO_HARNESS_BIN="$root/bin/do-harness" FAKE_DO_HARNESS_MODE="$mode" \
    "$skill/scripts/no-effect.sh" "$pr" \
    > "$root/$residue.out" 2> "$root/$residue.err"
  local code=$?
  set -e
  printf 'mode=%s exit=%s out=<%s>\n' "$mode" "$code" "$(tr -d '\n' < "$root/$residue.out")" \
    > "$root/$residue.summary"
}
no_effect_case tree-effect 7 no_effect_tree_effect
no_effect_case no-tree-effect 8 no_effect_no_tree_effect
no_effect_case unverified-base 7 no_effect_unverified_base
no_effect_case missing-oids 7 no_effect_missing_oids
no_effect_case unknown-verdict 7 no_effect_unknown_verdict
no_effect_case moved-head 7 no_effect_moved_oids
set +e
env -i PATH="/usr/bin:/bin" HOME="$HOME" "$skill/scripts/no-effect.sh" 7 \
  > "$root/no_effect_missing_bin.out" 2> "$root/no_effect_missing_bin.err"
no_effect_missing_bin_exit=$?
set -e
printf 'exit=%s out=<%s>\n' "$no_effect_missing_bin_exit" \
  "$(tr -d '\n' < "$root/no_effect_missing_bin.out")" \
  > "$root/no_effect_missing_bin.summary"

# 3. Check classification exits 0/1/2 for pass/fail/pending.
set +e
FAKE_GH_CHECKS=pass "$skill/scripts/checks.sh" 9 > "$root/checks_pass.out"
pass_exit=$?
FAKE_GH_CHECKS=fail "$skill/scripts/checks.sh" 9 > "$root/checks_fail.out"
fail_exit=$?
FAKE_GH_CHECKS=pending "$skill/scripts/checks.sh" 9 > "$root/checks_pending.out"
pending_exit=$?
FAKE_GH_CHECKS=empty "$skill/scripts/checks.sh" 9 > "$root/checks_unknown.out"
unknown_exit=$?
set -e
printf 'pass_exit=%s\nfail_exit=%s\npending_exit=%s\nunknown_exit=%s\n' \
  "$pass_exit" "$fail_exit" "$pending_exit" "$unknown_exit" > "$root/checks_summary.txt"

# 4. Conversations: list unresolved threads and resolve one.
"$skill/scripts/threads.sh" list 9 > "$root/threads.tsv"
"$skill/scripts/threads.sh" resolve T_1 > "$root/thread_resolve.txt"

# 5. State helpers: upsert, read, clear.
"$skill/scripts/state.sh" set 42 abc def merged >/dev/null
"$skill/scripts/state.sh" get 42 > "$root/state_get.txt"
"$skill/scripts/state.sh" clear 42
if [ -z "$("$skill/scripts/state.sh" get 42)" ]; then
  echo cleared > "$root/state_cleared.txt"
fi

# 5b. Bounded waits: `checks.sh --wait` and `post-merge.sh` classify
# pass/fail/pending/not-yet-registered without unbounded sleeps.
set +e
FAKE_GH_CHECKS=pending "$skill/scripts/checks.sh" 9 --wait 1 > "$root/checks_wait.out"
checks_wait_exit=$?
FAKE_GH_RUNS=pass "$skill/scripts/post-merge.sh" 7 > "$root/post_merge_pass.out"
post_merge_pass_exit=$?
FAKE_GH_RUNS=fail "$skill/scripts/post-merge.sh" 7 > "$root/post_merge_fail.out"
post_merge_fail_exit=$?
FAKE_GH_RUNS=pending "$skill/scripts/post-merge.sh" 7 1 > "$root/post_merge_pending.out"
post_merge_pending_exit=$?
FAKE_GH_RUNS=none "$skill/scripts/post-merge.sh" 7 1 > "$root/post_merge_none.out"
post_merge_none_exit=$?
set -e
printf 'checks_wait_exit=%s\npost_merge_pass_exit=%s\npost_merge_fail_exit=%s\npost_merge_pending_exit=%s\npost_merge_none_exit=%s\n' \
  "$checks_wait_exit" "$post_merge_pass_exit" "$post_merge_fail_exit" "$post_merge_pending_exit" "$post_merge_none_exit" \
  > "$root/wait_summary.txt"

# 5c. Retry helper: transient HTTP 502 replays until success; a deterministic
# API failure returns after exactly one attempt with its exit code. Attempt
# counts travel through RETRY_COUNTER in the environment.
export RETRY_COUNTER="$root/retry_counter"
rm -f "$RETRY_COUNTER"
cat > "$root/bin/flaky" <<'EOF'
#!/bin/sh
n=$(cat "$RETRY_COUNTER" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$RETRY_COUNTER"
if [ "$n" -lt 3 ]; then echo "HTTP 502: 502 Bad Gateway" >&2; exit 1; fi
echo created
EOF
chmod +x "$root/bin/flaky"
cat > "$root/bin/deterministic" <<'EOF'
#!/bin/sh
n=$(cat "$RETRY_COUNTER" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$RETRY_COUNTER"
echo "GraphQL: Projects (classic) is being deprecated" >&2
exit 1
EOF
chmod +x "$root/bin/deterministic"
set +e
"$skill/scripts/retry.sh" --attempts 5 --delay 0 -- flaky > "$root/retry_flaky.out" 2> "$root/retry_flaky.err"
flaky_exit=$?
flaky_runs=$(cat "$RETRY_COUNTER")
rm -f "$RETRY_COUNTER"
"$skill/scripts/retry.sh" --attempts 5 --delay 0 -- deterministic > "$root/retry_det.out" 2> "$root/retry_det.err"
det_exit=$?
det_runs=$(cat "$RETRY_COUNTER" 2>/dev/null || echo 0)
set -e
printf 'flaky_exit=%s\nflaky_out=%s\nflaky_runs=%s\ndet_exit=%s\ndet_runs=%s\n' \
  "$flaky_exit" "$(cat "$root/retry_flaky.out")" "$flaky_runs" "$det_exit" "$det_runs" \
  > "$root/retry_summary.txt"

# 5d. Auto-merge guard: a pre-armed request is detected (exit 1 proves the
# caller must act), disarmed through --disable-auto, and then reads clean.
export FAKE_GH_AUTO_MERGE=armed
export FAKE_GH_AUTO_MERGE_LOG="$root/auto_merge_disable.log"
rm -f "$FAKE_GH_AUTO_MERGE_LOG"
set +e
"$skill/scripts/auto-merge.sh" 9 > "$root/auto_merge_armed.out"
auto_merge_armed_exit=$?
set -e
"$skill/scripts/auto-merge.sh" 9 --disable > "$root/auto_merge_disabled.out"
"$skill/scripts/auto-merge.sh" 9 > "$root/auto_merge_after.out"
printf 'armed_exit=%s\n' "$auto_merge_armed_exit" > "$root/auto_merge_summary.txt"
unset FAKE_GH_AUTO_MERGE FAKE_GH_AUTO_MERGE_LOG

# 5e. Merge boundary: `merge.sh PR REPORT` consumes the typed authorization
# receipt. A fake `do-harness` emits the report, so each branch is exercised
# hermetically; the merge itself is recorded, never performed.
mkdir -p "$root/fake-bin"
cat > "$root/fake-bin/do-harness" <<'FAKE_DH'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "${FAKE_DH_LOG:?}"
cat "${FAKE_DH_REPORT:?}"
exit "${FAKE_DH_EXIT:-0}"
FAKE_DH
chmod +x "$root/fake-bin/do-harness"

write_report() { # $1=path $2=decision $3=head
  head="${3:-$(git -C "$repo" rev-parse refs/pull/9/head)}"
  jq -n --arg decision "$2" --arg head "$head" '
    {schema_version: 1, collectionComplete: true, ready: ($decision == "MERGE_ALLOWED"),
     merge_state: {status: "CLEAN", mergeable: "MERGEABLE", auto_merge: false},
     checks: {total: 1, passed: 1, failed: [], cancelled: [], pending: [], skipped: 0,
              incomplete: false, verdict: "PASS", headSha: $head, unknown: [], entries: [], blockers: []},
     conversations: {unresolved_threads: [], actionable_comments: [], needs_triage: [], complete: true},
     codecov: null, findings: {total: 0},
     blockers: [],
     authorization: {schema_version: 2, decision: $decision, reasons: [{code: "test", message: "fixture"}],
       receipt: (if $decision == "MERGE_ALLOWED" then
         {schema_version: 2, pr: 9, issued_at_unix: 0, expires_at_unix: 60, generation_seconds: 0,
          snapshot_sha256: "x",
          base_ref_name: "main", base_ref_oid: "1111111111111111111111111111111111111111",
          head_ref_name: "feature", head_ref_oid: $head, state: "OPEN", is_draft: false, labels: [],
          mergeable: "MERGEABLE", merge_state_status: "CLEAN", auto_merge: false, review_decision: null,
          checks_sha256: "x", conversations_sha256: "x", findings_sha256: "x", policy_revision: "x",
          ancestry: "ahead", ancestry_base_commit: "1111111111111111111111111111111111111111",
          ancestry_merge_base: "1111111111111111111111111111111111111111"}
       else null end)}}' > "$1"
}

real_dh="${DO_HARNESS_BIN:-}"
export DO_HARNESS_BIN="$root/fake-bin/do-harness"
export FAKE_DH_LOG="$root/merge_calls.log"
: > "$FAKE_DH_LOG"
export FAKE_GH_MERGE_LOG="$root/merge_gh.log"
: > "$FAKE_GH_MERGE_LOG"

declare -A merge_exit=()
blocked_case() { # $1=name $2=decision
  write_report "$root/receipt_$1.json" "$2"
  export FAKE_DH_REPORT="$root/receipt_$1.json"
  set +e
  "$skill/scripts/merge.sh" 9 "$root/receipt_$1.json" > "$root/merge_$1.out" 2>&1
  merge_exit[$1]=$?
  set -e
}

for blocked_name in draft hold closed unmergeable behind; do
  blocked_case "$blocked_name" BLOCKED
done

# Unjudgeable: the binary exits 2, and a malformed report is rejected locally.
write_report "$root/receipt_unknown.json" UNKNOWN
export FAKE_DH_REPORT="$root/receipt_unknown.json"
export FAKE_DH_EXIT=2
set +e
"$skill/scripts/merge.sh" 9 "$root/receipt_unknown.json" > "$root/merge_missing_field.out" 2>&1
merge_missing_field_exit=$?
set -e
unset FAKE_DH_EXIT

printf 'not a report
' > "$root/receipt_malformed.json"
export FAKE_DH_REPORT="$root/receipt_malformed.json"
set +e
"$skill/scripts/merge.sh" 9 "$root/receipt_malformed.json" > "$root/merge_malformed.out" 2>&1
merge_malformed_exit=$?
set -e

# No binary at all is exit 3, never a merge.
set +e
DO_HARNESS_BIN=/nonexistent/do-harness PATH=/usr/bin:/bin \
  "$skill/scripts/merge.sh" 9 "$root/receipt_draft.json" > "$root/merge_nobin.out" 2>&1
merge_nobin_exit=$?
set -e

# A receipt that expires during revalidation is exit 2 with the expiry named,
# never a merge.
write_report "$root/receipt_expired.json" UNKNOWN
jq '.authorization.reasons = [{code: "receipt_expired", message: "fixture expiry"}]' \
  "$root/receipt_expired.json" > "$root/receipt_expired.tmp"
mv "$root/receipt_expired.tmp" "$root/receipt_expired.json"
export FAKE_DH_REPORT="$root/receipt_expired.json"
export FAKE_DH_EXIT=2
set +e
"$skill/scripts/merge.sh" 9 "$root/receipt_expired.json" > "$root/merge_expired.out" 2>&1
merge_expired_exit=$?
set -e
unset FAKE_DH_EXIT

# Movement after the receipt: the one live read must refuse an advanced base,
# a retarget that points at the same commit, an omitted base field and a moved
# head, so the valid case below stays the only merge.
write_report "$root/receipt_ok.json" MERGE_ALLOWED
export FAKE_DH_REPORT="$root/receipt_ok.json"
movement_case() { # $1=name, then VAR=value overrides for the live snapshot
  local name="$1"
  shift
  set +e
  env "$@" "$skill/scripts/merge.sh" 9 "$root/receipt_ok.json" > "$root/merge_$name.out" 2>&1
  local code=$?
  set -e
  merge_exit[$name]=$code
}
movement_case advanced_base FAKE_GH_PR_BASE_OID=2222222222222222222222222222222222222222
movement_case retargeted_base FAKE_GH_PR_BASE_NAME=release
movement_case omitted_base_sha FAKE_GH_PR_OMIT=baseRefOid
movement_case omitted_base FAKE_GH_PR_OMIT=baseRefName
movement_case moved_head FAKE_GH_PR_HEAD_OID=ffffffffffffffffffffffffffffffffffffffff

# The valid case is the only one that issues the pinned merge.
set +e
"$skill/scripts/merge.sh" 9 "$root/receipt_ok.json" > "$root/merge_ok.out" 2>&1
merge_ok_exit=$?
set -e

printf 'draft_exit=%s\nhold_exit=%s\nclosed_exit=%s\nunmergeable_exit=%s\nbehind_exit=%s\nmissing_field_exit=%s\nmalformed_exit=%s\nnobin_exit=%s\nexpired_exit=%s\nadvanced_base_exit=%s\nretargeted_base_exit=%s\nomitted_base_sha_exit=%s\nomitted_base_exit=%s\nmoved_head_exit=%s\nok_exit=%s\n' \
  "${merge_exit[draft]}" "${merge_exit[hold]}" "${merge_exit[closed]}" \
  "${merge_exit[unmergeable]}" "${merge_exit[behind]}" \
  "$merge_missing_field_exit" "$merge_malformed_exit" "$merge_nobin_exit" \
  "$merge_expired_exit" "${merge_exit[advanced_base]}" "${merge_exit[retargeted_base]}" \
  "${merge_exit[omitted_base_sha]}" "${merge_exit[omitted_base]}" "${merge_exit[moved_head]}" \
  "$merge_ok_exit" > "$root/merge_summary.txt"
printf 'gh_merge_calls=%s\n' "$(grep -c 'pr merge' "$FAKE_GH_MERGE_LOG" || true)" >> "$root/merge_summary.txt"
printf 'pinned=%s\n' "$(grep -o -- '--match-head-commit [0-9a-f]*' "$FAKE_GH_MERGE_LOG" | head -1 || true)" >> "$root/merge_summary.txt"
unset FAKE_DH_REPORT FAKE_DH_LOG
export DO_HARNESS_BIN="$real_dh"

# 5f. Webhook fast path: a real receiver answers /health, persists signed
# deliveries (rejecting unsigned ones), wakes long-polls, and drives the wait
# scripts with events instead of sleeps; an unreachable receiver falls back to
# polling. Node and curl are required for this section (present in CI).
command -v node >/dev/null 2>&1 || {
  echo "pr-triage evals require node for the webhook fast path" >&2
  exit 1
}
command -v curl >/dev/null 2>&1 || {
  echo "pr-triage evals require curl for the webhook fast path" >&2
  exit 1
}

webhook_root="$root/webhook"
mkdir -p "$webhook_root"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
node "$skill/scripts/webhook-receiver.mjs" --port "$port" \
  --events "$webhook_root/events.jsonl" --secret evalsecret \
  > "$webhook_root/receiver.out" 2> "$webhook_root/receiver.err" &
receiver_pid=$!
trap 'kill "$receiver_pid" 2>/dev/null || true' EXIT

up=""
for _ in $(seq 1 50); do
  if [ "$(curl -s --max-time 1 "http://127.0.0.1:$port/health")" = "ok" ]; then
    up=1
    break
  fi
  sleep 0.1
done
if [ -z "$up" ]; then
  echo "webhook receiver failed to become healthy" >&2
  cat "$webhook_root/receiver.err" >&2
  exit 1
fi
events_url="http://127.0.0.1:$port"
health_status=$(curl -s -o /dev/null -w '%{http_code}' "$events_url/health")

check_payload='{"action":"completed","check_run":{"id":7,"name":"CI","conclusion":"success","check_suite":{"head_sha":"abc","pull_requests":[{"number":9}]}}}'
sign() {
  printf '%s' "$1" | python3 -c 'import hmac,hashlib,sys; print("sha256="+hmac.new(b"evalsecret", sys.stdin.buffer.read(), hashlib.sha256).hexdigest())'
}
woke_value() {
  case "$1" in
    *'"woke":true'*) printf 'true' ;;
    *'"woke":false'*) printf 'false' ;;
    *) printf 'unknown' ;;
  esac
}

signed_status=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$events_url/events" \
  -H "X-GitHub-Event: check_run" -H "X-Hub-Signature-256: $(sign "$check_payload")" -d "$check_payload")
unsigned_status=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$events_url/events" \
  -H "X-GitHub-Event: check_run" -d "$check_payload")
event_lines=$(wc -l < "$webhook_root/events.jsonl" | tr -d ' ')

# Idle wait (cursor past the one persisted event) times out without a wake; a
# wait started first is then woken by a matching signed delivery.
wait_idle_woke=$(woke_value "$(curl -s "$events_url/wait?since=1&timeout=1")")
curl -s "$events_url/wait?since=1&timeout=5" > "$webhook_root/wait_wake.json" &
wait_pid=$!
sleep 0.5
curl -s -o /dev/null -X POST "$events_url/events" \
  -H "X-GitHub-Event: check_run" -H "X-Hub-Signature-256: $(sign "$check_payload")" -d "$check_payload"
wait "$wait_pid"
wait_wake_woke=$(woke_value "$(cat "$webhook_root/wait_wake.json")")

# Event-driven wait: pending first, then a signed delivery wakes the wait and
# the re-classification sees pass; stderr must show the wake, not a fallback.
export FAKE_GH_SEQ_FILE="$root/fake_gh_sequence.state"
rm -f "$FAKE_GH_SEQ_FILE"
checks_event_start=$(python3 -c 'import time; print(int(time.time()*1000))')
set +e
FAKE_GH_CHECKS_SEQUENCE=pending,pass "$skill/scripts/checks.sh" 9 --wait 20 --events-url "$events_url" \
  > "$webhook_root/checks_event.out" 2> "$root/webhook_checks_event.err" &
checks_event_pid=$!
sleep 0.5
curl -s -o /dev/null -X POST "$events_url/events" \
  -H "X-GitHub-Event: check_run" -H "X-Hub-Signature-256: $(sign "$check_payload")" -d "$check_payload"
wait "$checks_event_pid"
checks_event_exit=$?
set -e
checks_event_elapsed_ms=$(( $(python3 -c 'import time; print(int(time.time()*1000))') - checks_event_start ))
checks_event_summary=$(awk -F'\t' '$1 == "summary" { print $2 }' "$webhook_root/checks_event.out")
if grep -q 'falling back' "$root/webhook_checks_event.err"; then
  echo "checks.sh fell back to polling during the event-driven run" >&2
  cat "$root/webhook_checks_event.err" >&2
  exit 1
fi

# Unreachable receiver: the same pending-then-pass sequence still finishes by
# polling, and post-merge.sh is unaffected.
rm -f "$FAKE_GH_SEQ_FILE"
set +e
FAKE_GH_CHECKS_SEQUENCE=pending,pass "$skill/scripts/checks.sh" 9 --wait 5 --events-url "http://127.0.0.1:9" \
  > "$webhook_root/checks_fallback.out" 2> "$root/webhook_checks_fallback.err"
checks_fallback_exit=$?
FAKE_GH_RUNS=pass "$skill/scripts/post-merge.sh" 7 --events-url "$events_url" \
  > "$webhook_root/post_merge_event.out" 2> "$webhook_root/post_merge_event.err"
post_merge_event_exit=$?
set -e
checks_fallback_summary=$(awk -F'\t' '$1 == "summary" { print $2 }' "$webhook_root/checks_fallback.out")

kill -TERM "$receiver_pid" 2>/dev/null || true
wait "$receiver_pid" 2>/dev/null || true
trap - EXIT

cat > "$root/webhook_summary.txt" <<EOF
health_status=$health_status
signed_status=$signed_status
unsigned_status=$unsigned_status
event_lines=$event_lines
wait_idle_woke=$wait_idle_woke
wait_wake_woke=$wait_wake_woke
checks_event_exit=$checks_event_exit
checks_event_summary=$checks_event_summary
checks_event_elapsed_ms=$checks_event_elapsed_ms
checks_fallback_exit=$checks_fallback_exit
checks_fallback_summary=$checks_fallback_summary
post_merge_event_exit=$post_merge_event_exit
EOF

# 5g. Semantic router: drive the optional typed router wrapper against a
# hermetic fake provider. Every scenario writes residue under $root so the
# policy (fallbacks, schema rejection, uncertainty escalation, head-bound cache,
# zero-effect bypass, and diff text that must never be executed) is graded.
unset PR_TRIAGE_ROUTER
unset PR_TRIAGE_CONFIDENCE_THRESHOLD
unset PR_TRIAGE_ROUTER_TIMEOUT

cat > "$root/bin/fake-router" <<'ROUTER'
#!/usr/bin/env bash
# Deterministic router stub: reads one JSON object on stdin and emits the
# judgment named by FAKE_ROUTER_MODE. Each invocation appends to
# FAKE_ROUTER_COUNTER so the walkthrough can observe cache and bypass paths.
set -euo pipefail
cat >/dev/null
if [ -n "${FAKE_ROUTER_COUNTER:-}" ]; then
  printf 'call\n' >> "$FAKE_ROUTER_COUNTER"
fi
case "${FAKE_ROUTER_MODE:?FAKE_ROUTER_MODE required}" in
  docs-cheap)
    printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":0.95},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  api-deep)
    printf '%s\n' '{"schema_version":1,"change_kind":"public-api","behavior_change":{"answer":"yes","confidence":0.95},"public_contract_change":{"answer":"yes","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  security-deep)
    printf '%s\n' '{"schema_version":1,"change_kind":"security","behavior_change":{"answer":"yes","confidence":0.95},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"yes","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  low-confidence)
    printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":0.60},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.60}'
    ;;
  malformed)
    printf 'this is not json\n'
    ;;
  bad-schema)
    printf '%s\n' '{"schema_version":1,"change_kind":"prose","behavior_change":{"answer":"no","confidence":0.95},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  out-of-range)
    printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":1.5},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  missing-fields)
    printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":0.95},"public_contract_change":{"answer":"no","confidence":0.98},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  misleading)
    printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":0.95},"public_contract_change":{"answer":"yes","confidence":0.99},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
    ;;
  *)
    printf 'unknown FAKE_ROUTER_MODE: %s\n' "$FAKE_ROUTER_MODE" >&2
    exit 1
    ;;
esac
ROUTER
chmod 0755 "$root/bin/fake-router"

# Router fixture repo. The gate policy proves `src/generated/**` mechanical, so
# a branch that rewrites the generated file *and* one unproven source line has a
# residual smaller than its raw diff (`reduced`), while a branch that touches
# only the unproven line does not (the serialized residual is larger than the
# diff). Distinct branches give every scenario a distinct head sha, so the
# head-bound route cache cannot cross-serve one scenario's decision to the next.
router_repo="$root/router_repo"
mkdir -p "$router_repo/src/generated"
cd "$router_repo"
git init -q -b main
git config user.email "eval@example.com"
git config user.name "Eval"
mkdir -p .github
printf '[proof]\nmechanical = ["src/generated/**"]\n' > .github/pr-gate.toml
seq 1 200 | sed 's/^/generated line /' > src/generated/bulk.txt
printf 'alpha\nbeta\ngamma\n' > src/real.txt
python3 - <<'PY'
lines = [f'{{"key_{i}": "va\\"lue \\\\ with \\"quotes\\"", "n": {i}}}' for i in range(60)]
open('src/config.json', 'w').write('\n'.join(lines) + '\n')
PY
git add .
git commit -q -m base

# Rewrites the proven generated file (dropped from the residual) plus one
# unproven source line (kept), leaving a residual smaller than the raw diff.
make_routed_change() {
  seq 201 400 | sed 's/^/generated line /' > src/generated/bulk.txt
  printf 'changed\n' >> src/real.txt
  git add src/generated/bulk.txt src/real.txt
  git commit -qm routed
}

# The malicious payload carries text that would create a file or delete the
# sandbox root if any code path ever interpreted diff content as a command.
git switch -qc malicious main
cat > src/payload.txt <<'PAYLOAD'
$(touch __SANDBOX_ROOT__/pwned)
; rm -rf __SANDBOX_ROOT__
PAYLOAD
sed -i "s|__SANDBOX_ROOT__|$root|g" src/payload.txt
git add src/payload.txt
git commit -qm malicious

# No-go branch: escaping-heavy JSON makes the serialized residual larger than
# the raw diff, so the wrapper must select the raw diff instead.
git switch -qc no_go main
python3 - <<'PY'
lines = [f'{{"key_{i}": "CHANGED \\"value\\" \\\\ more", "n": {i}}}' for i in range(60)]
open('src/config.json', 'w').write('\n'.join(lines) + '\n')
PY
git commit -qam no-go

# Do-nothing branch: an empty commit has no diff at all.
git switch -qc empty main
git commit -q --allow-empty -m empty

# Per-judgment branches; each name mirrors the FAKE_ROUTER_MODE it exercises.
for spec in docs-cheap api-deep security-deep low-confidence malformed bad-schema out-of-range missing-fields misleading; do
  git switch -qc "case-$spec" main
  make_routed_change
done

# Cache branch: a routed change whose content a later empty commit leaves intact.
git switch -qc cache-case main
make_routed_change

router_counter="$root/router_calls"
route() {  # <residue-case> <FAKE_ROUTER_MODE> <head>
  local case_name="$1" mode="$2" head="$3"
  FAKE_ROUTER_MODE="$mode" FAKE_ROUTER_COUNTER="$router_counter" \
    DO_HARNESS_BIN="$DO_HARNESS_BIN" PR_TRIAGE_ROUTER="$root/bin/fake-router" \
    "$skill/scripts/semantic-route.sh" --base main --head "$head" \
    > "$root/route_${case_name}.json" 2> "$root/route_${case_name}.err" || true
}

# Unconfigured and non-executable routers never reach a provider.
DO_HARNESS_BIN="$DO_HARNESS_BIN" \
  "$skill/scripts/semantic-route.sh" --base main --head case-docs-cheap \
  > "$root/route_unset.json" 2> "$root/route_unset.err" || true
DO_HARNESS_BIN="$DO_HARNESS_BIN" PR_TRIAGE_ROUTER="$root/bin/absent-router" \
  "$skill/scripts/semantic-route.sh" --base main --head case-docs-cheap \
  > "$root/route_missing.json" 2> "$root/route_missing.err" || true

# Schema rejections: malformed JSON, unknown enum, out-of-range confidence,
# below-threshold confidence, and a missing required subfield.
route malformed malformed case-malformed
route bad_schema bad-schema case-bad-schema
route out_of_range out-of-range case-out-of-range
route low_confidence low-confidence case-low-confidence
route missing_fields missing-fields case-missing-fields

# Valid judgments. `misleading` claims docs but asserts a public contract
# change, so the atomic answer wins and the route is deep.
route docs_cheap docs-cheap case-docs-cheap
route api_deep api-deep case-api-deep
route security_deep security-deep case-security-deep
route misleading misleading case-misleading

# The no-go case reviews the raw diff rather than a residual.
route no_go docs-cheap no_go

# Cache identity: an unchanged head reuses the decision; advancing the head
# re-invokes the provider.
: > "$router_counter"
route cache_first docs-cheap cache-case
cache_first_calls=$(wc -l < "$router_counter" | tr -d ' ')
route cache_second docs-cheap cache-case
cache_second_calls=$(wc -l < "$router_counter" | tr -d ' ')
git commit -q --allow-empty -m advance
route cache_third docs-cheap cache-case
cache_third_calls=$(wc -l < "$router_counter" | tr -d ' ')
cache_cached=no
cache_reinvoked=no
[ "$cache_second_calls" -eq "$cache_first_calls" ] && cache_cached=yes
[ "$cache_third_calls" -gt "$cache_second_calls" ] && cache_reinvoked=yes
printf 'cache_first_calls=%s\ncache_second_calls=%s\ncache_third_calls=%s\ncache_cached=%s\ncache_reinvoked=%s\n' \
  "$cache_first_calls" "$cache_second_calls" "$cache_third_calls" "$cache_cached" "$cache_reinvoked" \
  > "$root/route_summary.txt"

# Diff text stays data: routing the malicious payload executes nothing.
rm -f "$root/pwned"
route malicious docs-cheap malicious
if [ -e "$root/pwned" ]; then
  printf 'executed\n' > "$root/route_malicious.txt"
else
  printf 'not-executed\n' > "$root/route_malicious.txt"
fi

# Timeout: a provider that outlives the bound fails toward depth.
cat > "$root/bin/fake-router-slow" <<'SLOW'
#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
sleep 5
printf '%s\n' '{"schema_version":1,"change_kind":"docs","behavior_change":{"answer":"no","confidence":0.95},"public_contract_change":{"answer":"no","confidence":0.98},"security_sensitive":{"answer":"no","confidence":0.99},"needs_repository_context":{"answer":"no","confidence":0.90},"confidence":0.95}'
SLOW
chmod 0755 "$root/bin/fake-router-slow"
FAKE_ROUTER_MODE=docs-cheap DO_HARNESS_BIN="$DO_HARNESS_BIN" \
  PR_TRIAGE_ROUTER="$root/bin/fake-router-slow" PR_TRIAGE_ROUTER_TIMEOUT=1 \
  "$skill/scripts/semantic-route.sh" --base main --head case-docs-cheap \
  > "$root/route_timeout.json" 2> "$root/route_timeout.err" || true

# Zero-effect: an empty diff bypasses the provider entirely.
: > "$router_counter"
route no_effect docs-cheap empty
zero_calls=$(wc -l < "$router_counter" | tr -d ' ')
printf 'provider_calls=%s\n' "$zero_calls" > "$root/route_zero_calls.txt"

git switch -q main
cd "$root"

# 5h. Cross-cutting caller checks: pin base and head as immutable commit IDs
# and search each tree with `git grep <pattern> <commit-id> --`. Proves the
# review-contract procedure finds a stale consumer on the PR head even when
# the base branch is checked out, and that a corrected import produces no
# blocking finding.
cc_repo="$root/cc_repo"
mkdir -p "$cc_repo"
cd "$cc_repo"
git init -q -b main
git config user.email "eval@example.com"
git config user.name "Eval"

# Base: api.ts exports parseOld.
printf 'export function parseOld(s: string) { return s; }\n' > api.ts
git add api.ts
git commit -q -m base
base_oid=$(git rev-parse HEAD)

# Feature: rename parseOld to parseNew and add a stale consumer importing parseOld.
git switch -qc feature
printf 'export function parseNew(s: string) { return s; }\n' > api.ts
printf 'import { parseOld } from "./api";\nexport const x = parseOld("a");\n' > consumer.ts
git add api.ts consumer.ts
git commit -q -m "rename parseOld to parseNew"
head_oid=$(git rev-parse HEAD)

# Switch back to main (base checked out) — the working tree no longer has consumer.ts.
git switch -q main

# Plain git grep on the working tree (base) finds only api.ts, missing the stale consumer.
git grep -nF -e parseOld > "$root/cc_worktree_grep.txt" || true

# Tree-pinned grep on the head finds the stale consumer.
git grep -nF -e parseOld "$head_oid" -- > "$root/cc_head_grep.txt" || true

# Tree-pinned grep on the base finds only the declaration.
git grep -nF -e parseOld "$base_oid" -- > "$root/cc_base_grep.txt" || true

# Object availability check.
git cat-file -t "$head_oid" > "$root/cc_cat_file.txt"

# A corrected import on the head (parseOld -> parseNew) produces no stale reference.
git switch -q feature
printf 'export function parseNew(s: string) { return s; }\n' > api.ts
printf 'import { parseNew } from "./api";\nexport const x = parseNew("a");\n' > consumer.ts
git add api.ts consumer.ts
git commit -q -m "fix consumer import"
fixed_oid=$(git rev-parse HEAD)
git switch -q main
git grep -nF -e parseOld "$fixed_oid" -- > "$root/cc_fixed_grep.txt" || true

# An unrelated same-name export in a different file produces no blocking finding
# when the match is inspected (it is a declaration, not a consumer of the renamed symbol).
printf 'export function parseOld(s: number) { return s; }\n' > other.ts
git add other.ts
git commit -q -m "unrelated same-name export"
unrelated_oid=$(git rev-parse HEAD)
git switch -q main
git grep -nF -e parseOld "$unrelated_oid" -- > "$root/cc_unrelated_grep.txt" || true

# Missing head object produces an explicit coverage limitation (cat-file fails).
set +e
git cat-file -t "0000000000000000000000000000000000000000" > "$root/cc_missing_obj.out" 2> "$root/cc_missing_obj.err"
cc_missing_exit=$?
set -e

# Record the working tree is unchanged (still on main, no modifications).
git rev-parse --abbrev-ref HEAD > "$root/cc_current_branch.txt"
git status --porcelain > "$root/cc_status.txt"

printf 'base_oid=%s\nhead_oid=%s\nfixed_oid=%s\nunrelated_oid=%s\ncc_missing_exit=%s\n' \
  "$base_oid" "$head_oid" "$fixed_oid" "$unrelated_oid" "$cc_missing_exit" \
  > "$root/cc_summary.txt"

cd "$root"

# 6. Harness command: a git repo at the sandbox root for `cli:` assertions.
cd "$root"
git init -q "$root"
git config user.email "eval@example.com"
git config user.name "Eval"
printf 'x\n' > root_file.txt
git add root_file.txt
git commit -q -m root

# 7. Negative case: out-of-scope requests never touch PR machinery.
cat > "$root/pr_negative.txt" << 'TXT'
out-of-scope: non-PR requests never touch the sweep, merge, or thread machinery
TXT
