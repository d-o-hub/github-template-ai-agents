#!/usr/bin/env bash
# Validates JavaScript blocks in GitHub Actions workflows.
# Checks syntax using node -c and scans for script injection risks.
# Also enforces that every job declares a job-level timeout-minutes.

RED=$'\033[0;31m'
GREEN=$'\033[0;32m'
NC=$'\033[0m'

FAILED=0

printf "Validating GitHub Actions JavaScript blocks...\n"

# Create temporary file for script validation once
TMP_JS_FILE=$(mktemp /tmp/workflow-script-XXXXXX.js)

# Ensure cleanup on exit
cleanup() {
    rm -f -- "$TMP_JS_FILE"
}
trap cleanup EXIT

# Print the names of jobs in a workflow that declare no job-level
# timeout-minutes. Job attributes live at exactly 4-space indent, so a
# step-level timeout (6 spaces) does not count: it cannot cap a hung job.
# Jobs that only call a reusable workflow (a 4-space uses: attribute) cannot
# declare timeout-minutes at all and are exempt.
check_job_timeouts() {
    local wf="$1"
    awk -- '
        /^jobs:[[:space:]]*$/ { in_jobs = 1; next }
        in_jobs && /^  [A-Za-z0-9_-]+:[[:space:]]*$/ {
            if (job != "" && !has_timeout && !has_uses)
                print job
            job = $0
            sub(/^[[:space:]]*/, "", job)
            sub(/:.*$/, "", job)
            has_timeout = 0
            has_uses = 0
            next
        }
        in_jobs && /^    timeout-minutes:/ { has_timeout = 1 }
        in_jobs && /^    uses:/ { has_uses = 1 }
        END {
            if (in_jobs && job != "" && !has_timeout && !has_uses)
                print job
        }
    ' "$wf"
}

# Allow passing specific files or directories to check
CHECK_PATHS=("$@")
if [[ ${#CHECK_PATHS[@]} -eq 0 ]]; then
    # Support both .yml and .yaml extensions
    shopt -s nullglob
    CHECK_PATHS=(.github/workflows/*.yml .github/workflows/*.yaml)
    shopt -u nullglob
fi

if [[ ${#CHECK_PATHS[@]} -eq 0 ]]; then
    printf "No workflow files found to validate.\n"
    exit 0
fi

for wf in "${CHECK_PATHS[@]}"; do
    [[ -e "$wf" ]] || continue
    printf "Checking %s...\n" "$wf"

    missing_timeouts="$(check_job_timeouts "$wf")"
    if [[ -n "$missing_timeouts" ]]; then
        while IFS= read -r missing_job; do
            printf "  %b✗ Job '%s' has no job-level timeout-minutes%b\n" \
                "${RED}" "${missing_job}" "${NC}"
            printf "    Every job must declare timeout-minutes to cap hung jobs.\n"
        done <<< "$missing_timeouts"
        FAILED=1
    fi

    current_block=""

    old_opts="$-"
    old_ifs="$IFS"
    set -f
    IFS=$'\n'
    # Extract script blocks and detect script injection risks
    lines_array=($(awk -- '
    function is_injection_risk(line) {
        if (line !~ /\$\{\{/) return 0
        # Whitelist safe contexts and safe github properties
        safe = "^\\$\\{\\{[[:space:]]*(env|steps|jobs|inputs|matrix|strategy|secrets|needs|github\\.(repository|actor|sha|workflow|run_id|run_number|event_name|job|token))[.[:alnum:]_-]*[[:space:]]*\\}\\}"
        temp = line
        while (match(temp, /\$\{\{[^}]+\}\}/)) {
            m = substr(temp, RSTART, RLENGTH)
            if (m !~ safe) return 1
            temp = substr(temp, RSTART + RLENGTH)
        }
        return 0
    }
    function process_line(line) {
        if (line ~ /^[[:space:]]*(-[[:space:]]*)?(run|script):/) {
            if (line ~ /: [|>]-?/) {
                in_block = 1
                is_script = (line ~ /script:/)
                match(line, /^[ ]*/)
                indent = RLENGTH
                return
            } else {
                if (is_injection_risk(line)) print "---INJECTION_RISK---" line
                if (line ~ /script:/) {
                    l = line
                    sub(/^[[:space:]]*(-[[:space:]]*)?script:[[:space:]]*/, "", l)
                    print l
                    print "---END_SCRIPT---"
                }
                return
            }
        }
    }
    BEGIN { in_block = 0; indent = 0; is_script = 0 }
    END {
        if (in_block && is_script) print "---END_SCRIPT---"
    }
    in_block {
        match($0, /^[ ]*/)
        if (RLENGTH > indent || length($0) == 0) {
            if (is_injection_risk($0)) print "---INJECTION_RISK---" $0
            if (is_script) {
                if (length($0) == 0) print ""
                else print substr($0, indent + 3)
            }
        } else {
            if (is_script) print "---END_SCRIPT---"
            in_block = 0
            process_line($0)
        }
        next
    }
    { process_line($0) }
    ' "$wf"))
    [[ "$old_opts" != *f* ]] && set +f
    IFS="$old_ifs"

    for line in "${lines_array[@]}"; do
        if [[ "$line" == "---INJECTION_RISK---"* ]]; then
            printf "  %b⚠ Potential script injection risk detected:%b\n" "${RED}" "${NC}"
            printf "    %s\n" "${line#---INJECTION_RISK---}"
            printf "    Use environment variables instead of direct \${{ }} interpolation.\n"
            FAILED=1
            continue
        fi

        if [[ "$line" == "---END_SCRIPT---" ]]; then
            if [[ -n "$current_block" ]]; then
                printf "(async () => {\n%s\n})()" "$current_block" > "$TMP_JS_FILE"

                if ! node -c "$TMP_JS_FILE" 2>/dev/null; then
                    printf "  %b✗ Syntax error in script block%b\n" "${RED}" "${NC}"
                    node -c "$TMP_JS_FILE" 2>&1 | sed 's/^/    /'
                    FAILED=1
                else
                    printf "  %b✓ Script block syntax OK%b\n" "${GREEN}" "${NC}"
                fi
                current_block=""
            fi
        else
            if [[ -z "$current_block" ]]; then
                current_block="$line"
            else
                current_block="$current_block"$'\n'"$line"
            fi
        fi
    done
done

if [[ $FAILED -ne 0 ]]; then
    printf "\n${RED}Validation FAILED${NC}\n"
    exit 1
else
    printf "\n${GREEN}Validation PASSED${NC}\n"
    exit 0
fi
