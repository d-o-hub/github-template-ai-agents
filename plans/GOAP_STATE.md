# GOAP State

> Historical round logs (Rounds 3–13) are archived in
> [`archive/goap-state-rounds-3-13.md`](archive/goap-state-rounds-3-13.md).
> This file tracks the active plan only.

## Current state

- **Active plan:** none; `active_plan` is `null` in [`_status.json`](_status.json).
- **Last completed round:** Round 13 (2026-11-30), maintainer audit remediation.
  Goal, decomposition, gates, and final state are in the archive.
- **Template version:** 0.2.17 (2026-12-08); template releases are recorded in
  [`.template/CHANGELOG-TEMPLATE.md`](../.template/CHANGELOG-TEMPLATE.md).
- **Queue at Round 13 close:** 0 open issues, 0 open pull requests.

## Adding a round

1. Append a `## Round N (<date>): <goal>` section with the goal, decomposition,
   gates, and final state.
2. Set `active_plan` and `phases` in `_status.json` while work is in flight and
   clear them when the round completes.
3. When this file grows past roughly 200 lines, move completed rounds to
   `plans/archive/goap-state-rounds-<first>-<last>.md` and update the archive
   link above. The DORA report counts rounds in both locations.
