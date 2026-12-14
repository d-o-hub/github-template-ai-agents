#!/usr/bin/env bats
# BATS tests for scripts/check-forbidden-paths.sh
#
# The guard consumes scripts/lib/paths.py at runtime, so every fixture copies
# the real vocabulary into a throwaway git sandbox. The changed-file branches
# (staged vs work tree vs CI base-ref) each get a dedicated test, and the two
# fail-closed contracts — vocabulary missing, vocabulary empty — are pinned
# because a vanished vocabulary must never read as a pass.

setup() {
    # Hermetic: CI exports GITHUB_BASE_REF job-wide, which would steer every
    # case into the PR-diff enumeration branch; the CI-mode cases set it
    # explicitly and stay unaffected.
    unset GITHUB_BASE_REF
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    SANDBOX="$(mktemp -d)"
    mkdir -p "$SANDBOX/scripts/lib" "$SANDBOX/config"
    cp "$REPO_ROOT/scripts/check-forbidden-paths.sh" "$SANDBOX/scripts/"
    cp "$REPO_ROOT/scripts/lib/paths.py" "$SANDBOX/scripts/lib/"
    printf 'readme\n' > "$SANDBOX/README.md"
    # Tracked from the baseline commit so the deletion-filter and
    # modified-tracked-file tests have real git state to work with.
    printf 'old\n' > "$SANDBOX/config/old.env"
    git init -q -b main "$SANDBOX"
    git -C "$SANDBOX" config user.name "gate-tests"
    git -C "$SANDBOX" config user.email "gate-tests@localhost"
    git -C "$SANDBOX" add -A
    git -C "$SANDBOX" commit -qm "baseline"
    SCRIPT="$SANDBOX/scripts/check-forbidden-paths.sh"
}

teardown() {
    [[ -n "${SANDBOX:-}" ]] && rm -rf -- "$SANDBOX"
    return 0
}

@test "passes when staged changes are all benign" {
    printf 'more\n' >> "$SANDBOX/README.md"
    git -C "$SANDBOX" add README.md

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"✓ 1 changed file(s) clean"* ]]
    [[ "$output" != *"✗"* ]]
}

@test "CI mode falls back to the work tree when the base ref is unfetchable" {
    # No origin remote: the base-ref diff and its fetch both fail. The guard
    # must loudly fall back to the work-tree scan instead of blocking the
    # pipeline -- and still catch the forbidden path sitting untracked.
    printf 'SECRET=1\n' > "$SANDBOX/.env"

    run env GITHUB_BASE_REF=refnowhere bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"refnowhere unavailable; scanning the work tree"* ]]
    [[ "$output" == *".env"* ]]
    [[ "$output" == *"forbidden path"* ]]
}

@test "fails when a staged path names a forbidden file (.env)" {
    printf 'SECRET=1\n' > "$SANDBOX/.env"
    git -C "$SANDBOX" add .env

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *".env"* ]]
    [[ "$output" == *"file name matches .env"* ]]
    [[ "$output" == *"rule: forbidden path"* ]]
}

@test "a pending commit wins: unstaged junk does not fail the staged set" {
    printf 'more\n' >> "$SANDBOX/README.md"
    git -C "$SANDBOX" add README.md
    # This would fail on the work-tree branch; a pending commit must take
    # precedence because only the staged set is entering history.
    printf 'x\n' > "$SANDBOX/service-account.json"

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"✓ 1 changed file(s) clean"* ]]
}

@test "work-tree branch flags an untracked sensitive file when nothing is staged" {
    printf 'x\n' > "$SANDBOX/keys.pem"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"keys.pem"* ]]
    [[ "$output" == *"sensitive suffix"* ]]
}

@test "work-tree branch flags a modified tracked file" {
    printf 'added\n' >> "$SANDBOX/config/old.env"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"config/old.env"* ]]
    [[ "$output" == *"sensitive suffix"* ]]
}

@test "matching is case-insensitive (.ENV.LOCAL hits forbidden .env.local)" {
    printf 'x\n' > "$SANDBOX/.ENV.LOCAL"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *".ENV.LOCAL"* ]]
    [[ "$output" == *"file name matches .env.local"* ]]
}

@test "public SSH keys keep the paths.py .pub exception" {
    printf 'x\n' > "$SANDBOX/id_ed25519.pub"

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" != *"✗"* ]]
}

@test "a staged deletion of a tracked forbidden path is not flagged (diff-filter=d)" {
    git -C "$SANDBOX" rm -q config/old.env

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"No changed files to check"* ]]
}

@test "a clean tree passes with zero changed files" {
    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"No changed files to check"* ]]
}

@test "missing vocabulary fails closed rather than passing silently" {
    rm "$SANDBOX/scripts/lib/paths.py"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"vocabulary missing"* ]]
    [[ "$output" == *"fail closed"* ]]
}

@test "an empty vocabulary fails closed even on a clean tree" {
    printf 'FORBIDDEN_PATHS = frozenset()\nFORBIDDEN_PATHS_LOWER = frozenset()\nSENSITIVE_PREFIXES = ()\nSENSITIVE_SUFFIXES = ()\nSSH_KEY_PREFIXES = ()\n' \
        > "$SANDBOX/scripts/lib/paths.py"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"yielded no 'FORBIDDEN_PATHS_LOWER'"* ]]
    [[ "$output" == *"fail closed"* ]]
}

@test "an unimportable vocabulary fails closed" {
    printf 'this is not python (\n' > "$SANDBOX/scripts/lib/paths.py"

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"failed to load"* ]]
}

@test "not a git work tree is a visible skip, not a silent pass" {
    NO_REPO="$(mktemp -d)"
    mkdir -p "$NO_REPO/scripts/lib"
    cp "$REPO_ROOT/scripts/check-forbidden-paths.sh" "$NO_REPO/scripts/"
    cp "$REPO_ROOT/scripts/lib/paths.py" "$NO_REPO/scripts/lib/"

    run bash "$NO_REPO/scripts/check-forbidden-paths.sh"

    status_copy="$status"
    rm -rf -- "$NO_REPO"
    [ "$status_copy" -eq 3 ]
    [[ "$output" == *"not inside a git work tree"* ]]
}

@test "a missing python3 is a visible skip, not a silent pass" {
    # The only executable on PATH is dirname (the canonical REPO_ROOT idiom
    # needs it); python3, git and friends are gone, so the guard must report
    # the skip instead of green-lighting an unguardable changeset.
    STUB_BIN="$(mktemp -d)"
    ln -s "$(command -v dirname)" "$STUB_BIN/dirname"
    BASH_BIN="$(command -v bash)"

    run env PATH="$STUB_BIN" "$BASH_BIN" "$SCRIPT"

    status_copy="$status"
    rm -rf -- "$STUB_BIN"
    [ "$status_copy" -eq 3 ]
    [[ "$output" == *"python3 is not installed"* ]]
}

@test "CI base-ref branch checks the PR diff against the base" {
    REMOTE="$(mktemp -d)"
    git init -q --bare "$REMOTE/origin.git"
    git -C "$SANDBOX" remote add origin "$REMOTE/origin.git"
    git -C "$SANDBOX" push -q origin main
    # A forbidden path committed to the branch tip: nothing staged, nothing
    # unstaged, nothing untracked — only the base comparison can see it.
    printf 'SECRET=1\n' > "$SANDBOX/.env.local"
    git -C "$SANDBOX" add .env.local
    git -C "$SANDBOX" commit -qm "leak"

    run env GITHUB_BASE_REF=main bash "$SCRIPT"

    status_copy="$status"
    rm -rf -- "$REMOTE"
    [ "$status_copy" -eq 1 ]
    [[ "$output" == *".env.local"* ]]
    [[ "$output" == *"forbidden path"* ]]
}

@test "the repository's own secret scanner is not flagged as a secret" {
    # The prefix policy over-blocks on purpose (`secret*`), which also matched
    # scripts/secretlint_gate.sh -- a file that looks for secrets rather than
    # holding one. Editing it must not fail the changeset guard.
    printf '#!/usr/bin/env bash\n' > "$SANDBOX/scripts/secretlint_gate.sh"
    git -C "$SANDBOX" add scripts/secretlint_gate.sh

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" != *"sensitive prefix"* ]]
}

@test "an unrelated secret-prefixed filename is still flagged" {
    printf 'x\n' > "$SANDBOX/secret-notes.txt"
    git -C "$SANDBOX" add secret-notes.txt

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"sensitive prefix"* ]]
}

@test "vendored resolver manifests are reviewed dependency-update paths" {
    # ADR-044: tools/web-doc-resolver is vendored application space. Its
    # packaging manifests are the normal place for security updates, so these
    # two exact paths are exempt from the forbidden-basename rule.
    mkdir -p "$SANDBOX/tools/web-doc-resolver"
    printf '[project]\nname = "resolver"\n' > "$SANDBOX/tools/web-doc-resolver/pyproject.toml"
    printf 'requests>=2.34.2\n' > "$SANDBOX/tools/web-doc-resolver/requirements.txt"
    git -C "$SANDBOX" add tools/web-doc-resolver/pyproject.toml \
        tools/web-doc-resolver/requirements.txt

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"✓ 2 changed file(s) clean"* ]]
}

@test "the manifest exemption is path-scoped, not basename-wide" {
    mkdir -p "$SANDBOX/tools/other-tool"
    printf '[project]\nname = "other"\n' > "$SANDBOX/tools/other-tool/pyproject.toml"
    git -C "$SANDBOX" add tools/other-tool/pyproject.toml

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"tools/other-tool/pyproject.toml"* ]]
    [[ "$output" == *"forbidden path"* ]]
}

@test "CI tools npm manifests are reviewed dependency-update paths" {
    # npm requires these exact filenames for `npm ci` to verify the lock, so
    # the hash-locked ci-tools project is exempt by exact path.
    mkdir -p "$SANDBOX/.github/ci-tools"
    printf '{"name":"ci-tools"}\n' > "$SANDBOX/.github/ci-tools/package.json"
    printf '{"lockfileVersion":3}\n' > "$SANDBOX/.github/ci-tools/package-lock.json"
    git -C "$SANDBOX" add .github/ci-tools/package.json \
        .github/ci-tools/package-lock.json

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"✓ 2 changed file(s) clean"* ]]
}

@test "package.json stays forbidden outside the reviewed CI tools project" {
    mkdir -p "$SANDBOX/.github/other-tools"
    printf '{}\n' > "$SANDBOX/.github/other-tools/package.json"
    git -C "$SANDBOX" add .github/other-tools/package.json

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"package.json"* ]]
    [[ "$output" == *"forbidden path"* ]]
}

@test "the root Makefile is a reviewed build entry point" {
    printf 'ci:\n\ttrue\n' > "$SANDBOX/Makefile"
    git -C "$SANDBOX" add Makefile

    run bash "$SCRIPT"

    [ "$status" -eq 0 ]
    [[ "$output" == *"✓ 1 changed file(s) clean"* ]]
}

@test "a Makefile outside the root stays forbidden" {
    mkdir -p "$SANDBOX/subdir"
    printf 'all:\n\ttrue\n' > "$SANDBOX/subdir/Makefile"
    git -C "$SANDBOX" add subdir/Makefile

    run bash "$SCRIPT"

    [ "$status" -eq 1 ]
    [[ "$output" == *"subdir/Makefile"* ]]
    [[ "$output" == *"forbidden path"* ]]
}
