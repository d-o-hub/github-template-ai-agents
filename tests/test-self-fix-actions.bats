#!/usr/bin/env bats

# Unit tests for scripts/lib/self-fix-actions.sh, the local remediation
# strategies extracted from scripts/self-fix-loop.sh.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
    LIB="$REPO_ROOT/scripts/lib/self-fix-actions.sh"
    WORK="$BATS_TEST_TMPDIR/work"
    BIN="$BATS_TEST_TMPDIR/bin"
    CALL_LOG="$BATS_TEST_TMPDIR/calls.log"
    mkdir -p "$WORK/scripts" "$BIN"
    : > "$CALL_LOG"
    export CALL_LOG WORK

    log() { printf 'LOG:%s\n' "$*" >> "$CALL_LOG"; }
    warn() { printf 'WARN:%s\n' "$*" >> "$CALL_LOG"; }
    error() { printf 'ERROR:%s\n' "$*" >> "$CALL_LOG"; }
    success() { printf 'SUCCESS:%s\n' "$*" >> "$CALL_LOG"; }

    for script in setup-skills.sh validate-skills.sh validate-links.sh; do
        cat > "$WORK/scripts/$script" <<'SH'
#!/usr/bin/env bash
printf '%s\n' "$(basename "$0")" >> "$CALL_LOG"
SH
        chmod +x "$WORK/scripts/$script"
    done

    export REPO_ROOT="$WORK"
    export AUTO_RESEARCH=0
    LAST_FAILURES=()
    # shellcheck source=../scripts/lib/self-fix-actions.sh
    source "$LIB"
}

@test "skill failures run setup-skills and validate-skills from REPO_ROOT" {
    LAST_FAILURES=("skill validation failed")
    cd "$WORK"

    apply_local_fix_strategies

    grep -Fxq "setup-skills.sh" "$CALL_LOG"
    grep -Fxq "validate-skills.sh" "$CALL_LOG"
    grep -Fq "LOG:→ Skill validation issue detected" "$CALL_LOG"
}

@test "link failures run validate-links from REPO_ROOT" {
    LAST_FAILURES=("broken link check")
    cd "$WORK"

    apply_local_fix_strategies

    grep -Fxq "validate-links.sh" "$CALL_LOG"
    grep -Fq "LOG:→ Link validation issue detected" "$CALL_LOG"
}

@test "shell failures batch-run shellcheck when it is installed" {
    cat > "$BIN/shellcheck" <<'SH'
#!/usr/bin/env bash
printf 'shellcheck %s\n' "$*" >> "$CALL_LOG"
SH
    chmod +x "$BIN/shellcheck"
    export PATH="$BIN:$PATH"
    LAST_FAILURES=("shellcheck failed")
    cd "$WORK"

    apply_local_fix_strategies

    grep -Fq "shellcheck --severity=error" "$CALL_LOG"
}

@test "python failures run ruff with fix mode when it is installed" {
    cat > "$BIN/ruff" <<'SH'
#!/usr/bin/env bash
printf 'ruff %s\n' "$*" >> "$CALL_LOG"
SH
    chmod +x "$BIN/ruff"
    export PATH="$BIN:$PATH"
    LAST_FAILURES=("python tests failed")
    cd "$WORK"

    apply_local_fix_strategies

    grep -Fxq "ruff check --fix ." "$CALL_LOG"
}

@test "unmatched failures report the manual web-research path when enabled" {
    export AUTO_RESEARCH=1
    LAST_FAILURES=("unclassified failure")
    cd "$WORK"

    apply_local_fix_strategies

    grep -Fq "WARN:Web research integration requires manual agent invocation" "$CALL_LOG"
}
