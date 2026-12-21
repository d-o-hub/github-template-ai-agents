"""Tests for .github/workflows/cleanup-ci-status-prs.yml."""

from workflow_versions_helpers import (
    CLEANUP_CI_STATUS_WORKFLOW,
    _load_yaml,
    _raw_text,
)


class TestCleanupCIStatusWorkflow:
    """Tests for .github/workflows/cleanup-ci-status-prs.yml"""

    def test_workflow_exists(self):
        assert CLEANUP_CI_STATUS_WORKFLOW.exists(), (
            "cleanup-ci-status-prs.yml must exist"
        )

    def test_workflow_is_valid_yaml(self):
        """Workflow file must parse as valid YAML without errors."""
        doc = _load_yaml(CLEANUP_CI_STATUS_WORKFLOW)
        assert doc is not None

    def test_workflow_has_descriptive_name(self):
        """Workflow name should describe its purpose."""
        doc = _load_yaml(CLEANUP_CI_STATUS_WORKFLOW)
        name = doc.get("name", "")
        assert "CI" in name.upper(), (
            f"Workflow name should mention CI cleanup: got '{name}'"
        )
        assert "clean" in name.lower(), (
            f"Workflow name should mention CI cleanup: got '{name}'"
        )

    def test_workflow_has_schedule_trigger(self):
        """Must have a schedule trigger for weekly automated runs."""
        raw = _raw_text(CLEANUP_CI_STATUS_WORKFLOW)
        assert "schedule:" in raw, "Workflow must have a schedule trigger"
        assert "cron:" in raw, "Workflow must define a cron schedule"

    def test_workflow_has_workflow_dispatch(self):
        """Must allow manual triggering via workflow_dispatch."""
        raw = _raw_text(CLEANUP_CI_STATUS_WORKFLOW)
        assert "workflow_dispatch" in raw, (
            "Workflow must have workflow_dispatch trigger"
        )

    def test_workflow_has_cleanup_job(self):
        """Must define a cleanup job that runs the cleanup script."""
        doc = _load_yaml(CLEANUP_CI_STATUS_WORKFLOW)
        jobs = doc.get("jobs", {})
        assert len(jobs) >= 1, "Workflow must define at least one job"
        raw = _raw_text(CLEANUP_CI_STATUS_WORKFLOW)
        assert "cleanup-ci-status-prs.sh" in raw, (
            "Workflow must run cleanup-ci-status-prs.sh"
        )

    def test_workflow_permissions_allow_branch_deletion(self):
        """Top-level stays read-only; the cleanup job gets the writes."""
        doc = _load_yaml(CLEANUP_CI_STATUS_WORKFLOW)
        assert doc.get("permissions", {}).get("contents") == "read", (
            "top-level contents permission must be 'read'"
        )
        perms = doc["jobs"]["cleanup"].get("permissions", {})
        assert perms.get("contents") == "write", (
            "contents permission must be 'write' for branch deletion"
        )
        assert perms.get("pull-requests") == "write", (
            "pull-requests permission must be 'write' for PR closing"
        )

    def test_workflow_has_timeout(self):
        """Must have a timeout to prevent hung runs."""
        raw = _raw_text(CLEANUP_CI_STATUS_WORKFLOW)
        assert "timeout-minutes" in raw, (
            "Workflow must have timeout-minutes set"
        )

    def test_workflow_uses_checkout_action(self):
        """Must checkout the repository before running cleanup script."""
        raw = _raw_text(CLEANUP_CI_STATUS_WORKFLOW)
        assert "actions/checkout" in raw, (
            "Workflow must use actions/checkout"
        )
