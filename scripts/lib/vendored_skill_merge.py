#!/usr/bin/env python3
"""Merge engine for vendored do-harness skills.

Pure file, digest, and manifest helpers shared with refresh_vendored_skills.py.
"""

from __future__ import annotations

import hashlib
import re
import subprocess  # nosec B404 -- invokes the fixed git binary with argv lists
from pathlib import Path

# Upstream path -> local path renames that are deliberate local adaptations.
RENAMES = {
    ("skill-distiller", "references/anti_ai_slop.md"): "references/avoid-ai-writing.md",
}
TEXT_REPLACEMENTS = {
    "skill-distiller": (("anti_ai_slop.md", "avoid-ai-writing.md"),),
}


Entry = tuple[bytes, int]
Indexed = tuple[str, Entry]
Plan = tuple[str, bytes | None, int | None, str | None]


class RefreshError(RuntimeError):
    """Raised when a refresh cannot complete safely."""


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
