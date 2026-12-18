#!/usr/bin/env python3
"""Deterministically re-vendor managed do-harness skills.

Each pin in ``.agents/skills-manifest.toml`` records the upstream commit the
local managed tree was based on. This helper performs a file-by-file three-way
merge between that base, the requested upstream release, and the local tree,
which preserves local adaptations instead of overwriting them. A conflict
aborts before any write so a human resolves it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess  # nosec B404 -- invokes the fixed git binary with argv lists
import sys
import tempfile
import urllib.request
from pathlib import Path

DEFAULT_UPSTREAM_URL = "https://github.com/d-o-hub/do-harness.git"
ASSET = "do-harness-{tag}-x86_64-unknown-linux-musl.tar.gz"

# Upstream path -> local path renames that are deliberate local adaptations.
RENAMES = {
    ("skill-distiller", "references/anti_ai_slop.md"): "references/avoid-ai-writing.md",
}
TEXT_REPLACEMENTS = {
    "skill-distiller": (("anti_ai_slop.md", "avoid-ai-writing.md"),),
}

SEMVER_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
COMMIT_SHA = re.compile(r"^[0-9a-f]{40}$")

Entry = tuple[bytes, int]
Indexed = tuple[str, Entry]
Plan = tuple[str, bytes | None, int | None, str | None]


class RefreshError(RuntimeError):
    """Raised when a refresh cannot complete safely."""


def validate_upstream_url(url: str) -> str:
    """Allow only the canonical upstream or an existing absolute local fixture."""
    if url == DEFAULT_UPSTREAM_URL:
        return url
    candidate = Path(url)
    if candidate.is_absolute() and candidate.is_dir():
        return str(candidate.resolve())
    raise RefreshError(f"unsupported upstream URL: {url}")


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(  # nosec B603 B607 -- fixed git binary, argv list
        ["git", "-C", str(repo), *args], check=False, capture_output=True
    )
    if check and result.returncode != 0:
        raise RefreshError(
            f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}"
        )
    return result


def git_remote(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # nosec B603 B607 -- fixed git binary, argv list
        ["git", *args], check=False, capture_output=True
    )


def parse_manifest(text: str) -> list[dict[str, str]]:
    import tomllib

    data = tomllib.loads(text)
    return list(data.get("skills", []))


def latest_tag(url: str) -> str:
    url = validate_upstream_url(url)
    result = git_remote("ls-remote", "--tags", "--refs", "--", url)
    if result.returncode != 0:
        raise RefreshError(
            f"could not list upstream tags: {result.stderr.decode(errors='replace').strip()}"
        )
    tags = []
    for line in result.stdout.decode().splitlines():
        tag = line.rsplit("refs/tags/", 1)[-1]
        match = SEMVER_TAG.match(tag)
        if match:
            tags.append((tuple(int(part) for part in match.groups()), tag))
    if not tags:
        raise RefreshError(f"no semver release tags found at {url}")
    return max(tags)[1]


def clone_upstream(url: str, tag: str, target: Path) -> None:
    url = validate_upstream_url(url)
    result = git_remote(
        "clone", "--quiet", "--single-branch", "--branch", tag,
        "--depth", "1", "--", url, str(target),
    )
    if result.returncode != 0:
        raise RefreshError(
            f"could not clone {url}@{tag}: {result.stderr.decode(errors='replace').strip()}"
        )


def ensure_commit(repo: Path, commit: str) -> None:
    if git(repo, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode == 0:
        return
    result = git(repo, "fetch", "--quiet", "--depth", "1", "origin", commit, check=False)
    if result.returncode != 0:
        git(repo, "fetch", "--quiet", "origin", commit)


def tree_files(repo: Path, commit: str, path: str) -> dict[str, Entry]:
    result = git(repo, "ls-tree", "-r", "-z", commit, "--", path)
    files: dict[str, Entry] = {}
    for entry in result.stdout.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode_rest = meta.split()
        if mode_rest[1] != b"blob":
            continue
        rel = name.decode()[len(path) + 1 :]
        content = git(repo, "show", f"{commit}:{name.decode()}").stdout
        files[rel] = (content, int(mode_rest[0], 8))
    return files


def local_files(root: Path) -> dict[str, Entry]:
    files: dict[str, Entry] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            files[rel] = (path.read_bytes(), path.stat().st_mode & 0o777)
    return files


def translate_name(skill: str, rel: str, reverse: bool = False) -> str:
    for (rename_skill, upstream), local in RENAMES.items():
        if rename_skill != skill:
            continue
        if reverse and rel == local:
            return upstream
        if not reverse and rel == upstream:
            return local
    return rel


def adapt_text(skill: str, content: bytes) -> bytes:
    for old, new in TEXT_REPLACEMENTS.get(skill, ()):
        content = content.replace(old.encode(), new.encode())
    return content


def merge_file(temp: Path, local: bytes, base: bytes, target: bytes) -> tuple[bytes | None, bool]:
    ours, ancestor, theirs = temp / "ours", temp / "base", temp / "theirs"
    ours.write_bytes(local)
    ancestor.write_bytes(base)
    theirs.write_bytes(target)
    result = subprocess.run(  # nosec B603 B607 -- fixed git binary, argv list
        [
            "git", "merge-file", "-p", "-L", "local", "-L", "upstream-base",
            "-L", "upstream-target", str(ours), str(ancestor), str(theirs),
        ],
        check=False, capture_output=True,
    )
    if result.returncode == 0:
        return result.stdout, False
    return None, True


def _plan_delete(
    skill: str, rel: str, base_entry: Indexed | None, local_entry: Entry | None,
    base_content: bytes | None, local_content: bytes | None,
) -> Plan:
    if local_entry is None:
        return ("pop", None, None, None)
    if base_entry is not None and local_content == base_content:
        return ("pop", None, None, f"remove {skill}/{rel}")
    raise RefreshError(
        f"{skill}: upstream deleted {rel} but local content differs; resolve manually"
    )


def _plan_update(
    skill: str, rel: str, temp: Path, base_entry: Indexed | None, target_entry: Indexed,
    local_entry: Entry | None, base_content: bytes | None, target_content: bytes,
    local_content: bytes | None,
) -> Plan | None:
    if local_entry is None:
        if base_entry is None:
            return ("set", target_content, target_entry[1][1], f"add {skill}/{rel}")
        raise RefreshError(f"{skill}: local file {rel} is missing while upstream changed it")
    if base_entry is not None and local_content == base_content:
        return ("set", target_content, local_entry[1], f"update {skill}/{rel}")
    if base_entry is None:
        if local_content == target_content:
            return None
        raise RefreshError(
            f"{skill}: both local and upstream added {rel} with different content"
        )
    merged, conflicted = merge_file(
        temp, local_content or b"", base_content or b"", target_content
    )
    if conflicted or merged is None:
        raise RefreshError(f"{skill}: three-way merge conflicted in {rel}; resolve manually")
    if merged == local_content:
        return None
    return ("set", merged, local_entry[1], f"merge {skill}/{rel}")


def _plan_change(
    skill: str, rel: str, temp: Path, base_entry: Indexed | None,
    target_entry: Indexed | None, local_entry: Entry | None,
) -> Plan | None:
    base_content = adapt_text(skill, base_entry[1][0]) if base_entry else None
    target_content = adapt_text(skill, target_entry[1][0]) if target_entry else None
    local_content = local_entry[0] if local_entry else None
    if base_content == target_content:
        if target_entry is not None and local_entry is None:
            raise RefreshError(
                f"{skill}: local file {rel} is missing; cannot preserve deletion automatically"
            )
        return None
    if target_entry is None:
        return _plan_delete(
            skill, rel, base_entry, local_entry, base_content, local_content
        )
    return _plan_update(
        skill, rel, temp, base_entry, target_entry, local_entry,
        base_content, target_content or b"", local_content,
    )


def merge_skill(
    skill: str, upstream: Path, base_commit: str, target_commit: str,
    upstream_path: str, local_root: Path,
) -> tuple[dict[str, Entry], list[str]]:
    base = tree_files(upstream, base_commit, upstream_path)
    target = tree_files(upstream, target_commit, upstream_path)
    local = local_files(local_root)

    # Index upstream trees by the local path they map to.
    base_by_local = {
        translate_name(skill, rel): (rel, value) for rel, value in base.items()
    }
    target_by_local = {
        translate_name(skill, rel): (rel, value) for rel, value in target.items()
    }

    final = dict(local)
    changes: list[str] = []
    all_paths = sorted(set(local) | set(base_by_local) | set(target_by_local))
    with tempfile.TemporaryDirectory(prefix="merge-skill-") as tmp:
        temp = Path(tmp)
        for rel in all_paths:
            plan = _plan_change(
                skill, rel, temp, base_by_local.get(rel),
                target_by_local.get(rel), local.get(rel),
            )
            if plan is None:
                continue
            action, content, mode, change = plan
            if action == "pop":
                final.pop(rel, None)
            else:
                final[rel] = (content or b"", mode or 0)
            if change:
                changes.append(change)
    return final, changes


def tree_digest(files: dict[str, Entry]) -> str:
    digest = hashlib.sha256()
    for rel in sorted(files):
        file_hash = hashlib.sha256(files[rel][0]).hexdigest()
        digest.update(f"{rel}\0{file_hash}\n".encode())
    return digest.hexdigest()


def apply_tree(root: Path, files: dict[str, Entry]) -> None:
    existing = {
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    }
    for rel in existing - set(files):
        (root / rel).unlink()
    for rel, (content, mode) in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != content:
            path.write_bytes(content)
        path.chmod(mode)
    for directory in sorted(root.rglob("*"), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


MANIFEST_PIN_FIELDS = ("version", "commit", "content_sha256")


def _updated_manifest_line(
    line: str, current: str | None, updates: dict[str, dict[str, str]]
) -> str:
    if current not in updates:
        return line
    for key in MANIFEST_PIN_FIELDS:
        if re.match(rf"^{key}\s*=", line):
            return f'{key} = "{updates[current][key]}"\n'
    return line


def update_manifest(text: str, updates: dict[str, dict[str, str]]) -> str:
    output: list[str] = []
    current: str | None = None
    for line in text.splitlines(keepends=True):
        if line.strip() == "[[skills]]":
            current = None
            output.append(line)
            continue
        name_match = re.match(r'^name\s*=\s*"([^"]+)"', line)
        if name_match:
            current = name_match.group(1)
            output.append(line)
            continue
        output.append(_updated_manifest_line(line, current, updates))
    return "".join(output)


def fetch_pin_sha(tag: str) -> str:
    if not SEMVER_TAG.match(tag):
        raise RefreshError(f"invalid release tag: {tag}")
    url = f"https://github.com/d-o-hub/do-harness/releases/download/{tag}/checksums.txt"
    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # nosec B310
            checksums = response.read().decode()
    except Exception as exc:  # noqa: BLE001 - surface a clear refresh failure
        raise RefreshError(f"could not fetch {url}: {exc}") from exc
    asset = ASSET.format(tag=tag)
    for line in checksums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == asset:
            return parts[0]
    raise RefreshError(f"checksums.txt has no entry for {asset}")


def _pin_update(repo_root: Path, tag: str) -> tuple[Path, str] | None:
    pin_path = repo_root / ".github" / "do-harness-pin.json"
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    current_tag = pin.get("tag", "")
    if not (SEMVER_TAG.match(tag) and SEMVER_TAG.match(current_tag)):
        return None
    current = tuple(int(part) for part in current_tag.lstrip("v").split("."))
    if tuple(int(part) for part in tag.lstrip("v").split(".")) <= current:
        return None
    pin_text = json.dumps(
        {"tag": tag, "sha256": fetch_pin_sha(tag)}, indent=2
    ) + "\n"
    return pin_path, pin_text


def _process_entry(
    repo_root: Path, upstream: Path, entry: dict[str, str], tag: str,
    target_commit: str, version: str,
) -> tuple[Path, dict[str, Entry], list[str], dict[str, str]] | None:
    name = entry.get("name", "")
    path = entry.get("path", "")
    upstream_path = entry.get("upstream_path", "")
    current_commit = entry.get("commit", "")
    if not (name and path and upstream_path and current_commit):
        raise RefreshError(f"incomplete manifest entry: {entry}")
    if not COMMIT_SHA.match(current_commit):
        raise RefreshError(f"{name}: invalid pinned commit: {current_commit}")
    ensure_commit(upstream, current_commit)
    is_ahead = git(
        upstream, "merge-base", "--is-ancestor", target_commit, current_commit, check=False
    ).returncode == 0
    if is_ahead and current_commit != target_commit:
        print(f"{name}: pinned commit {current_commit[:12]} is newer than {tag}; skipping")
        return None
    local_root = repo_root / path
    if not local_root.is_dir():
        raise RefreshError(f"{name}: local skill directory missing: {path}")
    final, changes = merge_skill(
        name, upstream, current_commit, target_commit, upstream_path, local_root
    )
    digest = tree_digest(final)
    changed_pin = (
        current_commit != target_commit
        or entry.get("version") != version
        or entry.get("content_sha256") != digest
    )
    if not (changes or changed_pin):
        return None
    update = {"version": version, "commit": target_commit, "content_sha256": digest}
    if changed_pin:
        changes = [*changes, f"pin {name} -> {version} @ {target_commit[:12]}"]
    return local_root, final, changes, update


def _collect_staged(
    repo_root: Path, upstream: Path, entries: list[dict[str, str]], tag: str,
    target_commit: str, version: str,
) -> tuple[dict[str, dict[str, str]], list[tuple[Path, dict[str, Entry]]], list[str]]:
    manifest_updates: dict[str, dict[str, str]] = {}
    staged: list[tuple[Path, dict[str, Entry]]] = []
    all_changes: list[str] = []
    for entry in entries:
        result = _process_entry(repo_root, upstream, entry, tag, target_commit, version)
        if result is None:
            continue
        local_root, final, changes, update = result
        manifest_updates[entry.get("name", "")] = update
        staged.append((local_root, final))
        all_changes.extend(changes)
    return manifest_updates, staged, all_changes


def refresh(repo_root: Path, requested_tag: str | None, update_pin: bool) -> tuple[str, list[str]]:
    manifest_path = repo_root / ".agents" / "skills-manifest.toml"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    entries = parse_manifest(manifest_text)
    if not entries:
        raise RefreshError("skills manifest has no [[skills]] entries")

    url = validate_upstream_url(DEFAULT_UPSTREAM_URL)
    tag = requested_tag or latest_tag(url)
    if not SEMVER_TAG.match(tag):
        raise RefreshError(f"invalid release tag: {tag}")
    version = tag.lstrip("v")

    with tempfile.TemporaryDirectory(prefix="do-harness-upstream-") as tmp:
        upstream = Path(tmp) / "repo"
        clone_upstream(url, tag, upstream)
        target_commit = git(upstream, "rev-parse", f"{tag}^{{commit}}").stdout.decode().strip()
        manifest_updates, staged, all_changes = _collect_staged(
            repo_root, upstream, entries, tag, target_commit, version
        )
        pin_update = _pin_update(repo_root, tag) if update_pin else None
        if staged:
            for local_root, final in staged:
                apply_tree(local_root, final)
            manifest_path.write_text(
                update_manifest(manifest_text, manifest_updates), encoding="utf-8"
            )
            all_changes.append(".agents/skills-manifest.toml")
        if pin_update:
            pin_path, pin_text = pin_update
            pin_path.write_text(pin_text, encoding="utf-8")
            all_changes.append(".github/do-harness-pin.json")
    return tag, all_changes


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_root", type=Path)
    parser.add_argument("--tag")
    parser.add_argument("--update-pin", action="store_true")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    try:
        tag, changes = refresh(repo_root, args.tag, args.update_pin)
    except RefreshError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if changes:
        print(f"Refreshed vendored skills to {tag}:")
        for change in changes:
            print(f"  {change}")
    else:
        print(f"Vendored skills are already current with {tag}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
