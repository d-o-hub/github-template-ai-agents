#!/usr/bin/env bats

# refresh_python_locks.sh must recompile every uv lock with pinned flags and
# leave files unchanged when already current.

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/.." && pwd)"
    TEST_REPO="$BATS_TEST_TMPDIR/repo"
    MOCK_BIN="$BATS_TEST_TMPDIR/bin"
    UV_LOG="$BATS_TEST_TMPDIR/uv.log"
    export UV_LOG

    mkdir -p "$TEST_REPO/scripts" "$TEST_REPO/.github/ci-tools" \
        "$TEST_REPO/tools/web-doc-resolver" "$TEST_REPO/fuzz" "$MOCK_BIN"
    cp "$REPO_ROOT/scripts/refresh_python_locks.sh" "$TEST_REPO/scripts/"
    chmod +x "$TEST_REPO/scripts/refresh_python_locks.sh"
    printf 'pytest==9.2.0\n' > "$TEST_REPO/requirements-dev.txt"
    printf 'PyYAML==6.0.5\n' > "$TEST_REPO/.github/ci-tools/requirements.in"
    printf 'requests>=2.34.2\n' > "$TEST_REPO/tools/web-doc-resolver/requirements.txt"
    printf 'atheris==3.0.0\n' > "$TEST_REPO/fuzz/requirements.in"

    cat > "$MOCK_BIN/uv" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$UV_LOG"
out=""
prev=""
for arg in "$@"; do
    if [[ "$prev" == "--output-file" ]]; then
        out="$arg"
    fi
    prev="$arg"
done
[[ -n "$out" ]] || exit 9
printf '# mock lock for %s\n' "$2" > "$out"
MOCK
    chmod +x "$MOCK_BIN/uv"
    export PATH="$MOCK_BIN:$PATH"
}

@test "compiles all four locks with universal hashed Python 3.11 flags" {
    run "$TEST_REPO/scripts/refresh_python_locks.sh"

    [ "$status" -eq 0 ]
    grep -Fq "requirements-dev.txt --universal --generate-hashes --python-version 3.11 --upgrade" "$UV_LOG"
    grep -Fq ".github/ci-tools/requirements.in --universal --generate-hashes --python-version 3.11 --upgrade" "$UV_LOG"
    grep -Fq "tools/web-doc-resolver/requirements.txt --universal --generate-hashes --python-version 3.11 --upgrade" "$UV_LOG"
    grep -Fq "fuzz/requirements.in --universal --generate-hashes --python-version 3.11 --upgrade" "$UV_LOG"
    [[ "$output" == *"Refreshed 4 Python lockfile(s)."* ]]
    for lock in requirements-dev.lock .github/ci-tools/requirements.lock \
        tools/web-doc-resolver/requirements.lock fuzz/requirements.lock; do
        [ -f "$TEST_REPO/$lock" ]
    done
}

@test "reports up to date and preserves lock files when nothing changed" {
    run "$TEST_REPO/scripts/refresh_python_locks.sh"
    [ "$status" -eq 0 ]
    before="$(cat "$TEST_REPO/requirements-dev.lock")"

    run "$TEST_REPO/scripts/refresh_python_locks.sh"
    [ "$status" -eq 0 ]
    [[ "$output" == *"All Python lockfiles are already current."* ]]
    [ "$(cat "$TEST_REPO/requirements-dev.lock")" = "$before" ]
}

@test "fails when a manifest is missing" {
    rm "$TEST_REPO/.github/ci-tools/requirements.in"

    run "$TEST_REPO/scripts/refresh_python_locks.sh"

    [ "$status" -ne 0 ]
    [[ "$output" == *"manifest not found: .github/ci-tools/requirements.in"* ]]
}

@test "fails clearly when uv is unavailable" {
    run env UV_BIN=definitely-not-a-uv-binary "$TEST_REPO/scripts/refresh_python_locks.sh"

    [ "$status" -ne 0 ]
    [[ "$output" == *"is required to compile Python lockfiles"* ]]
}
