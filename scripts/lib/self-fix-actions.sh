#!/usr/bin/env bash
# lib/self-fix-actions.sh - Local remediation strategies for self-fix-loop.sh
# Source this file from scripts/self-fix-loop.sh; it expects that script's
# logging helpers plus REPO_ROOT, AUTO_RESEARCH, and LAST_FAILURES globals.

apply_local_fix_strategies() {
    local fix_applied=false
    local failure failure_lower

    # Determine failure categories and apply fixes
    for failure in "${LAST_FAILURES[@]}"; do
        log "Analyzing: $failure"
        # perf: use lowercase expansion to perform case-insensitive match natively
        failure_lower="${failure,,}"
        # Shell script failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (shellcheck|shell|bash|sh) ]]; then
            log "→ Shell script issue detected"
            if command -v shellcheck &>/dev/null; then
                local shell_scripts
                shell_scripts=$(find . -name "*.sh" -not -path "./.git/*" -not -path "./target/*" 2>/dev/null || true)
                if [[ -n "$shell_scripts" ]]; then
                    log "  Checking all shell scripts (batched)"
                    printf "%s\n" "$shell_scripts" | tr '\n' '\0' | xargs -0 shellcheck --severity=error 2>&1 || true
                fi
                fix_applied=true
            else
                warn "shell issues detected but shellcheck is not installed - cannot auto-fix"
            fi
        fi
        # YAML/Actions failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (yaml|yml|action|workflow) ]]; then
            log "→ YAML/Actions issue detected"
            if command -v yamllint &>/dev/null; then
                yamllint -d "{extends: default, rules: {line-length: {max: 120}}}" .github/ 2>&1 || true
                fix_applied=true
            else
                warn "YAML issues detected but yamllint is not installed - cannot auto-fix"
            fi
        fi
        # Markdown failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (markdown|md|markdownlint) ]]; then
            log "→ Markdown issue detected"
            if command -v markdownlint-cli2 &>/dev/null; then
                # .markdownlint-cli2.jsonc owns globs and ignores; restating
                # them here drifts. plain markdownlint is no fallback: it
                # misses the repo's config and adopting its defaults re-drifts.
                markdownlint-cli2 2>&1 || true
                fix_applied=true
            else
                warn "Markdown issues detected but no markdownlinter is installed - cannot auto-fix"
            fi
        fi
        # Python failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (python|ruff|black|pytest|flake8) ]]; then
            log "→ Python issue detected"
            if command -v ruff &>/dev/null; then
                ruff check --fix . 2>&1 || true
                fix_applied=true
            elif command -v black &>/dev/null; then
                black . 2>&1 || true
                fix_applied=true
            else
                warn "Python issues detected but neither ruff nor black is installed - cannot auto-fix"
            fi
        fi
        # TypeScript/JavaScript failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (typescript|javascript|eslint|tsc|npm|pnpm) ]]; then
            log "→ TypeScript/JavaScript issue detected"
            if [[ -f "package.json" ]]; then
                if command -v pnpm &>/dev/null; then
                    pnpm lint --fix 2>&1 || true
                    fix_applied=true
                elif command -v npm &>/dev/null; then
                    npm run lint -- --fix 2>&1 || true
                    fix_applied=true
                else
                    warn "JS/TS issues detected but no package manager is installed - cannot auto-fix"
                fi
            fi
        fi
        # Skill validation failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (skill|symlink|skill\.md) ]]; then
            log "→ Skill validation issue detected"
            "$REPO_ROOT/scripts/setup-skills.sh" 2>&1 || true
            "$REPO_ROOT/scripts/validate-skills.sh" 2>&1 || true
            fix_applied=true
        fi
        # Link validation failures
        # perf: replace `grep -qiE` subshell with native bash regex match to avoid external fork overhead
        if [[ "$failure_lower" =~ (link|reference|broken) ]]; then
            log "→ Link validation issue detected"
            "$REPO_ROOT/scripts/validate-links.sh" 2>&1 || true
            fix_applied=true
        fi
    done
    if [[ "$fix_applied" == false && "$AUTO_RESEARCH" == "1" ]]; then
        log "No local fix found - would use web research"
        log "In full implementation, this would:"
        log "  1. Launch web-search-researcher for each failure"
        log "  2. Use do-web-doc-resolver for official docs"
        log "  3. Apply fixes using relevant skills"
        warn "Web research integration requires manual agent invocation"
    fi
}
