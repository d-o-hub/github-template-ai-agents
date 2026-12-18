#!/usr/bin/env bash
# refresh_vendored_skills.sh - sync vendored do-harness skills to a release.
#
# Applies upstream changes since each skill's pinned commit with a three-way
# merge so local adaptations (frontmatter fields, extra eval cases, renamed
# references) survive. Refuses to write on conflicts; refreshes manifest pins
# and digests on success.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly REPO_ROOT

exec python3 "$REPO_ROOT/scripts/lib/refresh_vendored_skills.py" "$REPO_ROOT" "$@"
