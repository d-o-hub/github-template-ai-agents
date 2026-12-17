# Eval Maintenance Workflow

Detail behind `SKILL.md`. Everything here works offline with the repository's own
Python tooling: no agent, no credentials, no database, no CLI download.

## The five change kinds

| Change kind | What moved | Expected outcome |
|-------------|-----------|------------------|
| `changed-requirement` | The skill must now do something it did not | `PASS` with `requires_new_fixture: true` and one added case per intent |
| `behavior-preserving-refactor` | Bytes changed, behavior did not | `PASS` with `requires_new_fixture: false` |
| `stale-expectation` | A case now fails and the expectation looks outdated | `REGRESSION`; the case may only be rewritten with reviewer evidence |
| `grader-change` | The scoring code changed | `PASS` only when per-case verdicts and the aggregate agree, else `INCONCLUSIVE` |
| `pre-existing-bug` | A case fails on both revisions | The case stays visible as `known-defect` with its reference |

The fixtures under `evals/fixtures/reports/` hold one stored report pair per kind, so
a reviewer can reproduce each verdict without a model:

```bash
cd .agents/skills/eval-maintenance
python3 scripts/eval_maintenance.py compare --skill eval-maintenance \
  --baseline-report evals/fixtures/reports/equal-score-exchange/reviewed.json \
  --candidate-report evals/fixtures/reports/equal-score-exchange/proposed.json
```

## Aggregate floors are not a verdict

A floor answers "did the total drop?", not "did this case survive?". With two cases,
`pass/fail` becoming `fail/pass` keeps a 0.5 pass rate and still breaks one behavior:

```text
PER-CASE CHANGES
  1: regressed (pass -> fail) - passed on the reviewed revision, fails on the proposed one
  2: fixed (fail -> pass) - failed on the reviewed revision, passes on the proposed one

AGGREGATE FLOORS
  reviewed case pass rate: 0.5
  proposed case pass rate: 0.5
  score unchanged: True
  exchanged success at equal score: [1]

Verdict: REGRESSION
```

The blessed floor in `evals/fixtures/baselines/equal-score-exchange-baseline.json` is
still met, which is exactly why the per-case rule decides the outcome.

## Writing an expectation before executing

A case is only evidence if its expectation predates the run:

1. Write `expected_behavior` in the requirement's own wording; do not paraphrase the
   implementation you are about to read.
2. Record `independent_source` — the issue, ADR or upstream document that states the
   requirement — before running anything.
3. Keep held-out variants of one intent grouped under that intent's case id, not split
   into near-duplicate cases that inflate the count.
4. Keep grader answers out of the skill: assertions name observable artifacts, never
   the expected answer text.
5. Record `rationale` and `evidence` on the proposed change, naming the report and the
   case that motivated it.

## Scope mapping

`evals/fixtures/scope-map.json` maps changed paths to the cases they can affect:

```json
{
  "schema_version": "eval-maintenance/v1",
  "paths": {
    ".agents/skills/*/SKILL.md": [1],
    ".agents/skills/*/scripts/*": [2],
    ".agents/skills/*/evals/evals.json": [1, 3]
  }
}
```

`--changed-paths` with `--scope-map` restricts the required cases to the mapped ids.
An unmapped path is deliberately conservative: the tool requires every case and reports
`unknown scope for <path>: every case is required`, so a new directory cannot quietly
narrow the evidence. A mapped case that the proposed run did not grade is a gap, not a
pass.

## Proposal checks

`check-proposal` rejects the changes that would make the eval set lie:

| Rejection | Why |
|-----------|-----|
| Empty or blank assertion | An assertion that asserts nothing always passes |
| Missing `expected_behavior` / `independent_source` | Written after the fact, it describes the implementation instead of the requirement |
| Missing `rationale` / `evidence` | A change without a reason cannot be reviewed |
| `downgrade: true` without `reviewed: true` and `reviewed_by` | An unreviewed expectation downgrade hides a regression |
| `baseline_verdict: fail` with `candidate_verdict: fail` | A case failing on both revisions cannot authorize rewriting the case |
| Baseline replacement without `blessed_by`, `blessed_at`, digests, `observed`/`floors` and a note | An unexplained replacement looks accidental |

## Review protocol

1. Compare the reports; paste the per-case block and the floor block into the PR.
2. State the change kind and the resulting verdict, including every gap verbatim.
3. Attach the proposal and the `check-proposal` output for any case or baseline edit.
4. A human reviewer accepts or rejects the proposal. Accepted regressions and lowered
   floors are recorded with a reviewer handle and a note.
5. Re-run the comparison after the change; a claimed verdict needs the report that
   produced it.

## Static versus behavioral evidence

`scripts/validate-skills.sh` validates structure; `scripts/run-evals.py` runs static
smoke checks. Neither invokes a model, so neither can support "this skill works".
The comparison reads behavioral reports only. When no report exists, the answer is
`INCONCLUSIVE` — say so rather than quoting a structure check.

## Minimal and Standard adopters

The skill is opt-in. Nothing in the quality gate, CI or `do-harness.toml` depends on
it, and the fixtures are plain JSON. An adopter that keeps no behavioral reports can
remove the skill without touching a gate.
