# Pre-existing Issues

Tracked follow-ups that are not currently blocking main. Update this file when
issues are resolved or new deferred work is accepted.

## Resolved (2026-08-11)

### CI status artifact freshness

**Status:** Resolved by #786 (`fix/ci-ci-status-persist-ruleset-safe`).

`ci-status.json` had been frozen at `last_run: 2026-06-18` for ~7 weeks because the
`ci.yml` `Persist CI data to main` step did a bare `git push origin main`, which the
`Main Branch Protection` ruleset rejects (GH013), and `continue-on-error: true` masked
the failure. The persist step now delegates to `scripts/persist-ci-status.sh`, which
tries a direct push and falls back to a `ci/ci-status-update` branch opened as an
`automerge`-labeled PR (merged by auto-merge-non-deps once required checks pass);
`continue-on-error` is removed so failures surface. ADR-028's "external dependency" framing
no longer applies and should be revisited in a follow-up.

## Resolved (2026-07-15)

- Skill `version:` frontmatter: all current skills include `version:` (was 31
  missing; fixed earlier). Do not re-open based on historical quality-gate logs.
- Catalog / symlink drift: addressed by ADR-030 (`setup-skills` prune + catalog
  generators).

## Open / deferred

### validate-links empty / malformed input

**Status:** Hardened under ADR-030 (early empty-list guards + lib helpers).
Re-open only if a concrete hang is reproduced with a minimal reproducer.
**Re-verified 2026-09-27:** no `read` loops exist in the script (mapfile/array
iteration only); full run exits 0 (88 files, 313 links, 0 broken). Closed.

### Mega-script headroom

**Status:** Resolved. `self-fix-loop.sh` and `swarm-worktree-web-research.sh`
delegate to `scripts/lib/self-fix-actions.sh` and
`scripts/lib/research_summary.py`, `quality_gate.sh` delegates closing
skip/drift/verdict reporting to `scripts/lib/quality-gate-report.sh`, and
`scripts/lib/init_template.py` delegates filesystem cleanup and identity
scanning to `scripts/lib/init_template_cleanup.py`, restoring headroom under the
500-line limit. Re-check `scripts/loc_gate.sh` after adding new gate sections.
