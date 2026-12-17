#!/usr/bin/env bash
# skill-pin-diff.sh — dry-run three-way comparison for a pinned shared skill.
#
# A downstream project that pins a shared skill from an upstream repository
# needs to know, before touching anything, what an upstream update would do to
# its local copy: which files would be added, which local edits would be kept,
# and which files conflict. This script answers that question and writes
# nothing. It never copies, deletes or resolves anything.
#
# Inputs are three directories:
#
#   --old-upstream  the upstream tree at the revision currently pinned
#   --local         the adopter's current copy of the skill
#   --new-upstream  the upstream tree at the revision under consideration
#
# Usage:
#   ./scripts/skill-pin-diff.sh --old-upstream DIR --local DIR --new-upstream DIR
#   ./scripts/skill-pin-diff.sh --skill pr-triage --format json ...
#
# Statuses (one line per path, tab separated):
#
#   add                  new file in the proposed upstream tree
#   upstream-change      upstream changed the file; the local copy still matches
#   already-updated      local copy already carries the proposed upstream bytes
#   local-edit           only the adopter changed the file; kept as is
#   local-only           file exists only in the adopter's copy; kept as is
#   unknown-to-upstream  file exists in both upstream revisions, not locally
#   upstream-delete      upstream dropped the file; local copy unmodified
#   delete-vs-local-edit upstream dropped a file the adopter edited; keep local
#   conflict             local and upstream both changed the file; review both
#   unchanged            all three revisions agree
#
# Exit codes:
#   0  nothing to review (only unchanged/local-edit/local-only/already-updated)
#   1  review required (any add/upstream-change/upstream-delete/conflict/...)
#   2  usage or input error
#
# A missing directory is an error: a mistyped path must not be read as an empty
# tree. Placeholder files (.gitkeep, .DS_Store) are ignored so a fixture can keep
# an otherwise empty directory under version control.

set -uo pipefail

readonly EXIT_OK=0
readonly EXIT_REVIEW=1
readonly EXIT_USAGE=2

readonly USAGE='usage: skill-pin-diff.sh --old-upstream DIR --local DIR --new-upstream DIR [--skill NAME] [--format text|json]'
readonly ABSENT='-'
readonly ACTION_STATUSES=' add upstream-change upstream-delete delete-vs-local-edit conflict unknown-to-upstream '
readonly STATUS_ORDER='add upstream-change already-updated local-edit local-only unknown-to-upstream upstream-delete delete-vs-local-edit conflict unchanged'

old_upstream=""
local_tree=""
new_upstream=""
skill_name=""
format="text"

die_usage() {
    printf 'skill-pin-diff: %s\n%s\n' "$1" "$USAGE" >&2
    exit "$EXIT_USAGE"
}

require_value() {
    if (( $# < 2 )); then
        die_usage "missing value for $1"
    fi
}

while (( $# > 0 )); do
    case "$1" in
        --old-upstream)
            require_value "$@"
            old_upstream="$2"
            shift 2
            ;;
        --local)
            require_value "$@"
            local_tree="$2"
            shift 2
            ;;
        --new-upstream)
            require_value "$@"
            new_upstream="$2"
            shift 2
            ;;
        --skill)
            require_value "$@"
            skill_name="$2"
            shift 2
            ;;
        --format)
            require_value "$@"
            format="$2"
            shift 2
            ;;
        -h|--help)
            printf '%s\n' "$USAGE"
            exit "$EXIT_OK"
            ;;
        *)
            die_usage "unknown argument: $1"
            ;;
    esac
done

[[ -n "$old_upstream" ]] || die_usage "--old-upstream is required"
[[ -n "$local_tree" ]] || die_usage "--local is required"
[[ -n "$new_upstream" ]] || die_usage "--new-upstream is required"

case "$format" in
    text|json) ;;
    *) die_usage "--format must be 'text' or 'json'" ;;
esac

for dir in "$old_upstream" "$local_tree" "$new_upstream"; do
    [[ -d "$dir" ]] || die_usage "not a directory: $dir"
done

# sha256 of a file, or the absent marker when the file does not exist in a tree.
hash_of() {
    local file="$1"
    if [[ ! -f "$file" ]]; then
        printf '%s' "$ABSENT"
        return 0
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum -- "$file" | cut -d' ' -f1
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 -- "$file" | cut -d' ' -f1
    else
        # Hashing is the comparison primitive; without it the report would be
        # a guess, so refuse instead of degrading to mtime or size.
        printf 'skill-pin-diff: neither sha256sum nor shasum is available\n' >&2
        exit "$EXIT_USAGE"
    fi
}

# Relative paths of the comparable files in one tree.
list_paths() {
    local dir="$1"
    (
        cd "$dir" || exit 1
        find . -type f \
            ! -name '.gitkeep' \
            ! -name '.DS_Store' \
            ! -path './.git/*' |
            sed 's|^\./||'
    )
}

classify() {
    local old_hash="$1" local_hash="$2" new_hash="$3"

    if [[ "$old_hash" == "$ABSENT" ]]; then
        if [[ "$local_hash" == "$ABSENT" ]]; then
            if [[ "$new_hash" == "$ABSENT" ]]; then
                printf 'unchanged'
            else
                printf 'add'
            fi
        elif [[ "$new_hash" == "$ABSENT" ]]; then
            printf 'local-only'
        elif [[ "$local_hash" == "$new_hash" ]]; then
            printf 'already-updated'
        else
            printf 'conflict'
        fi
        return 0
    fi

    if [[ "$new_hash" == "$ABSENT" ]]; then
        if [[ "$local_hash" == "$ABSENT" || "$local_hash" == "$old_hash" ]]; then
            printf 'upstream-delete'
        else
            printf 'delete-vs-local-edit'
        fi
        return 0
    fi

    if [[ "$local_hash" == "$ABSENT" ]]; then
        printf 'unknown-to-upstream'
        return 0
    fi

    if [[ "$new_hash" == "$old_hash" ]]; then
        if [[ "$local_hash" == "$old_hash" ]]; then
            printf 'unchanged'
        else
            printf 'local-edit'
        fi
        return 0
    fi

    if [[ "$local_hash" == "$new_hash" ]]; then
        printf 'already-updated'
    elif [[ "$local_hash" == "$old_hash" ]]; then
        printf 'upstream-change'
    else
        printf 'conflict'
    fi
}

paths_file="$(mktemp "${TMPDIR:-/tmp}/skill-pin-diff-paths-XXXXXX")"
results_file="$(mktemp "${TMPDIR:-/tmp}/skill-pin-diff-report-XXXXXX")"
cleanup() {
    rm -f -- "$paths_file" "$results_file"
}
trap cleanup EXIT

{
    list_paths "$old_upstream"
    list_paths "$local_tree"
    list_paths "$new_upstream"
} | LC_ALL=C sort -u > "$paths_file"

review_required=0
while IFS= read -r path; do
    [[ -n "$path" ]] || continue
    status="$(classify \
        "$(hash_of "$old_upstream/$path")" \
        "$(hash_of "$local_tree/$path")" \
        "$(hash_of "$new_upstream/$path")")"
    if [[ "$ACTION_STATUSES" == *" $status "* ]]; then
        review_required=1
    fi
    printf '%s\t%s\n' "$status" "$path" >> "$results_file"
done < "$paths_file"

count_of() {
    local status="$1"
    awk -F'\t' -v want="$status" '$1 == want { n += 1 } END { print n + 0 }' "$results_file"
}

if [[ "$format" == 'json' ]]; then
    printf '{\n'
    printf '  "skill": "%s",\n' "$skill_name"
    if (( review_required == 1 )); then
        printf '  "review_required": true,\n'
    else
        printf '  "review_required": false,\n'
    fi
    printf '  "files": [\n'
    awk -F'\t' 'BEGIN { first = 1 } {
        if (!first) printf ",\n"
        first = 0
        printf "    {\"status\": \"%s\", \"path\": \"%s\"}", $1, $2
    }' "$results_file"
    printf '\n  ]\n}\n'
else
    printf '# skill-pin-diff: %s (dry run — nothing written)\n' "${skill_name:-<unnamed skill>}"
    printf 'old-upstream: %s\n' "$old_upstream"
    printf 'local:        %s\n' "$local_tree"
    printf 'new-upstream: %s\n' "$new_upstream"
    printf '\n'
    printf 'STATUS\tPATH\n'
    cat "$results_file"
    printf '\n'
    for status in $STATUS_ORDER; do
        printf '%s=%s ' "$status" "$(count_of "$status")"
    done
    printf '\n'
    if (( review_required == 1 )); then
        printf 'review required: upstream changes are proposed, not applied.\n'
    else
        printf 'nothing to review: no upstream change would be applied.\n'
    fi
fi

if (( review_required == 1 )); then
    exit "$EXIT_REVIEW"
fi
exit "$EXIT_OK"
