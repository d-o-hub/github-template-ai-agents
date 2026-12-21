"""Aggregate web-research JSON outputs into ``_summary.json``.

Invoked by ``scripts/swarm-worktree-web-research.sh`` after batch resolution.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from paths import PathValidationError, validate_safe_path


def build_summary(output_dir: Path) -> dict:
    results = []
    total_score = 0
    count = 0
    paid_count = 0
    cache_hits = 0

    for json_file in output_dir.glob("*.json"):
        if json_file.name.startswith("_"):
            continue
        try:
            with json_file.open(encoding="utf-8") as handle:
                data = json.load(handle)
                results.append(data)
                result = data.get("result", {})
                total_score += result.get("score", 0)
                count += 1
                metrics = result.get("metrics", {})
                if metrics.get("paid_usage"):
                    paid_count += 1
                if metrics.get("cache_hit"):
                    cache_hits += 1
        except Exception as exc:  # noqa: BLE001 - report bad files and continue
            print(f"Error reading {json_file}: {exc}")

    summary = {
        "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
        "total_queries": count,
        "average_score": round(total_score / count, 2) if count > 0 else 0,
        "cache_hit_rate": round(cache_hits / count, 2) if count > 0 else 0,
        "paid_usage_rate": round(paid_count / count, 2) if count > 0 else 0,
        "estimated_tokens_saved": cache_hits * 2000,
        "results": results,
    }
    return summary


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(
            "usage: research_summary.py <output_dir> <summary_file>",
            file=sys.stderr,
        )
        return 2
    output_dir = Path(argv[0])
    try:
        # The summary file comes from the command line, so treat it as
        # untrusted input: keep it inside the requested output directory
        # (python:S8707).
        summary_file = validate_safe_path(
            argv[1], output_dir, "summary_file", check_forbidden=False
        )
    except PathValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    summary = build_summary(output_dir)
    with summary_file.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(f"Summary: {summary['total_queries']} queries, avg score: {summary['average_score']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
