#!/usr/bin/env bash
# Tests for scripts/check-skip-ci-marker.sh and the shared marker vocabulary.
#
# The guard rejects workflow-skip markers in commit-message prose while
# allowing the deliberate subject-line placement the artifact commits use.
# GitHub matches the marker anywhere in the message (quoted or not), which
# is why the prose case is a silent CI skip, not a style problem.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

CHECK="./scripts/check-skip-ci-marker.sh"
MARKERS_FILE="scripts/lib/skip-markers.txt"
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

PASS=0
FAIL=0

check() {
    # check <name> <expected-exit> -- <message on stdin>
    local name="$1" expected="$2" message status
    shift 2
    message="$(cat)"
    status=0
    printf '%s\n' "$message" | "$CHECK" --stdin >/dev/null 2>&1 || status=$?
    if [[ "$status" -eq "$expected" ]]; then
        printf '  ✓ %s (exit %d)\n' "$name" "$status"
        PASS=$((PASS + 1))
    else
        printf '  ✗ %s: expected exit %d, got %d\n' "$name" "$expected" "$status" >&2
        printf '%s\n' "$message" >&2
        FAIL=$((FAIL + 1))
    fi
}

printf "Checking skip-marker guard semantics...\n"

check "clean message passes" 0 <<'EOF'
fix(ci): tighten the merge gate

Body prose without any marker mention.
EOF

check "subject-line marker is the deliberate pattern" 0 <<'EOF'
ci: update ci status artifacts [skip ci]

Body prose that mentions the artifact update.
EOF

check "body-prose marker is rejected" 1 <<'EOF'
fix(ci): tighten the merge gate

This PR removes [skip ci] from bot commits.
EOF

check "backticks do not neutralize the marker" 1 <<'EOF'
fix(ci): tighten the merge gate

The bots used to say `[skip ci]` in their subjects.
EOF

check "footer-line marker is rejected" 1 <<'EOF'
fix(ci): tighten the merge gate

Body prose.

Co-authored-by: Someone <someone@example.com>
[ci skip]
EOF

check "editor comment lines are ignored" 0 <<'EOF'
fix(ci): tighten the merge gate

# [skip ci]
EOF

check "marker in both subject and body is deliberate" 0 <<'EOF'
chore(status): refresh artifacts [skip ci]

The commit body repeats [skip ci] harmlessly.
EOF

# Every documented marker variant must be recognized in body prose.
while read -r marker; do
    [[ -z "$marker" ]] && continue
    check "body variant $marker rejected" 1 <<EOF
fix(ci): tighten the merge gate

Prose mentions $marker incidentally.
EOF
done < <(sed 's/#.*$//' "$MARKERS_FILE" | grep -v '^[[:space:]]*$')

# Case-insensitivity: GitHub matches markers case-insensitively.
check "case-variant body marker rejected" 1 <<'EOF'
fix(ci): tighten the merge gate

Prose mentions [Skip CI] incidentally.
EOF

# File mode (the commit-msg hook feeds message files).
MSG_FILE="$TMP_DIR/message.txt"
printf 'fix(ci): tighten the merge gate\n\nBody prose mentions [skip ci].\n' > "$MSG_FILE"
status=0
"$CHECK" "$MSG_FILE" >/dev/null 2>&1 || status=$?
if [[ "$status" -eq 1 ]]; then
    printf '  ✓ file mode rejects a prose marker (exit 1)\n'
    PASS=$((PASS + 1))
else
    printf '  ✗ file mode: expected exit 1, got %d\n' "$status" >&2
    FAIL=$((FAIL + 1))
fi

# Usage errors.
status=0
"$CHECK" >/dev/null 2>&1 || status=$?
if [[ "$status" -eq 2 ]]; then
    printf '  ✓ missing argument is a usage error (exit 2)\n'
    PASS=$((PASS + 1))
else
    printf '  ✗ missing argument: expected exit 2, got %d\n' "$status" >&2
    FAIL=$((FAIL + 1))
fi

status=0
"$CHECK" "$TMP_DIR/does-not-exist.txt" >/dev/null 2>&1 || status=$?
if [[ "$status" -eq 2 ]]; then
    printf '  ✓ missing file is a usage error (exit 2)\n'
    PASS=$((PASS + 1))
else
    printf '  ✗ missing file: expected exit 2, got %d\n' "$status" >&2
    FAIL=$((FAIL + 1))
fi

printf "skip-marker guard: %d passed, %d failed\n" "$PASS" "$FAIL"
[[ "$FAIL" -eq 0 ]] || exit 1

exit 0
