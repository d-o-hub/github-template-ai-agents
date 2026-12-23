"""Fixtures for the ci.yml publication split (#1261).

The required ``CI Success`` check (job ``ci-success``) evaluates the untrusted
event tree — a same-repository or fork ``pull_request`` merge commit, or a
dispatched branch — with a read-only token and no persisted credentials. Only
the ``ci-status-publisher`` job holds write grants, and its job-level event/ref
condition confines it to trusted main runs.

The publisher condition is evaluated here with a small purpose-built parser so
the event/ref matrix is tested against the workflow's actual expression rather
than a copy of it.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PRODUCER = REPO_ROOT / "scripts" / "update-ci-status.py"

VALIDATION_JOBS = ["quality-gate", "test", "make-ci-clean"]
MAIN_REF = "refs/heads/main"

# (label, github.event_name, github.ref, publisher should run)
SCENARIOS = [
    ("same-repository pull_request", "pull_request", "refs/pull/1261/merge", False),
    ("fork pull_request", "pull_request", "refs/pull/1261/merge", False),
    ("push to main", "push", MAIN_REF, True),
    ("push to develop", "push", "refs/heads/develop", False),
    ("push to release branch", "push", "refs/heads/release/1.2.3", False),
    ("workflow_dispatch on main", "workflow_dispatch", MAIN_REF, True),
    (
        "workflow_dispatch on automation branch",
        "workflow_dispatch",
        "refs/heads/ci/ci-status-update",
        False,
    ),
]


def load_workflow():
    with open(CI_WORKFLOW, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


# --- Minimal evaluator for the publisher's job-level `if` expression ---------
# Supports exactly the construct the workflow uses: always(), github.* == '...',
# &&, ||, and parentheses. Anything else is a test failure, not a silent pass.

_TOKEN_RE_ERROR = "unsupported token in publisher if-condition"


def _tokenize(expression):
    tokens = []
    i = 0
    while i < len(expression):
        char = expression[i]
        if char.isspace():
            i += 1
        elif expression.startswith("&&", i) or expression.startswith("||", i):
            tokens.append(expression[i : i + 2])
            i += 2
        elif char in "()":
            tokens.append(char)
            i += 1
        elif char == "'":
            end = expression.index("'", i + 1)
            tokens.append(("string", expression[i + 1 : end]))
            i = end + 1
        elif char.isalpha() or char == "_":
            end = i
            while end < len(expression) and (
                expression[end].isalnum() or expression[end] in "._"
            ):
                end += 1
            tokens.append(("ident", expression[i:end]))
            i = end
        elif expression.startswith("==", i):
            tokens.append("==")
            i += 2
        else:
            raise AssertionError(f"{_TOKEN_RE_ERROR}: {char!r} in {expression!r}")
    return tokens


class _Parser:
    def __init__(self, tokens, context):
        self.tokens = tokens
        self.pos = 0
        self.context = context

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self):
        token = self.peek()
        self.pos += 1
        return token

    def parse(self):
        result = self.parse_or()
        if self.pos != len(self.tokens):
            raise AssertionError(f"trailing tokens: {self.tokens[self.pos:]!r}")
        return result

    def parse_or(self):
        result = self.parse_and()
        while self.peek() == "||":
            self.next()
            result = self.parse_and() or result
        return result

    def parse_and(self):
        result = self.parse_primary()
        while self.peek() == "&&":
            self.next()
            result = self.parse_primary() and result
        return result

    def parse_primary(self):
        token = self.next()
        if token == "(":
            result = self.parse_or()
            assert self.next() == ")", "unbalanced parentheses"
            return result
        if token == ("ident", "always"):
            assert self.next() == "(" and self.next() == ")"
            return True
        if isinstance(token, tuple) and token[0] == "ident":
            assert self.next() == "==", f"expected == after {token[1]!r}"
            value = self.next()
            assert isinstance(value, tuple) and value[0] == "string"
            return self.context.get(token[1]) == value[1]
        raise AssertionError(f"unexpected token: {token!r}")


def evaluate_condition(expression, event_name, ref):
    tokens = _tokenize(expression)
    context = {"github.event_name": event_name, "github.ref": ref}
    return _Parser(tokens, context).parse()


def run_producer(args, needs, cwd):
    env = {
        **os.environ,
        "NEEDS_JSON": json.dumps(needs),
        "WORKFLOW_URL": "https://example.test/actions/runs/1",
        "CI_STATUS_ALLOWED_SKIPS": "",
    }
    return subprocess.run(  # nosec B603
        [sys.executable, str(PRODUCER), *args],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
    )


class TestPublisherConditionMatrix(unittest.TestCase):
    """The publisher runs only on trusted main runs (#1261 checklist)."""

    @classmethod
    def setUpClass(cls):
        cls.workflow = load_workflow()
        cls.publisher = cls.workflow["jobs"]["ci-status-publisher"]

    def test_condition_matches_every_scenario(self):
        expression = self.publisher["if"]
        for label, event_name, ref, expected in SCENARIOS:
            with self.subTest(scenario=label):
                self.assertIs(
                    evaluate_condition(expression, event_name, ref),
                    expected,
                    f"publisher condition mismatch for {label} ({event_name} {ref})",
                )

    def test_condition_is_guarded_by_always_so_failures_still_publish(self):
        # A red main run must still regenerate and persist the failing artifact.
        self.assertTrue(self.publisher["if"].lstrip().startswith("always()"))

    def test_publisher_needs_the_validation_jobs_directly(self):
        self.assertEqual(self.publisher["needs"], VALIDATION_JOBS)

    def test_publisher_grants_match_the_persist_script(self):
        self.assertEqual(
            self.publisher["permissions"],
            {"contents": "write", "pull-requests": "write", "statuses": "write"},
        )

    def test_publisher_regenerates_from_its_own_needs_context(self):
        steps = self.publisher["steps"]
        regenerate = next(
            (s for s in steps if s.get("run") == "python3 scripts/update-ci-status.py"),
            None,
        )
        self.assertIsNotNone(regenerate, "publisher must regenerate the artifact")
        self.assertEqual(regenerate["env"]["NEEDS_JSON"], "${{ toJSON(needs) }}")
        persist = next(
            (s for s in steps if s.get("run") == "./scripts/persist-ci-status.sh"),
            None,
        )
        self.assertIsNotNone(persist, "publisher must persist via the script")
        self.assertEqual(persist["env"]["GH_TOKEN"], "${{ github.token }}")


class TestCiSuccessGateStaysReadOnly(unittest.TestCase):
    """The required check never holds write grants or persisted credentials."""

    @classmethod
    def setUpClass(cls):
        cls.workflow = load_workflow()
        cls.job = cls.workflow["jobs"]["ci-success"]

    def test_required_check_keeps_its_name(self):
        self.assertEqual(self.job["name"], "CI Success")

    def test_permissions_are_read_only(self):
        permissions = self.job.get("permissions", {})
        self.assertNotIn("write", permissions.values())
        self.assertEqual(permissions.get("contents"), "read")

    def test_checkout_does_not_persist_credentials(self):
        checkout = next(
            (s for s in self.job["steps"] if "actions/checkout@" in s.get("uses", "")),
            None,
        )
        self.assertIsNotNone(checkout)
        self.assertIs(checkout["with"]["persist-credentials"], False)

    def test_gate_still_asserts_every_dependency(self):
        gate = next(
            (s for s in self.job["steps"] if "--check" in s.get("run", "")),
            None,
        )
        self.assertIsNotNone(gate, "ci-success must keep the --check gate")
        self.assertEqual(gate["env"]["NEEDS_JSON"], "${{ toJSON(needs) }}")
        self.assertEqual(self.job["if"], "always()")
        self.assertEqual(self.job["needs"], VALIDATION_JOBS)

    def test_top_level_permissions_stay_read_only(self):
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})


class TestGateVerdictFixtures(unittest.TestCase):
    """Main success/failure/skip fixtures through the real producer."""

    def test_failed_validation_stays_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            needs = {
                "quality-gate": {"result": "success"},
                "test": {"result": "failure"},
                "make-ci-clean": {"result": "success"},
            }
            check = run_producer(["--check"], needs, tmp)
            self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
            self.assertIn("CI gate NOT satisfied", check.stderr)

    def test_all_skipped_run_is_unknown_not_passing(self):
        with tempfile.TemporaryDirectory() as tmp:
            needs = {job: {"result": "skipped"} for job in VALIDATION_JOBS}
            result = run_producer([], needs, tmp)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            artifact_path = Path(tmp) / ".github" / "ci-status" / "ci-status.json"
            with open(artifact_path, encoding="utf-8") as handle:
                artifact = json.load(handle)
            self.assertEqual(artifact["status"], "unknown")
            self.assertIs(artifact["validated"], False)
            self.assertEqual(
                sorted(artifact["unallowed_skips"]), sorted(VALIDATION_JOBS)
            )

    def test_successful_main_run_is_passing(self):
        with tempfile.TemporaryDirectory() as tmp:
            needs = {job: {"result": "success"} for job in VALIDATION_JOBS}
            result = run_producer([], needs, tmp)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            artifact_path = Path(tmp) / ".github" / "ci-status" / "ci-status.json"
            with open(artifact_path, encoding="utf-8") as handle:
                artifact = json.load(handle)
            self.assertEqual(artifact["status"], "passing")
            self.assertIs(artifact["validated"], True)


if __name__ == "__main__":
    unittest.main()
