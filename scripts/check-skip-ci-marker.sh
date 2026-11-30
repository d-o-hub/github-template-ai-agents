#!/usr/bin/env bash
# Reject workflow-skip markers in commit-message prose.
#
# GitHub honors skip markers ANYWHERE in a commit message (subject, body or
# footer, quoted or not, even inside code spans) and skips every
# push-triggered workflow for that commit. A marker that appears only in
# body prose - typically someone describing marker semantics - therefore
# silently skips CI validation of the commit, and commitlint can never catch
# it: the skipped commit never reaches a lint run. This script checks the
# message while it still can be checked.
#
# The marker list lives in scripts/lib/skip-markers.txt and is shared with
# the commitlint rule in commitlint.config.cjs (skip-marker-confined-to-
# subject). Subject-line markers are the deliberate artifact-commit pattern
# ("ci: update ci status artifacts [skip ci]") and stay allowed: when the
# subject already carries a marker, the skip is intentional and body prose
# cannot make it worse.
#
# Usage:
#   check-skip-ci-marker.sh <message-file>    # first line = subject
#   check-skip-ci-marker.sh --stdin          # message on stdin
#   check-skip-ci-marker.sh --help
#
# Exit status: 0 = clean, or marker confined to the subject;
#              1 = skip marker found in prose outside the subject;
#              2 = usage error.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly REPO_ROOT
readonly MARKERS_FILE="$REPO_ROOT/scripts/lib/skip-markers.txt"

usage() {
    printf 'Usage: %s <message-file> | --stdin\n' "${BASH_SOURCE[0]##*/}" >&2
    exit 2
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    printf 'Reject workflow-skip markers in commit-message prose.\n'
    printf 'Subject-line markers are the deliberate artifact-commit pattern.\n'
    usage
fi

MODE=""
case "${1:-}" in
    --stdin) MODE="stdin" ;;
    "") usage ;;
    -*) printf 'Error: unknown option %s\n' "$1" >&2; usage ;;
    *) MODE="file" ;;
esac

if [[ ! -f "$MARKERS_FILE" ]]; then
    printf 'Error: marker list missing: %s\n' "$MARKERS_FILE" >&2
    exit 2
fi

if [[ "$MODE" == "stdin" ]]; then
    MESSAGE="$(cat)"
else
    if [[ ! -f "$1" ]]; then
        printf 'Error: message file not found: %s\n' "$1" >&2
        exit 2
    fi
    MESSAGE="$(cat "$1")"
fi

# Comments (lines starting with '#') are git's editor template, not prose.
SUBJECT="$(printf '%s\n' "$MESSAGE" | head -n 1)"
BODY="$(printf '%s\n' "$MESSAGE" | tail -n +2 | grep -v '^[[:space:]]*#' || true)"

has_marker() {
    # Fixed-string, case-insensitive containment against the shared list.
    local text="$1" marker
    ((${#MARKERS[@]} > 0)) || return 1
    for marker in "${MARKERS[@]}"; do
        if grep -qF -i -- "$marker" <<<"$text"; then
            FOUND_MARKER="$marker"
            return 0
        fi
    done
    return 1
}

# Shared vocabulary: one marker per line, '#' starts a comment.
mapfile -t MARKERS < <(sed 's/#.*$//' "$MARKERS_FILE" | grep -v '^[[:space:]]*$' || true)
readonly MARKERS

FOUND_MARKER=""
if has_marker "$SUBJECT"; then
    printf 'Skip marker in subject: deliberate skip, prose not checked.\n'
    exit 0
fi

if has_marker "$BODY"; then
    printf 'Error: workflow-skip marker %s found in message prose.\n' \
        "$FOUND_MARKER" >&2
    printf 'GitHub skips every push-triggered workflow for a commit whose\n' >&2
    printf 'message contains the marker anywhere, so this prose would silently\n' >&2
    printf 'skip CI validation of the commit. Rewrite the mention without the\n' >&2
    printf 'bracketed form (for example: skip ci marker), or put the marker in\n' >&2
    printf 'the subject line deliberately (the artifact-commit pattern).\n' >&2
    exit 1
fi

exit 0
