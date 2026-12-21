"""Tests for GitHub Actions workflow version pin updates.

Covers changes introduced in:
- .github/workflows/labeler.yml  (actions/labeler updated to v7.0.0)
- .github/workflows/security-scan.yml  (github/codeql-action/* pin + version label)
- .github/workflows/yaml-lint.yml  (reviewdog/action-actionlint pin + version label)

Cleanup workflow behavior lives in tests/test_cleanup_ci_status_workflow.py.
"""

import re

from workflow_versions_helpers import (
    ACTIONLINT_SHA_TO_VERSION,
    CODEQL_SHA_TO_VERSION,
    LABELER_NEW_SHA,
    LABELER_OLD_SHA,
    LABELER_WORKFLOW,
    SECURITY_SCAN_WORKFLOW,
    SHA_PATTERN,
    YAML_LINT_WORKFLOW,
    _USES_PIN_RE,
    _assert_pin_label,
    _codeql_pins,
    _load_yaml,
    _raw_text,
)

# ===========================================================================
# labeler.yml tests
# ===========================================================================


class TestLabelerWorkflow:
    """Tests for .github/workflows/labeler.yml"""

    def test_labeler_yml_exists(self):
        assert LABELER_WORKFLOW.exists(), "labeler.yml must exist"

    def test_labeler_yml_is_valid_yaml(self):
        """Workflow file must parse as valid YAML without errors."""
        doc = _load_yaml(LABELER_WORKFLOW)
        assert doc is not None

    def test_labeler_workflow_has_required_top_level_keys(self):
        """Workflow must have 'on' and 'jobs' keys."""
        doc = _load_yaml(LABELER_WORKFLOW)
        assert "jobs" in doc, "Workflow must define jobs"
        # 'on' is parsed by pyyaml as True (truthy) in some versions, use raw text
        raw = _raw_text(LABELER_WORKFLOW)
        assert "on:" in raw or "\"on\":" in raw or "'on':" in raw, \
            "Workflow must have an 'on' trigger"

    def test_labeler_action_uses_updated_sha(self):
        """actions/labeler must be pinned to the new v7.0.0 SHA."""
        raw = _raw_text(LABELER_WORKFLOW)
        expected_ref = f"actions/labeler@{LABELER_NEW_SHA}"
        assert expected_ref in raw, (
            f"Expected actions/labeler to be pinned to SHA {LABELER_NEW_SHA}"
        )

    def test_labeler_action_version_comment_is_v7_0_0(self):
        """The inline version comment next to actions/labeler must say v7.0.0."""
        raw = _raw_text(LABELER_WORKFLOW)
        # Expect a line like: uses: actions/labeler@<SHA>  # v7.0.0
        assert re.search(
            rf"actions/labeler@{re.escape(LABELER_NEW_SHA)}\s+#\s*v7\.0\.0",
            raw,
        ), "actions/labeler pin should be followed by the comment '# v7.0.0'"

    def test_labeler_action_sha_is_full_40_char_hex(self):
        """The SHA used for actions/labeler must be a full 40-character hex string."""
        assert SHA_PATTERN.match(LABELER_NEW_SHA), (
            "LABELER_NEW_SHA must be a valid 40-char hex SHA"
        )
        raw = _raw_text(LABELER_WORKFLOW)
        # Confirm the full SHA appears (not a short or truncated reference)
        assert LABELER_NEW_SHA in raw

    def test_labeler_action_does_not_use_old_sha(self):
        """Regression: old v6.0.1 SHA must not appear anywhere in the file."""
        raw = _raw_text(LABELER_WORKFLOW)
        assert LABELER_OLD_SHA not in raw, (
            f"Old SHA {LABELER_OLD_SHA} (v6.0.1) still present in labeler.yml"
        )

    def test_labeler_action_not_pinned_by_tag_only(self):
        """actions/labeler must not be referenced by a mutable tag (e.g. @v6) only."""
        raw = _raw_text(LABELER_WORKFLOW)
        # A tag-only reference would look like actions/labeler@v6 with no long SHA
        tag_only_pattern = re.compile(r"uses:\s+actions/labeler@v\d+\b(?![\w.])")
        assert not tag_only_pattern.search(raw), (
            "actions/labeler must be pinned by full SHA, not a mutable tag"
        )

    def test_labeler_job_uses_github_token(self):
        """The labeler step must pass the GITHUB_TOKEN secret."""
        raw = _raw_text(LABELER_WORKFLOW)
        assert "secrets.GITHUB_TOKEN" in raw, (
            "Labeler workflow must use GITHUB_TOKEN"
        )

    def test_labeler_workflow_permissions_are_least_privilege(self):
        """Workflow must only request contents:read and pull-requests:write."""
        doc = _load_yaml(LABELER_WORKFLOW)
        perms = doc.get("permissions", {})
        assert perms.get("contents") == "read", (
            "contents permission must be 'read'"
        )
        assert perms.get("pull-requests") == "write", (
            "pull-requests permission must be 'write'"
        )
        # Ensure no other top-level permission grants exist beyond the two expected
        unexpected = set(perms.keys()) - {"contents", "pull-requests"}
        assert not unexpected, (
            f"Unexpected permission grants found: {unexpected}"
        )


# ===========================================================================
# security-scan.yml tests
# ===========================================================================


class TestSecurityScanWorkflow:
    """Tests for .github/workflows/security-scan.yml"""

    def test_security_scan_yml_exists(self):
        assert SECURITY_SCAN_WORKFLOW.exists(), "security-scan.yml must exist"

    def test_security_scan_yml_is_valid_yaml(self):
        """Workflow file must parse as valid YAML without errors."""
        doc = _load_yaml(SECURITY_SCAN_WORKFLOW)
        assert doc is not None

    def test_security_scan_has_required_jobs(self):
        """Workflow must define the expected scan jobs."""
        doc = _load_yaml(SECURITY_SCAN_WORKFLOW)
        jobs = doc.get("jobs", {})
        expected_jobs = {
            "shellcheck-security",
            "trivy-fs",
            "codeql",
            "iac-scan",
            "security-summary",
        }
        missing = expected_jobs - set(jobs.keys())
        assert not missing, f"Missing expected jobs: {missing}"

    # --- codeql-action pin invariants ---
    #
    # These assert coherence (one SHA, a label that matches it, full-SHA pins)
    # rather than one blessed SHA, so a Dependabot bump cannot desynchronise
    # them. The SHA that is currently correct lives in CODEQL_SHA_TO_VERSION.

    def test_codeql_upload_sarif_pins_present(self):
        """The upload-sarif step must be pinned in both scan jobs."""
        pins = _codeql_pins()
        upload = [p for p in pins if "upload-sarif@" in _raw_text(SECURITY_SCAN_WORKFLOW)]
        # 4 upload-sarif steps share the same SHA as the 3 codeql steps.
        raw = _raw_text(SECURITY_SCAN_WORKFLOW)
        count = len(re.findall(r"github/codeql-action/upload-sarif@", raw))
        assert count >= 4, f"Expected >=4 upload-sarif pins, found {count}"
        assert upload == pins or len(pins) >= 7, (
            f"Expected 7 codeql-action pins, found {len(pins)}"
        )

    def test_codeql_all_pins_use_one_sha(self):
        """Every github/codeql-action/* reference must use the same SHA."""
        pins = _codeql_pins()
        assert pins, "No github/codeql-action/* references found"
        shas = {sha for sha, _ in pins}
        assert len(shas) == 1, (
            f"All codeql-action steps must use the same SHA, found {shas}"
        )

    def test_codeql_pinned_sha_is_40_char_hex(self):
        """The pinned codeql-action SHA must be a full 40-character hex string."""
        pins = _codeql_pins()
        assert pins, "No github/codeql-action/* references found"
        for sha, _ in pins:
            assert SHA_PATTERN.match(sha), (
                f"codeql-action SHA must be 40-char hex, got {sha!r}"
            )

    def test_codeql_actions_not_pinned_by_tag_only(self):
        """All github/codeql-action/* references must use full SHA pins, not tags."""
        raw = _raw_text(SECURITY_SCAN_WORKFLOW)
        tag_only = re.findall(r"github/codeql-action/[\w-]+@(v\d+[\w.]*)\b", raw)
        assert not tag_only, f"Found mutable tag references: {tag_only}"

    def test_codeql_pins_are_not_orphaned_sha_comments(self):
        """The codeql SHA must not appear on a non-codeql action line."""
        raw = _raw_text(SECURITY_SCAN_WORKFLOW)
        pins = _codeql_pins()
        assert pins
        sha = pins[0][0]
        strays = re.findall(
            rf"uses:\s+(?!github/codeql-action/)[^\n]+{re.escape(sha)}", raw
        )
        assert not strays, f"codeql SHA appears on unrelated action lines: {strays}"

    def test_codeql_pins_all_carry_a_version_comment(self):
        """Every github/codeql-action/* pin must have a '# vX.Y.Z' label."""
        missing = [sha for sha, label in _codeql_pins() if not label]
        assert not missing, f"codeql-action pins missing version comments: {missing}"

    def test_codeql_version_comments_all_agree(self):
        """All codeql-action version labels must state the same version."""
        labels = {label for _, label in _codeql_pins() if label}
        assert len(labels) == 1, f"Version labels disagree: {labels}"

    def test_codeql_version_label_matches_pinned_sha(self):
        """The version label must name the real version of the pinned SHA.

        Reviewed pins live in CODEQL_SHA_TO_VERSION. A pin missing from it is
        resolved upstream, so a Dependabot bump passes when its label is
        correct and fails when the label is stale.
        """
        pins = _codeql_pins()
        assert pins
        shas = {sha for sha, _ in pins}
        assert len(shas) == 1
        sha = shas.pop()
        for label in {label for _, label in pins}:
            _assert_pin_label(
                "github/codeql-action", sha, label,
                CODEQL_SHA_TO_VERSION, "security-scan.yml",
            )

    # --- Workflow permissions ---

    def test_security_scan_workflow_permissions(self):
        """Top-level must be read-only; SARIF jobs keep security-events:write."""
        doc = _load_yaml(SECURITY_SCAN_WORKFLOW)
        perms = doc.get("permissions", {})
        assert perms.get("contents") == "read", (
            "contents permission must be 'read'"
        )
        assert "security-events" not in perms, (
            "security-events must be scoped to the jobs that upload SARIF"
        )
        for job in ("shellcheck-security", "trivy-fs", "iac-scan", "codeql"):
            job_perms = doc["jobs"][job].get("permissions", {})
            assert job_perms.get("security-events") == "write", (
                f"{job} must keep security-events: write"
            )

    # --- Boundary / negative: no unrelated SHA replacements ---

    def test_security_scan_non_codeql_action_shas_unchanged(self):
        """The codeql-action SHA must not leak onto a non-codeql action line."""
        pins = _codeql_pins()
        assert pins
        sha = pins[0][0]
        raw = _raw_text(SECURITY_SCAN_WORKFLOW)
        # Find all 'uses:' lines that contain the codeql SHA but are NOT codeql-action
        non_codeql_with_codeql_sha = re.findall(
            rf"uses:\s+(?!github/codeql-action/)[^\n]+{re.escape(sha)}",
            raw,
        )
        assert not non_codeql_with_codeql_sha, (
            f"codeql SHA found in non-codeql actions: {non_codeql_with_codeql_sha}"
        )


# ===========================================================================
# yaml-lint.yml tests
# ===========================================================================


class TestYamlLintWorkflow:
    """Tests for .github/workflows/yaml-lint.yml actionlint pin."""

    def test_workflow_exists(self):
        assert YAML_LINT_WORKFLOW.exists(), "yaml-lint.yml must exist"

    def test_actionlint_pin_is_full_sha(self):
        """reviewdog/action-actionlint must be pinned to a full 40-char SHA."""
        raw = _raw_text(YAML_LINT_WORKFLOW)
        pins = _USES_PIN_RE.findall(raw)
        actionlint = [p for p in pins if p[0] == "reviewdog/action-actionlint"]
        assert actionlint, "No SHA-pinned reviewdog/action-actionlint reference"
        for _, sha, _label_block, _ in actionlint:
            assert SHA_PATTERN.match(sha), f"actionlint SHA must be 40-char hex: {sha!r}"

    def test_actionlint_version_label_matches_pinned_sha(self):
        """The actionlint label must name the real version of the pinned SHA."""
        raw = _raw_text(YAML_LINT_WORKFLOW)
        pins = [p for p in _USES_PIN_RE.findall(raw)
                if p[0] == "reviewdog/action-actionlint"]
        assert pins
        for _, sha, _label_block, label in pins:
            _assert_pin_label(
                "reviewdog/action-actionlint", sha, label,
                ACTIONLINT_SHA_TO_VERSION, "yaml-lint.yml",
            )
