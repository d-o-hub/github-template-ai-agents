---
name: eval-maintenance
version: "0.1.0"
description: |
  Use this skill when an existing skill's behavior changes and someone must decide whether its
  behavioral cases still hold: reviewing a regression, adding a case for a changed requirement,
  rescoring after a grader change, or recording a known defect. It compares two stored
  behavioral-eval/v1 reports per case instead of trusting aggregate floors, and rejects empty
  assertions, unreviewed expectation downgrades and accidental baseline replacement. Not for
  authoring a new skill (use skill-creator), not for a static structure audit of a skill (use
  skill-evaluator), and not for running the evaluation itself (use behavioral-eval.py).
category: quality
license: MIT
---

# Eval Maintenance

Decide, with evidence, whether a change to a skill needs a new behavioral case, a
rescored case, or no eval change at all.

## When to Use

- A skill's `SKILL.md`, `scripts/` or `references/` changed and the eval verdicts moved
- Aggregate floors stayed flat but a reviewer suspects one case started failing
- A requirement changed and a held-out variant must be added to the case set
- A grader was replaced and every stored verdict must be rescored consistently
- A defect is known to fail on both revisions and must stay visible, not be deleted

Not for authoring or restructuring a skill — use `skill-creator`. Not for a static
audit of layout, frontmatter and assertion syntax — use `skill-evaluator`. Not for
executing a paired run and producing the report — that is
`scripts/behavioral-eval.py run` with an adapter (opt-in, needs a model).

## Required Inputs

```text
SKILL_NAME        skill directory name under .agents/skills/
REVIEWED_REPORT   stored report of the revision that was already reviewed
PROPOSED_REPORT   stored report of the revision under review
CHANGED_PATHS     files the change touched (used to scope the affected cases)
BLESSED_BASELINE  optional: <skill>/evals/behavioral-baseline.json with the floors
```

Both reports must be `behavioral-eval/v1` documents written by the existing runner.
This skill never produces them and never invents a verdict: a report that is missing,
blocked or incompatible is a gap, not a pass.

## Steps

1. Confirm the reports exist, carry the same `schema_version`, and cover the same
   revision pair. A schema mismatch is `INCONCLUSIVE`, never a comparison.
2. Run the comparison, optionally scoping it to the changed paths:

   ```bash
   python3 .agents/skills/eval-maintenance/scripts/eval_maintenance.py compare \
     --skill <skill> \
     --baseline-report <reviewed>/report.json \
     --candidate-report <proposed>/report.json \
     --blessed-baseline .agents/skills/<skill>/evals/behavioral-baseline.json \
     --changed-paths <comma-separated paths> \
     --scope-map .agents/skills/eval-maintenance/evals/fixtures/scope-map.json
   ```

3. Read the per-case list before the aggregate block. `regressed` beats any unchanged
   score: two cases exchanging success leave the overall rate identical.
4. Treat `PASS` as "no case moved and the floors hold", `REGRESSION` as "a case or a
   floor dropped", and `INCONCLUSIVE` as "the evidence does not answer the question".
   Report the gap text verbatim; do not reclassify it.
5. Decide the eval change from the case status:
   - `unchanged-*` → no new fixture is required; a behavior-preserving refactor is `PASS`
   - `added` → the changed requirement needs a held-out variant, graded by intent
   - `regressed` → fix the behavior, or record the change as an accepted regression
   - `gap`, `dropped`, `unattributed-failure` → rerun the missing case; nothing else counts
   - `known-defect` → keep the case, keep its defect reference, and report it
6. Write any proposed case or baseline edit as a proposal and validate it before
   review:

   ```bash
   python3 .agents/skills/eval-maintenance/scripts/eval_maintenance.py check-proposal \
     --proposal <proposal>.json
   ```

   A proposal carries `expected_behavior`, `independent_source`, `assertions`,
   `rationale` and `evidence`. Write the expected behavior and the independent source
   before executing the run.
7. Hand the proposal to a human reviewer. This skill never rewrites a case, never
   blesses a baseline and never deletes a failing case.

## Rationalizations

| Rationalization | Reality |
|-----------------|---------|
| "The overall pass rate did not move, so nothing regressed." | Two cases can exchange success at an identical score. The per-case list is the evidence; the aggregate is a summary. |
| "This case was stale, so I updated its expectation." | A case that fails on both revisions proves nothing about staleness. Fix the behavior or record a defect reference; only a reviewed downgrade may lower an expectation. |
| "The refactor was mechanical, the evals cannot change." | Then the comparison says `PASS` with no new fixture. Run it and show that, instead of assuming it. |
| "The new grader is better, so its numbers stand." | A grader change needs consistent rescoring: per-case verdicts and the report's aggregate must agree, or the result is `INCONCLUSIVE`. |
| "The failing case is a known defect, so I removed it." | A known defect stays visible with its reference. Removing it hides a regression the next change would inherit. |
| "Static validation passed, so the eval is fine." | Structural checks and `run-evals.py` invoke no model. Only a behavioral report supports a behavioral claim. |

## Red Flags

- [ ] Comparing an aggregate pass rate without reading the per-case statuses
- [ ] A report whose aggregate disagrees with its own per-case verdicts
- [ ] An assertion list that is empty, whitespace-only, or copied from the expected output
- [ ] An expectation weakened without `reviewed: true` and a reviewer handle
- [ ] `behavioral-baseline.json` replaced without `blessed_by`, `blessed_at` and a note
- [ ] A case rewritten because it failed on both revisions
- [ ] A failing case deleted, renamed or excluded from the scope map
- [ ] A verdict claimed from static checks or from a skipped comparison
- [ ] A pinned or forked skill updated without re-reading the affected case ids

## References

- `references/workflow.md` — the five change kinds, scope mapping, and the review protocol
- `references/do-harness-optional.md` — optional revision-comparison integration
- `scripts/eval_maintenance.py` — the comparison and proposal checker
  (`scripts/maintenance_lib.py` holds the rules; both run offline)

## See Also

- `skill-creator` — authoring or restructuring the skill whose evals you maintain
- `skill-evaluator` — static audit and grading of actual outputs
- `agents-docs/SKILL_EVAL_TIERS.md` — what static, behavioral and overlap checks prove
