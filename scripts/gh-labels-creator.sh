#!/usr/bin/env bash
set -euo pipefail

readonly LABEL_COLOR_PURPLE="5319e7"

if ! command -v gh &> /dev/null || ! command -v jq &> /dev/null; then
    printf "Error: GitHub CLI (gh) and jq are required.\n" >&2
    exit 1
fi

CI_MODE="${1:-}"

if [[ "$CI_MODE" == "--ci" ]]; then
    printf "Running in CI mode - skipping interactive prompts\n"
    printf "Skipping label deletion in CI mode.\n"
else
    # Interactive mode check disabled for MCP
    confirm="n"
    if [[ "$confirm" =~ ^[yY](es)?$ ]]; then
        printf "Deleting all existing labels...\n"
        label_names=$(gh label list --json name --jq ".[].name")
        if [[ -n "$label_names" ]]; then
            printf "%s\n" "$label_names" | while IFS= read -r label; do
                if [[ -n "$label" ]]; then
                    printf "Deleting label: %s\n" "$label"
                    gh label delete --yes -- "$label" || true
                    sleep 0.2
                fi
            done
        fi
    fi
fi

create_label() {
    local color="$1"
    local desc="$2"
    local name="$3"
    sleep 1
    if ! gh label create --color "$color" --description "$desc" --force -- "$name"; then
        printf "Attempt 1 failed for %s. Retrying in 5s...\n" "$name" >&2
        sleep 5
        gh label create --color "$color" --description "$desc" --force -- "$name"
    fi
}

printf "Creating labels...\n"
create_label "d73a4a" "Something isn't working" "bug"
create_label "a2eeef" "New feature request" "feature"
create_label "0075ca" "Improvements or additions to documentation" "documentation"
create_label "$LABEL_COLOR_PURPLE" "Opt-in native auto-merge (squash) when CI is green. Add label to enable." "automerge"
create_label "d876e3" "Further information is requested" "question"
create_label "8b949e" "Open-ended conversation or design discussion" "discussion"
create_label "b60205" "Security-related issue" "security"
create_label "b60205" "Critical, needs immediate attention" "priority: high"
create_label "fbca04" "Important but not urgent" "priority: medium"
create_label "0e8a16" "Low urgency, can wait" "priority: low"
create_label "e4e669" "Cannot proceed due to dependency/blocker" "blocked"
create_label "1d76db" "Currently being worked on" "status: in progress"
create_label "dbab09" "Waiting for review" "status: needs review"
create_label "e4e669" "Needs categorization or investigation" "status: needs triage"
create_label "cccccc" "Duplicate of another issue/PR" "status: duplicate"
create_label "ffffff" "Not planned to be fixed or implemented" "status: wontfix"
create_label "0366d6" "Code improvements without behavior change" "refactor"
create_label "$LABEL_COLOR_PURPLE" "Performance-related improvement" "performance"
create_label "f4c542" "Related to automated/manual tests" "tests"
create_label "fef2c0" "Maintenance task, tooling update, cleanup" "chore"
create_label "cfd3d7" "Dependency updates or changes" "deps"
create_label "1d76db" "GitHub Actions workflow or action updates" "github-actions"
create_label "f9d0c4" "JavaScript and Node package updates" "javascript"
create_label "3572a5" "Python package updates" "python"
create_label "bfd4f2" "Developer tooling and CLI updates" "tools"
create_label "$LABEL_COLOR_PURPLE" "Agent skill updates" "skills"
create_label "1d76db" "Automated maintenance updates" "automation"
create_label "$LABEL_COLOR_PURPLE" "Upstream documentation-driven skill sync" "skill-update"
create_label "d4c5f9" "CI status tracking PR - exempt from stale automation" "ci-status"
create_label "d4c5f9" "Related to CI workflows or pipeline failures" "ci"
create_label "cccccc" "Alias of 'status: duplicate'; applied by the dedup automation" "duplicate"
create_label "b60205" "Urgent fix for a released regression (change failure)" "hotfix"
create_label "fbca04" "Rework of a merged change (change failure)" "rework"
create_label "0e8a16" "Patch release: bump VERSION patch digit" "release:patch"
create_label "1d76db" "Minor release: bump VERSION minor digit" "release:minor"
create_label "d73a4a" "Major release: bump VERSION major digit" "release:major"
create_label "b60205" "Failed deployment or release; triggers FDRT tracking" "release-failure"
create_label "$LABEL_COLOR_PURPLE" "Authored or automated by an AI agent" "agentic"
create_label "cfd3d7" "Version pinned deliberately; do not auto-bump" "pinned"
create_label "0366d6" "Planned for a future release" "roadmap"
create_label "fef2c0" "Draft; not ready for review or merge" "work-in-progress"

printf "Label creation completed!\n"
