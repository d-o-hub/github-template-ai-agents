"""Drift tests for the committed branch-protection snapshot.

The snapshot at ``.github/main-branch-protection.json`` documents the live
ruleset (id 10252573) that gates merges to main. ADR-040 made ``CI Success``
the fail-closed aggregate a merge must satisfy, but nothing in-repo verified
that the live ruleset actually required it: the committed snapshot went stale
naming ``CI + Labels Setup`` (a context retired when the combined workflow was
split in PR #544), and the live ruleset required no checks at all, so merges
to main were only nominally gated.

These tests keep the committed snapshot honest on two axes:

1. every required check context it names is produced by some workflow in this
   repository -- a snapshot requiring a check nothing can report is stale by
   definition (the exact "green because it never ran" class ADR-040/041
   exist to kill);
2. ``CI Success`` -- the ADR-040 aggregate -- stays required.

The tests deliberately do not verify the live ruleset: that needs network
access and is the CI-status freshness protocol's job (agents-docs/CI_STATUS.md).
When the snapshot and the live ruleset disagree, re-export it with:

    gh api repos/d-o-hub/github-template-ai-agents/rulesets/10252573 \\
        > .github/main-branch-protection.json

If a required context is intentionally produced by an external integration
rather than a workflow here, add it to EXTERNAL_CONTEXTS below with a comment
naming the integration; everything else must resolve to a workflow job.
"""

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
SNAPSHOT = REPO_ROOT / ".github" / "main-branch-protection.json"
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

# Required-check contexts that are produced outside this repository.
EXTERNAL_CONTEXTS = {}

EXPECTED_AGGREGATE_CONTEXT = "CI Success"


def load_snapshot():
    with open(SNAPSHOT, encoding="utf-8") as fh:
        return json.load(fh)


def required_contexts(snapshot):
    for rule in snapshot["rules"]:
        if rule["type"] == "required_status_checks":
            return [
                entry["context"]
                for entry in rule["parameters"]["required_status_checks"]
            ]
    return []


def workflow_contexts():
    """Contexts this repository can report to branch protection.

    GitHub Actions reports each job as ``<job name>`` when the job declares
    ``name:``, and as its job id otherwise. Matrix jobs append per-value
    suffixes, which cannot be asserted statically; requiring a matrix job as
    a branch-protection check is a misconfiguration worth catching, so only
    the plain forms are collected.
    """
    contexts = set()
    for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
        with open(path, encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        jobs = doc.get("jobs") or {}
        for job_id, job in jobs.items():
            if "matrix" in (job.get("strategy") or {}):
                continue
            contexts.add(job.get("name") or job_id)
    return contexts


def test_snapshot_exists_and_parses():
    assert SNAPSHOT.is_file(), "branch-protection snapshot is missing"
    snapshot = load_snapshot()
    assert snapshot["enforcement"] == "active", (
        "snapshot ruleset must be active; if it was disabled deliberately, "
        "re-export it and update this test"
    )
    assert snapshot["target"] == "branch"


def test_snapshot_protects_main():
    snapshot = load_snapshot()
    includes = (
        snapshot.get("conditions", {}).get("ref_name", {}).get("include", [])
    )
    assert "refs/heads/main" in includes, (
        "snapshot must cover refs/heads/main"
    )


def test_required_checks_exist():
    contexts = required_contexts(load_snapshot())
    assert contexts, (
        "ruleset requires no status checks: CI does not gate merges to main "
        "(the ADR-040 fail-closed aggregate is advisory). Re-export the live "
        "ruleset after adding the required check server-side."
    )


def test_ci_success_aggregate_is_required():
    contexts = required_contexts(load_snapshot())
    assert EXPECTED_AGGREGATE_CONTEXT in contexts, (
        f"required checks are {contexts!r} but the ADR-040 aggregate "
        f"{EXPECTED_AGGREGATE_CONTEXT!r} is missing"
    )


def test_required_checks_are_producible():
    produced = workflow_contexts() | set(EXTERNAL_CONTEXTS)
    contexts = required_contexts(load_snapshot())
    dead = [c for c in contexts if c not in produced]
    assert not dead, (
        f"required checks not produced by any workflow: {dead!r}. Either the "
        "snapshot is stale (re-export the live ruleset) or it names a retired "
        "context -- the class of drift that let merges pass a check nothing "
        "could report."
    )


def test_pull_request_rule_present():
    snapshot = load_snapshot()
    types = {rule["type"] for rule in snapshot["rules"]}
    assert "pull_request" in types
    assert "required_status_checks" in types
