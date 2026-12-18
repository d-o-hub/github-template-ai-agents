"""Guards hash-pinned CI dependency installs.

OpenSSF Scorecard's Pinned-Dependencies check accepts `npm ci` (lockfile
integrity) and pip's `--require-hashes` (distribution hashes). These tests keep
the workflows on those forms and keep the lockfiles complete.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent.parent
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
CI_TOOLS = REPO_ROOT / ".github" / "ci-tools"
CI_TOOLS_MANIFEST = CI_TOOLS / "requirements.in"
CI_TOOLS_LOCK = CI_TOOLS / "requirements.lock"
NODE_PACKAGE = CI_TOOLS / "package.json"
NODE_LOCK = CI_TOOLS / "package-lock.json"
TOOL_LOCK = REPO_ROOT / "tools" / "web-doc-resolver" / "requirements.lock"
FUZZ_MANIFEST = REPO_ROOT / "fuzz" / "requirements.in"
FUZZ_LOCK = REPO_ROOT / "fuzz" / "requirements.lock"

PIP_INSTALL = re.compile(
    r"(?:^|[;&|]\s*)(?:python3?\s+-m\s+pip|pip3?)\s+install\b"
)
NPM_INSTALL = re.compile(
    r"(?:^|[;&|]\s*)npm\s+(?:install|i|install-test|update)\b"
)
HASH_LINE = re.compile(r"^\s*--hash=sha256:[0-9a-f]{64}(?:\s*\\)?$")
EXACT_PIN = re.compile(r"^[A-Za-z0-9_.-]+==[A-Za-z0-9_.+-]+$")
EXACT_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def run_scripts():
    """Yield (path, job, step, script) for every run step in workflows."""
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job_name, job in (document.get("jobs") or {}).items():
            for step in job.get("steps") or []:
                script = step.get("run")
                if script:
                    yield path, job_name, step.get("name", "<unnamed>"), script


def logical_lines(script: str):
    """Join shell continuations and drop comment-only lines."""
    buffer = ""
    for raw in script.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        line = stripped[:-1].strip() if stripped.endswith("\\") else stripped
        buffer = f"{buffer} {line}".strip() if buffer else line
        if not stripped.endswith("\\"):
            yield buffer
            buffer = ""
    if buffer:
        yield buffer


def lock_hash_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line[0].isspace() and not line.startswith("#"):
            current = line.split("=", 1)[0].strip().lower()
            counts[current] = 0
        elif current is not None and HASH_LINE.match(line):
            counts[current] += 1
    return counts


def test_pip_installs_require_hashes():
    offenders = []
    for path, job, step, script in run_scripts():
        for line in logical_lines(script):
            if PIP_INSTALL.search(line) and "--require-hashes" not in line:
                offenders.append(f"{path.name}:{job}:{step}: {line}")
    assert not offenders, (
        "pip installs must enforce --require-hashes:\n" + "\n".join(offenders)
    )


def test_npm_installs_use_a_lockfile():
    offenders = []
    for path, job, step, script in run_scripts():
        for line in logical_lines(script):
            if NPM_INSTALL.search(line):
                offenders.append(f"{path.name}:{job}:{step}: {line}")
    assert not offenders, (
        "use `npm ci` against .github/ci-tools/package-lock.json:\n"
        + "\n".join(offenders)
    )


def test_python_locks_pin_every_requirement():
    for lock in (CI_TOOLS_LOCK, TOOL_LOCK, FUZZ_LOCK):
        counts = lock_hash_counts(lock)
        assert counts, f"{lock.relative_to(REPO_ROOT)} has no requirements"
        missing = [name for name, count in counts.items() if count == 0]
        assert not missing, (
            f"{lock.relative_to(REPO_ROOT)} entries without hashes: {missing}"
        )


def test_fuzz_manifest_is_pinned_and_matches_lock():
    manifest = [
        line.strip()
        for line in FUZZ_MANIFEST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert manifest, "the fuzz runtime manifest is empty"
    offenders = [line for line in manifest if not EXACT_PIN.match(line)]
    assert not offenders, f"the fuzz manifest must use == pins: {offenders}"
    lock = FUZZ_LOCK.read_text(encoding="utf-8").lower()
    for line in manifest:
        assert line.lower() in lock, f"{line} is missing from fuzz/requirements.lock"


def test_ci_tools_manifest_is_pinned_and_matches_lock():
    manifest = [
        line.strip()
        for line in CI_TOOLS_MANIFEST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert manifest, "the CI tools manifest is empty"
    offenders = [line for line in manifest if not EXACT_PIN.match(line)]
    assert not offenders, f"the CI tools manifest must use == pins: {offenders}"
    lock = CI_TOOLS_LOCK.read_text(encoding="utf-8").lower()
    for line in manifest:
        assert line.lower() in lock, f"{line} is missing from requirements.lock"


def test_node_tools_are_exactly_pinned_and_locked():
    package = json.loads(NODE_PACKAGE.read_text(encoding="utf-8"))
    dependencies = package.get("dependencies", {})
    assert dependencies, "the CI tools package has no dependencies"
    unpinned = {
        name: version
        for name, version in dependencies.items()
        if not EXACT_VERSION.match(version)
    }
    assert not unpinned, f"node tools must use exact versions: {unpinned}"

    lock = json.loads(NODE_LOCK.read_text(encoding="utf-8"))
    assert lock.get("lockfileVersion", 0) >= 2, "expected a modern npm lockfile"
    missing = [
        name
        for name, meta in lock.get("packages", {}).items()
        if name and meta.get("resolved") and not meta.get("integrity")
    ]
    assert not missing, f"lock entries without integrity: {missing}"
    locked = lock.get("packages", {}).get("", {}).get("dependencies", {})
    assert locked == dependencies, (
        "package.json and package-lock.json dependencies differ"
    )


def test_node_overrides_are_locked():
    package = json.loads(NODE_PACKAGE.read_text(encoding="utf-8"))
    overrides = package.get("overrides", {})
    assert overrides, "security overrides must stay pinned in package.json"
    lock = json.loads(NODE_LOCK.read_text(encoding="utf-8"))
    resolved: dict[str, set[str]] = {}
    for key, meta in lock.get("packages", {}).items():
        name = key.rsplit("node_modules/", 1)[-1]
        if key.startswith("node_modules/") and "/node_modules/" not in key:
            resolved.setdefault(name, set()).add(meta.get("version"))
    for name, version in overrides.items():
        versions = resolved.get(name, set())
        assert versions == {version}, (
            f"{name} override is {version} but the lock resolves {sorted(versions)}"
        )


def test_workflows_install_the_shared_ci_tools():
    texts = {
        path.name: path.read_text(encoding="utf-8")
        for path in WORKFLOW_DIR.glob("*.yml")
    }
    for name in ("ci.yml", "harness.yml", "markdown-lint.yml", "test-init-template.yml"):
        text = texts.get(name)
        if text is None:
            continue
        assert "npm ci --prefix .github/ci-tools" in text, (
            f"{name} must install Node tools from the hash-locked package"
        )
    for name in (
        "ci.yml",
        "harness.yml",
        "test-init-template.yml",
        "yaml-lint.yml",
        "yaml-validate.yml",
    ):
        text = texts.get(name)
        if text is None:
            continue
        assert "-r .github/ci-tools/requirements.lock" in text, (
            f"{name} must install Python tools from the hash-locked manifest"
        )


def test_ci_installs_locked_skill_and_tool_requirements():
    text = (WORKFLOW_DIR / "ci.yml").read_text(encoding="utf-8")
    assert '-r "$dir/requirements.lock"' in text, (
        "the CI loop must install hash-locked skill and tool dependencies"
    )
    assert '-r "$dir/requirements.txt"' not in text, (
        "the CI loop must not install unhashed skill and tool manifests"
    )


def test_dependabot_tracks_the_node_tools_project():
    config = yaml.safe_load(
        (REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    )
    npm_updates = [
        update
        for update in config["updates"]
        if update.get("package-ecosystem") == "npm"
    ]
    assert len(npm_updates) == 1, "expected one npm update entry for ci-tools"
    update = npm_updates[0]
    assert update["directory"] == "/.github/ci-tools"
    assert update["commit-message"]["prefix"] == "ci"
    assert update["commit-message"]["include"] == "scope"
    assert {"deps", "javascript", "ci"} <= set(update["labels"])
    assert update["cooldown"]["default-days"] == 5
