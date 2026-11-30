#!/usr/bin/env bats
# BATS tests for quality_gate.sh drift detection behavior
# Tests for:
# 1. Exits with 0 and prints warning when drift is detected during pull_request event
# 2. Exits with 1 when drift detected on main branch
# 3. Exits with 2 (real failure) when drift AND an unrelated validator failure are
#    both present during a pull_request — drift must not mask real failures (ADR-032)

# Global setup
setup_file() {
    export REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
}

# Per-test setup
setup() {
    cd "$REPO_ROOT" || exit 1
}

@test "quality_gate.sh exits with 0 and warns on drift during pull_request event" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/.agents/skills"
    
    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    # Copy lint_cache.sh library (needed for shellcheck checks in quality gate)
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh

    # Stub all other validators so the ONLY issue is the stale llms.txt drift
    # (without these stubs the sandbox would set FAILED=1 from missing scripts,
    # and drift must NOT mask that real failure — ADR-032)
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-workflows.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh generate-skills-reference.sh check-cli-parity.sh check-adr-compliance.sh check-plan-numbering.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done

    # Create minimal required files
    touch "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"
    
    # Create out-of-date llms.txt
    echo "old content" > "$TEMP_DIR/llms.txt"
    echo "old full content" > "$TEMP_DIR/llms-full.txt"
    
    cd "$TEMP_DIR" || exit 1
    
    # Run quality gate with pull_request event
    run env GITHUB_EVENT_NAME=pull_request GITHUB_EVENT=pull_request ./scripts/quality_gate.sh
    
    # Should exit with 0 (not 2) during pull_request when drift is the ONLY issue
    [ "$status" -eq 0 ]
    
    # Should contain warning about drift
    [[ "$output" == *"llms.txt is out of date"* ]] || [[ "$output" == *"drift"* ]] || [[ "$output" == *"warning"* ]]
    
    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh exits with 1 on drift detected on main branch" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/.agents/skills"
    
    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    # Copy lint_cache.sh library (needed for shellcheck checks in quality gate)
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh
    
    # Create minimal required files
    touch "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"
    
    # Create out-of-date llms.txt
    echo "old content" > "$TEMP_DIR/llms.txt"
    echo "old full content" > "$TEMP_DIR/llms-full.txt"
    
    cd "$TEMP_DIR" || exit 1
    
    # Run quality gate on main branch (GITHUB_REF=refs/heads/main)
    run env GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=push GITHUB_EVENT_NAME=push GITHUB_EVENT=push ./scripts/quality_gate.sh
    
    # Should exit with 1 when drift detected on main
    [ "$status" -eq 1 ]
    
    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh exits with 0 on main branch when no drift" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/.agents/skills"
    
    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    # Copy lint_cache.sh library (needed for shellcheck checks)
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh
    
    # Create stub scripts for all checks quality_gate.sh runs
    # Use valid shell that passes shellcheck --severity=error
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-workflows.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh check-adr-compliance.sh check-plan-numbering.sh check-cli-parity.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done
    
    # Create minimal required files (README.md passes markdownlint MD022)
    printf '# Test Project\n\n> Test description\n' > "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"
    
    cd "$TEMP_DIR" || exit 1
    
    # Generate current llms.txt files
    ./scripts/generate-llms-txt.sh > /dev/null 2>&1
    
    # Run quality gate on main branch (should pass)
    run env SKIP_GLOBAL_HOOKS_CHECK=true GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=push GITHUB_EVENT=push ./scripts/quality_gate.sh
    
    # Should exit with 0 when no drift
    [ "$status" -eq 0 ]
    
    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh fails when ADR file is unregistered in _status.json" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/plans"
    mkdir -p "$TEMP_DIR/.agents/skills"

    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh

    # Copy real check-adr-compliance.sh and check-invariants.sh (not stubbed)
    cp scripts/check-adr-compliance.sh "$TEMP_DIR/scripts/"
    chmod +x "$TEMP_DIR/scripts/check-adr-compliance.sh"
    if [ -f scripts/check-invariants.sh ]; then
        cp scripts/check-invariants.sh "$TEMP_DIR/scripts/"
        chmod +x "$TEMP_DIR/scripts/check-invariants.sh"
    fi

    # Stub all other validation scripts
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-workflows.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh check-plan-numbering.sh check-cli-parity.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done

    # Create minimal required files
    printf '# Test Project\n\n> Test description\n' > "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"

    # Create an unregistered ADR file (should trigger check-adr-compliance.sh failure)
    printf '# ADR: Test Decision\n\n**Status**: Draft\n' > "$TEMP_DIR/plans/adr-001-test.md"

    # Create _status.json with NO entries for adr-001-test.md
    printf '{"nextAvailable":{"plan":"001","adr":"adr-001"},"entries":{}}' > "$TEMP_DIR/plans/_status.json"

    cd "$TEMP_DIR" || exit 1

    # Run quality gate (should fail due to unregistered ADR)
    run env SKIP_GLOBAL_HOOKS_CHECK=true GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=push GITHUB_EVENT=push ./scripts/quality_gate.sh

    # Should exit with 2 (quality gate FAILED)
    [ "$status" -eq 2 ]

    # Should mention the unregistered ADR
    [[ "$output" == *"NOT registered"* ]]

    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh passes when all ADRs are registered in _status.json" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/plans"
    mkdir -p "$TEMP_DIR/.agents/skills"

    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh

    # Copy real check-adr-compliance.sh and check-invariants.sh
    cp scripts/check-adr-compliance.sh "$TEMP_DIR/scripts/"
    chmod +x "$TEMP_DIR/scripts/check-adr-compliance.sh"
    if [ -f scripts/check-invariants.sh ]; then
        cp scripts/check-invariants.sh "$TEMP_DIR/scripts/"
        chmod +x "$TEMP_DIR/scripts/check-invariants.sh"
    fi

    # Stub all other validation scripts
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-workflows.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh check-plan-numbering.sh check-cli-parity.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done

    # Create minimal required files
    printf '# Test Project\n\n> Test description\n' > "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"

    # Create a registered ADR file (must end with newline to pass MD047)
    printf '# ADR: Test Decision\n\n**Status**: Accepted\n' > "$TEMP_DIR/plans/adr-001-test.md"

    # Create _status.json WITH the ADR registered
    printf '{"nextAvailable":{"plan":"001","adr":"adr-002"},"entries":{"adr-001-test.md":{"status":"accepted","date":"2026-06-02"}}}' > "$TEMP_DIR/plans/_status.json"
    printf '{"invariants":[]}' > "$TEMP_DIR/plans/invariants.json"

    cd "$TEMP_DIR" || exit 1

    # Run quality gate (should pass - ADR is registered)
    run env SKIP_GLOBAL_HOOKS_CHECK=true GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=push GITHUB_EVENT=push ./scripts/quality_gate.sh

    # Should exit with 0 (all checks pass)
    [ "$status" -eq 0 ]

    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh exits with 0 on main branch when llms files are missing (gitignored)" {
    # Create a temporary directory
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/.agents/skills"

    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    # Copy lint_cache.sh library (needed for shellcheck checks)
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi
    chmod +x "$TEMP_DIR/scripts/"*.sh

    # Create stub scripts for all checks quality_gate.sh runs
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-workflows.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh check-adr-compliance.sh check-plan-numbering.sh check-cli-parity.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done

    # Create minimal required files (README.md passes markdownlint MD022)
    printf '# Test Project\n\n> Test description\n' > "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"

    # Deliberately do NOT create llms.txt or llms-full.txt
    # (simulates gitignored files missing from CI checkout)

    cd "$TEMP_DIR" || exit 1

    # Run quality gate on main branch with missing llms files
    run env SKIP_GLOBAL_HOOKS_CHECK=true GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=push GITHUB_EVENT_NAME=push GITHUB_EVENT=push ./scripts/quality_gate.sh

    # Should exit with 0 (warning only, not failure)
    # llms.txt/llms-full.txt are gitignored and auto-generated by workflow
    [ "$status" -eq 0 ]

    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}

@test "quality_gate.sh exits 2 on drift + unrelated validator failure during pull_request" {
    # Regression test for ADR-032: drift must only be a warning; real failures
    # (FAILED=1) must still fail the gate even when drift is present.
    TEMP_DIR=$(mktemp -d)
    mkdir -p "$TEMP_DIR/.git"
    mkdir -p "$TEMP_DIR/scripts"
    mkdir -p "$TEMP_DIR/.agents/skills"

    # Copy necessary scripts
    cp scripts/quality_gate.sh "$TEMP_DIR/scripts/"
    cp scripts/generate-llms-txt.sh "$TEMP_DIR/scripts/"
    mkdir -p "$TEMP_DIR/scripts/lib"
    if [ -f scripts/lib/lint_cache.sh ]; then
        cp scripts/lib/lint_cache.sh "$TEMP_DIR/scripts/lib/"
    fi
    # quality_gate.sh hard-requires lang-checks.sh (fails loudly if absent), so the
    # fixture must provide it -- same as lint_cache.sh above.
    if [ -f scripts/lib/lang-checks.sh ]; then
        cp scripts/lib/lang-checks.sh "$TEMP_DIR/scripts/lib/"
    fi

    # Stub validators; make validate-workflows.sh FAIL to simulate a real gate failure
    for s in validate-git-hooks.sh validate-github-actions-shas.sh validate-skills.sh validate-links.sh loc_gate.sh wasm_size_gate.sh generate-skills-reference.sh check-cli-parity.sh check-adr-compliance.sh check-plan-numbering.sh check-agents-md-skills.sh check-lessons-consistency.sh check-skill-references.sh check-forbidden-paths.sh; do
        printf '#!/usr/bin/env bash\n# stub script\ntrue\n' > "$TEMP_DIR/scripts/$s"
        chmod +x "$TEMP_DIR/scripts/$s"
    done
    printf '#!/usr/bin/env bash\n# failing validator stub\nexit 1\n' > "$TEMP_DIR/scripts/validate-workflows.sh"
    chmod +x "$TEMP_DIR/scripts/validate-workflows.sh"

    # Create minimal required files
    printf '# Test Project\n\n> Test description\n' > "$TEMP_DIR/README.md"
    touch "$TEMP_DIR/VERSION"
    touch "$TEMP_DIR/AGENTS.md"

    # Stale llms files => drift
    echo "old content" > "$TEMP_DIR/llms.txt"
    echo "old full content" > "$TEMP_DIR/llms-full.txt"

    cd "$TEMP_DIR" || exit 1

    # Run quality gate with pull_request event
    run env GITHUB_EVENT_NAME=pull_request GITHUB_EVENT=pull_request ./scripts/quality_gate.sh

    # Drift is only a warning — the real validator failure must still fail the gate
    [ "$status" -eq 2 ]
    [[ "$output" == *"FAILED"* ]]

    # Cleanup
    cd "$REPO_ROOT" || exit 1
    rm -rf "$TEMP_DIR"
}
