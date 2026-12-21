"""Shared helpers and reviewed pin caches for workflow version tests.

Extracted from test_workflow_versions.py so focused workflow test modules can
share YAML parsing, raw-text access, and pin-label validation.
"""

import re
from pathlib import Path

import pytest
import yaml

from action_pins import resolve_tag_commit

REPO_ROOT = Path(__file__).parent.parent
LABELER_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "labeler.yml"
SECURITY_SCAN_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "security-scan.yml"
CLEANUP_CI_STATUS_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "cleanup-ci-status-prs.yml"

# SHA hashes that should be present after the PR update
LABELER_NEW_SHA = "bf12e9b00b37c5c0ca2b87b79b2daf7891dbda13"

# Old SHA hashes that must NOT appear after the update
LABELER_OLD_SHA = "b8dd2d9be0f68b860e7dae5dae7d772984eacd6d"

# Reviewed pins for github/codeql-action: SHA -> real upstream version.
#
# These tests deliberately do NOT hardcode one SHA as "the correct one". A
# previous revision did, which turned this into a one-shot migration test: any
# later Dependabot bump desynchronised it and main carried 7 permanently red
# tests. The invariant worth protecting is not a particular SHA -- that is
# Dependabot's job -- it is that the pin and its version label agree.
#
# This map is an offline cache, NOT a list of allowed SHAs. A pin missing from
# it is resolved against upstream by `_assert_pin_label`, so a dependency bot's
# bump is validated rather than blocked on a hand-written entry. Add an entry
# when you review a new pin; omitting it only costs a network call.
CODEQL_SHA_TO_VERSION = {
    "1c5b675653bb5c22dbe9b12b556ec555138e09fd": "v4.38.1",  # tag v4.38.1
    "2892aa5e19bbd11bc0cff5427e3b750a04d9e3c2": "v4.38.2",  # peeled tag v4.38.2
    "24c54180a607b1449ed407dd24f251e4e9147c8d": "v4.38.3",  # tag v4.38.3
    "6f2ac81f5cd81fe351a197ba0b00d91d03cd2aee": "v4.39.0",  # tag v4.39.0
    "9b3254085494b55a0f7c4c2b3d2d52cc712ce370": "v4.39.1",  # peeled tag v4.39.1
    "33d7b85da1a04171e211befe2c739303b9a4c066": "v4.39.3",  # tag v4.39.3
    "1bd86f2fdb4b86187fa4059f16f31a3202acc9ea": "v4.39.4",  # peeled tag v4.39.4
    "536ab0cf61cdc964bbc218ac93b5274e7c297b2c": "v4.39.7",  # peeled tag v4.39.7
}

# Same invariant for reviewdog/action-actionlint in yaml-lint.yml. Its label on
# main was `# v1` (major-only) while the pin was actually v1.76.0, which is the
# same class of drift as the codeql labels -- introduced by a hand edit, which
# never updates the trailing comment the way Dependabot does.
ACTIONLINT_SHA_TO_VERSION = {
    "320fcdd9c860767cf17fab3b20e22e739d5d02b8": "v1.76.0",  # tag v1.76.0
    "2085657ab2c7f48c58edcc767fba576f63bea76b": "v1.77.0",  # tag v1.77.0
    "a8ac3eea598697a830f7d8e701fc9fcbfde88974": "v1.80.0",  # tag v1.80.0
    "3cbf14efd750961dba35fccbf00f9e14028cb1f5": "v1.80.2",  # tag v1.80.2
    "48e36f54d8da326b83ab061aee2cc5e01b5ca46f": "v1.80.6",  # peeled tag v1.80.6
    "619a81ec64ff8c0211cd6146eb2b21e8f1d7f440": "v1.81.1",  # tag v1.81.1
    "ae857e78c1b42b3d0a49637181b09d3d56d402b4": "v1.84.1",  # tag v1.84.1
    "63472f129a96809089d4399247e62e489ab2d3ec": "v1.85.1",  # peeled tag v1.85.1
    "baca625080939c679f32b67cc19d618524b0adc2": "v1.85.2",  # peeled tag v1.85.2
}

YAML_LINT_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "yaml-lint.yml"

# Full 40-hex-char SHA pattern
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")

# A codeql-action pin plus its trailing `# vX.Y.Z` label, e.g.
# "github/codeql-action/init@<sha>   # v4.38.1"
_CODEQL_PIN_RE = re.compile(
    r"github/codeql-action/[\w-]+@([0-9a-f]{40})(\s+#\s*(v[\d.]+))?"
)

# Generic `uses: <owner>/<action>@<sha>  # vX.Y.Z` matcher.
_USES_PIN_RE = re.compile(
    r"uses:\s+(\S+)@([0-9a-f]{40})(\s+#\s*(v[\d.]+))?"
)


def _codeql_pins():
    """Return every codeql-action pin in security-scan.yml as (sha, label) pairs.

    Group 1 is the SHA, group 2 the whole '  # vX.Y.Z' label block, group 3 the
    bare version inside it.
    """
    raw = _raw_text(SECURITY_SCAN_WORKFLOW)
    return [(sha, version or None)
            for sha, _label_block, version in _CODEQL_PIN_RE.findall(raw)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_yaml(path: Path) -> dict:
    with path.open() as fh:
        return yaml.safe_load(fh)


def _raw_text(path: Path) -> str:
    return path.read_text()


def _assert_pin_label(action, sha, label, cache, workflow_name):
    """Assert the `# vX.Y.Z` label names the real version of the pinned SHA.

    `cache` holds reviewed pins so the normal path stays offline. A SHA it does
    not know -- what a dependency bot produces -- is resolved against upstream
    rather than rejected: requiring a hand-written cache entry would gate every
    bot bump on bookkeeping no bot can perform, and block its PR on a red check
    even when its label is right.
    """
    assert label, f"{action}@{sha} has no '# vX.Y.Z' label in {workflow_name}"
    if sha not in cache:
        resolved = resolve_tag_commit(action, label)
        if resolved is None:
            pytest.skip(
                f"{action}@{sha} is not a reviewed pin and upstream is "
                f"unreachable; verify its '# {label}' label by hand."
            )
        assert resolved == sha, (
            f"{action}@{sha} is not {label} upstream ({label} is {resolved}). "
            f"Correct the '# vX.Y.Z' comment in {workflow_name}."
        )
        return
    expected = cache[sha]
    assert label == expected, (
        f"{action} pin is {expected} but the comment says {label!r}. "
        f"Update the '# vX.Y.Z' comment in {workflow_name}."
    )


def _extract_action_uses(workflow: dict) -> list[str]:
    """Recursively collect all 'uses' strings from a workflow dict."""
    uses_list: list[str] = []
    if isinstance(workflow, dict):
        for key, value in workflow.items():
            if key == "uses" and isinstance(value, str):
                uses_list.append(value)
            else:
                uses_list.extend(_extract_action_uses(value))
    elif isinstance(workflow, list):
        for item in workflow:
            uses_list.extend(_extract_action_uses(item))
    return uses_list
