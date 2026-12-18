"""Guard Dependabot PR titles against the mandatory commitlint scope rule.

``commitlint.config.cjs`` enforces ``type(scope): subject`` (``scope-empty`` is
``never``), and the ``lint-pr-title`` job lints Dependabot titles because they
become squash-merge subjects. Dependabot omits the scope unless the update's
``commit-message`` block sets ``include: "scope"``, which is how PR #1178
arrived with the scopeless ``ci: bump the github-actions group ...`` title and
blocked on a required check no bot could satisfy by itself.

Pinning both keys on every update entry keeps newly added ecosystems from
reintroducing the same trap: without an explicit prefix, Dependabot detects a
style from the repository and the generated title is not guaranteed to carry a
scope.
"""

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
DEPENDABOT_CONFIG = REPO_ROOT / ".github" / "dependabot.yml"

# The scope Dependabot appends for production dependency updates. The exact
# value is informational here; the invariant is that a scope is present.
EXPECTED_SCOPE = "deps"


def load_config():
    with open(DEPENDABOT_CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def update_entries():
    return load_config()["updates"]


def test_dependabot_config_parses():
    config = load_config()
    assert config["version"] == 2
    assert config["updates"], "dependabot.yml must define at least one update"


def test_every_update_pins_a_scoped_commit_message():
    offenders = []
    for update in update_entries():
        ecosystem = update.get("package-ecosystem", "<unknown>")
        message = update.get("commit-message") or {}
        if not message.get("prefix"):
            offenders.append(f"{ecosystem}: missing commit-message.prefix")
        if message.get("include") != "scope":
            offenders.append(f"{ecosystem}: commit-message.include is not 'scope'")
    assert not offenders, (
        "commitlint requires type(scope): subject for PR titles, so every "
        "Dependabot update needs an explicit scoped commit message:\n  "
        + "\n  ".join(offenders)
    )


def test_every_update_has_a_cooldown_and_semver_groups():
    expected_cooldown = {
        "default-days": 5,
        "semver-major-days": 14,
        "semver-minor-days": 5,
        "semver-patch-days": 3,
    }
    for update in update_entries():
        ecosystem = update.get("package-ecosystem", "<unknown>")
        directory = update.get("directory", "<unknown>")
        assert update.get("cooldown") == expected_cooldown, (
            f"{ecosystem}@{directory}: delayed releases need a cooldown window"
        )
        groups = update.get("groups") or {}
        assert any(
            set(group.get("update-types", [])) == {"minor", "patch"}
            for group in groups.values()
        ), f"{ecosystem}@{directory}: minor and patch updates must be grouped"
        assert any(
            group.get("applies-to") == "security-updates"
            for group in groups.values()
        ), f"{ecosystem}@{directory}: security updates need a separate group"


def test_prefixes_compose_a_single_conventional_scope():
    for update in update_entries():
        ecosystem = update.get("package-ecosystem", "<unknown>")
        prefix = update["commit-message"]["prefix"]
        assert "(" not in prefix and ")" not in prefix, (
            f"{ecosystem}: prefix {prefix!r} must not embed a scope; "
            "include: 'scope' appends one"
        )
        title = f"{prefix}({EXPECTED_SCOPE}): bump the github-actions group"
        assert re.match(r"^[a-z]+\([^)]+\): .+", title), (
            f"{ecosystem}: generated title is not a conventional commit: {title!r}"
        )
