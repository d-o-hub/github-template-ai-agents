"""Guards top-level workflow token permissions against regressions.

OpenSSF Scorecard's Token-Permissions check expects every workflow to declare a
read-only top-level permissions block. Write access may be granted at job level.
"""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"

# Scorecard flags these top-level write scopes; keep them job-scoped.
WRITE_KEYS = {
    "actions",
    "checks",
    "contents",
    "security-events",
    "statuses",
}


def _workflow_documents():
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        yield path, yaml.safe_load(path.read_text(encoding="utf-8"))


def test_workflows_declare_top_level_permissions():
    missing = [
        path.name
        for path, doc in _workflow_documents()
        if "permissions" not in doc
    ]
    assert not missing, (
        "workflows missing top-level permissions: " + ", ".join(missing)
    )


def test_top_level_permissions_do_not_grant_scorecard_write_scopes():
    failures = []
    for path, doc in _workflow_documents():
        perms = doc.get("permissions")
        if perms is None:
            continue
        if isinstance(perms, str):
            if perms == "write-all":
                failures.append(f"{path.name}: {perms}")
            continue
        if not isinstance(perms, dict):
            failures.append(
                f"{path.name}: unsupported permissions value {perms!r}"
            )
            continue
        for key in sorted(WRITE_KEYS & perms.keys()):
            if perms[key] == "write":
                failures.append(f"{path.name}: {key}: write")
    assert not failures, (
        "top-level write permissions must be scoped to jobs:\n"
        + "\n".join(failures)
    )
