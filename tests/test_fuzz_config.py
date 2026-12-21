"""Guards for the Atheris fuzz target and ClusterFuzzLite configuration."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import yaml

REPO_ROOT = Path(__file__).parent.parent
FUZZ_TARGET = REPO_ROOT / "fuzz" / "fuzz_skill_frontmatter.py"
CORPUS_DIR = REPO_ROOT / "fuzz" / "corpus" / "skill_frontmatter"
CFLITE_DIR = REPO_ROOT / ".clusterfuzzlite"
CFLITE_PROJECT = CFLITE_DIR / "project.yaml"
CFLITE_DOCKERFILE = CFLITE_DIR / "Dockerfile"
CFLITE_BUILD = CFLITE_DIR / "build.sh"
FUZZ_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "fuzz.yml"

DIGEST_PIN = re.compile(
    r"^gcr\.io/oss-fuzz-base/base-builder-python@sha256:[0-9a-f]{64}$"
)


def _load_fuzz_target(monkeypatch):
    """Import the target with a stubbed Atheris runtime."""

    class FakeFuzzedDataProvider:
        def __init__(self, data: bytes) -> None:
            self._data = data

        def remaining_bytes(self) -> int:
            return len(self._data)

        def ConsumeBytes(self, count: int) -> bytes:
            result = self._data[:count]
            self._data = self._data[count:]
            return result

    fake_atheris = ModuleType("atheris")
    fake_atheris.instrument_all = lambda: None
    fake_atheris.FuzzedDataProvider = FakeFuzzedDataProvider
    fake_atheris.Setup = lambda *args, **kwargs: []
    fake_atheris.Fuzz = lambda: None
    monkeypatch.setitem(sys.modules, "atheris", fake_atheris)

    spec = importlib.util.spec_from_file_location(
        "fuzz_skill_frontmatter_under_test", FUZZ_TARGET
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    path_before = list(sys.path)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path_before
    return module


def test_fuzz_target_uses_atheris_entrypoint():
    source = FUZZ_TARGET.read_text(encoding="utf-8")
    assert re.search(r"^import atheris$", source, re.MULTILINE)
    assert "atheris.instrument_all()" in source
    assert "atheris.Setup(sys.argv, test_one_input" in source
    assert "atheris.Fuzz()" in source


def test_fuzz_target_only_catches_expected_parser_errors():
    source = FUZZ_TARGET.read_text(encoding="utf-8")
    assert "except (FrontmatterError, RecursionError):" in source
    assert "except Exception" not in source
    assert not re.search(r"^\s*except\s*:", source, re.MULTILINE)


def test_fuzz_target_handles_seed_corpus_and_malformed_documents(monkeypatch):
    module = _load_fuzz_target(monkeypatch)
    assert CORPUS_DIR.is_dir()
    seeds = sorted(CORPUS_DIR.glob("*.md"))
    assert seeds
    for seed in seeds:
        module.test_one_input(seed.read_bytes())
    module.test_one_input(b"not frontmatter")
    module.test_one_input(b"---\nname: [unclosed\ndescription: \"unterminated\n---\n")


def test_clusterfuzzlite_project_targets_python():
    project = yaml.safe_load(CFLITE_PROJECT.read_text(encoding="utf-8"))
    assert project.get("language") == "python"


def test_clusterfuzzlite_dockerfile_pins_base_image_by_digest():
    from_lines = [
        line.strip()
        for line in CFLITE_DOCKERFILE.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("FROM ")
    ]
    assert from_lines, "ClusterFuzzLite Dockerfile must declare a base image"
    for line in from_lines:
        image = line.split()[1]
        assert DIGEST_PIN.match(image), (
            f"base image must be pinned by 64-hex digest: {image!r}"
        )


def test_clusterfuzzlite_build_script_hash_locks_runtime_and_builds_target():
    script = CFLITE_BUILD.read_text(encoding="utf-8")
    assert "--require-hashes" in script
    assert "--only-binary=:all:" in script
    assert "fuzz/requirements.lock" in script
    assert "fuzz_skill_frontmatter" in script
    assert "fuzz/corpus/skill_frontmatter" in script


def test_fuzz_workflow_declares_read_only_permissions_timeouts_and_pins():
    workflow = yaml.safe_load(FUZZ_WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read"}
    assert "concurrency" in workflow
    jobs = workflow["jobs"]
    assert {"atheris", "clusterfuzzlite"} <= set(jobs)
    for job_name, job in jobs.items():
        assert job.get("timeout-minutes"), f"{job_name} needs timeout-minutes"
        assert job.get("permissions") == {"contents": "read"}

    raw = FUZZ_WORKFLOW.read_text(encoding="utf-8")
    uses = re.findall(r"^\s*uses:\s+(\S+)(?:\s+#\s*(\S+))?$", raw, re.MULTILINE)
    assert uses, "fuzz workflow should use pinned checkout/setup actions"
    for action, label in uses:
        assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", action), action
        assert label is not None, action
        assert re.fullmatch(r"v\d+\.\d+\.\d+", label), action
    assert "--require-hashes" in raw
    assert "-r fuzz/requirements.lock" in raw
    assert ".clusterfuzzlite/Dockerfile" in raw
    assert ".dockerignore" in raw
    assert "workflow_dispatch:" in raw
    assert "schedule:" in raw
    assert "cron:" in raw


def test_dockerignore_keeps_the_fuzz_build_context_small():
    dockerignore = REPO_ROOT / ".dockerignore"
    assert dockerignore.is_file()
    patterns = {
        line.strip()
        for line in dockerignore.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert {".git", ".github", ".agents", "plans"} <= patterns
    assert "scripts" not in patterns
    assert "fuzz" not in patterns
    assert ".clusterfuzzlite" not in patterns
