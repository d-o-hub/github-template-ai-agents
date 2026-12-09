#!/usr/bin/env bash
# init-template.sh - Initialize a product repository from this template.
#
# The transformations live in scripts/lib/init_template.py so the same logic is
# testable with pytest. This wrapper only resolves the repository root.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

exec python3 "$REPO_ROOT/scripts/lib/init_template.py" --root "$REPO_ROOT" "$@"
