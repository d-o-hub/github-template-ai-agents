#!/usr/bin/env bash
# lib/quality-gate-report.sh - Closing report and verdict for quality_gate.sh.
# Source this file from another script; it defines functions only and does not
# run anything on its own.
#
# Contract with the caller (reads global state, prints only):
#   RED GREEN YELLOW NC - ANSI colour variables, used verbatim in every message.
#   FAILED              - accumulator; non-zero means a check failed.
#   DETECTED_LANGUAGES  - array filled by detect_project_languages.
#   SKIPPED_CHECKS      - array filled by _skip_check.
#   DRIFT_DETECTED      - "true" when generated files are stale.
#   GITHUB_EVENT        - triggering event; pull_request makes drift a warning.
#   GITHUB_EVENT_PR     - literal event name treated as pull request.
#   ON_MAIN_BRANCH      - "true" when GITHUB_REF is main/master.
#
# Public entry points:
#   print_skipped_checks   # prints the skipped-check summary when non-empty
#   finish_quality_gate    # prints strict-skip/drift/final verdict and exits 0/1/2

#
# print_skipped_checks - report optional checks that could not run.
# A green gate must never imply a skipped check ran, so the summary is printed
# on every exit path via finish_quality_gate.
#
print_skipped_checks() {
    local count=${#SKIPPED_CHECKS[@]}
    if [[ $count -gt 0 ]]; then
        printf "%b  ⚠ Skipped checks (%d): %s%b\n" "${YELLOW}" "$count" "${SKIPPED_CHECKS[*]}" "${NC}"
    fi
    return 0
}

#
# finish_quality_gate - print every closing verdict and exit with the gate's
# protocol status: 0 pass or PR drift warning, 1 drift on main, 2 failed check.
# The caller must not print anything after calling this function.
#
finish_quality_gate() {
    print_skipped_checks

    # --- Strict skip contract (opt-in, used by CI) ---
    # Locally a missing optional tool is a reported skip and the gate still passes.
    # CI cannot accept that: a runner without a linter would go green behind a skip
    # line nobody reads. CI sets QUALITY_GATE_STRICT_SKIPS=true so any skip fails.
    if [[ ${#SKIPPED_CHECKS[@]} -gt 0 ]] && [[ "${QUALITY_GATE_STRICT_SKIPS:-false}" == "true" ]]; then
        printf "%b  ✗ Strict skip mode: %d check(s) could not run (%s). Install the tool, or unset QUALITY_GATE_STRICT_SKIPS.%b\n" \
            "${RED}" "${#SKIPPED_CHECKS[@]}" "${SKIPPED_CHECKS[*]}" "${NC}"
        FAILED=1
    fi

    # Special handling for drift detection based on context
    if [[ "$DRIFT_DETECTED" == "true" ]]; then
        if [[ "$GITHUB_EVENT" == "$GITHUB_EVENT_PR" ]]; then
            # During pull_request, drift is a warning only — but real failures
            # (FAILED=1) must still fail the gate. Fall through to the final status
            # check below instead of exiting 0 unconditionally.
            printf "%b─────────────────────────────────────────────────────────────────%b\n" "${YELLOW}" "${NC}"
            printf "%b│ ⚠ Quality Gate: Drift detected (warning only during PR)     │%b\n" "${YELLOW}" "${NC}"
            printf "%b─────────────────────────────────────────────────────────────────%b\n" "${YELLOW}" "${NC}"
            printf "\n"
            printf "Languages checked: %s\n" "${DETECTED_LANGUAGES[*]}"
            if [[ $FAILED -eq 0 ]]; then
                exit 0
            fi
        elif [[ "$ON_MAIN_BRANCH" == "true" ]]; then
            # On main branch, exit with 1
            printf "%b─────────────────────────────────────────────────────────────────%b\n" "${RED}" "${NC}"
            printf "%b│ ✗ Quality Gate FAILED (drift on main branch)                │%b\n" "${RED}" "${NC}"
            printf "%b─────────────────────────────────────────────────────────────────%b\n" "${RED}" "${NC}"
            printf "\n"
            printf "Languages checked: %s\n" "${DETECTED_LANGUAGES[*]}"
            exit 1
        fi
    fi

    # Final status
    if [[ $FAILED -ne 0 ]]; then
        printf "%b─────────────────────────────────────────────────────────────────%b\n" "${RED}" "${NC}"
        printf "%b│ ✗ Quality Gate FAILED                                         │%b\n" "${RED}" "${NC}"
        printf "%b─────────────────────────────────────────────────────────────────%b\n" "${RED}" "${NC}"
        exit 2
    fi

    printf "%b─────────────────────────────────────────────────────────────────%b\n" "${GREEN}" "${NC}"
    printf "%b│ ✓ All Quality Gates PASSED                                    │%b\n" "${GREEN}" "${NC}"
    printf "%b─────────────────────────────────────────────────────────────────%b\n" "${GREEN}" "${NC}"
    printf "\n"
    printf "Languages checked: %s\n" "${DETECTED_LANGUAGES[*]}"
}
