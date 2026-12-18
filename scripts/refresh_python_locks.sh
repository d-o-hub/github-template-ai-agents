#!/usr/bin/env bash
# refresh_python_locks.sh - regenerate every uv-compiled hash-locked manifest.
#
# Dependabot's pip ecosystem updates requirement manifests but does not
# recognize uv-compiled `.lock` files (they are not pip-tools `.txt` locks).
# This script recompiles all four locks with the same deterministic flags CI
# installs with (`--universal --generate-hashes --python-version 3.11`) and
# `--upgrade` so transitive dependencies reach the latest allowed versions.
#
# Usage:
#   ./scripts/refresh_python_locks.sh
#
# Requires `uv` on PATH (or UV_BIN). Exit 0 when the locks are current or
# refreshed; non-zero when a manifest is missing or compilation fails.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly REPO_ROOT
readonly UV_BIN="${UV_BIN:-uv}"
readonly PYTHON_VERSION="${PYTHON_VERSION:-3.11}"

if ! command -v "$UV_BIN" >/dev/null 2>&1; then
  printf 'ERROR: %s is required to compile Python lockfiles.\n' "$UV_BIN" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d /tmp/refresh-python-locks-XXXXXX)"
cleanup() {
  rm -rf -- "$TMP_DIR"
}
trap cleanup EXIT

# manifest|lock pairs, repository-relative
readonly PAIRS=(
  "requirements-dev.txt|requirements-dev.lock"
  ".github/ci-tools/requirements.in|.github/ci-tools/requirements.lock"
  "tools/web-doc-resolver/requirements.txt|tools/web-doc-resolver/requirements.lock"
  "fuzz/requirements.in|fuzz/requirements.lock"
)

changed=0
for pair in "${PAIRS[@]}"; do
  manifest="${pair%%|*}"
  lock="${pair##*|}"
  manifest_path="${REPO_ROOT}/${manifest}"
  lock_path="${REPO_ROOT}/${lock}"

  if [[ ! -f "$manifest_path" ]]; then
    printf 'ERROR: manifest not found: %s\n' "$manifest" >&2
    exit 1
  fi

  tmp_lock="${TMP_DIR}/$(basename "$lock")"
  (
    cd "$REPO_ROOT"
    "$UV_BIN" pip compile "$manifest" \
      --universal \
      --generate-hashes \
      --python-version "$PYTHON_VERSION" \
      --upgrade \
      --output-file "$tmp_lock"
  )

  # The generated header records the output path we passed. Rewrite the
  # temporary path back to the repository-relative lock name so the file is
  # stable and matches the committed header.
  awk -v old="$tmp_lock" -v new="$lock" \
    '{ gsub(old, new); print }' "$tmp_lock" > "${tmp_lock}.normalized"
  mv "${tmp_lock}.normalized" "$tmp_lock"

  if [[ -f "$lock_path" ]] && cmp -s "$tmp_lock" "$lock_path"; then
    printf 'up to date: %s\n' "$lock"
  else
    cp "$tmp_lock" "$lock_path"
    printf 'refreshed: %s\n' "$lock"
    changed=$((changed + 1))
  fi
done

if (( changed == 0 )); then
  printf 'All Python lockfiles are already current.\n'
else
  printf 'Refreshed %d Python lockfile(s).\n' "$changed"
fi
