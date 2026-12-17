# Optional do-harness Integration

This template does not require [`d-o-hub/do-harness`](https://github.com/d-o-hub/do-harness).
Everything in this skill runs with `python3` and the reports the existing runner
already writes. This page records the optional integration and its current limits.

## Terminology alignment

The maintenance workflow uses the terms of the upstream eval work
([do-harness #885](https://github.com/d-o-hub/do-harness/issues/885)) so a later
integration does not rename everything:

| Term | Meaning here |
|------|--------------|
| **case** | One entry of a skill's `evals/evals.json`, addressed by its integer id |
| **fixture** | The files and stored reports a case needs |
| **revision** | A skill tree at one digest; a comparison names the reviewed and the proposed one |
| **grader** | The code that turns adapter output into assertion results |
| **held-out variant** | A different wording of one intent, grouped under the same case id |
| **blessed baseline** | `<skill>/evals/behavioral-baseline.json` — floors plus reviewer provenance |
| **drift** | A managed skill tree that no longer matches its pin |

## Revision comparison (not shipped)

Upstream revision comparison ([do-harness #884](https://github.com/d-o-hub/do-harness/issues/884))
would pair two revisions in one command. It is **not available** in this template,
and no example here calls it. Do not script against an unreleased command: the
offline equivalent ships now and needs nothing installed:

```bash
# Two stored reports of the same skill at two revisions
python3 .agents/skills/eval-maintenance/scripts/eval_maintenance.py compare \
  --skill <skill> \
  --baseline-report <reviewed-revision>/report.json \
  --candidate-report <proposed-revision>/report.json
```

When the upstream command ships, it replaces the two `report.json` inputs rather than
the decision rules: the per-case statuses, the gap reporting and the proposal checks
stay this skill's responsibility.

## Running the reports

Producing a report already exists here and is opt-in: `scripts/behavioral-eval.py run`
with an operator-supplied adapter. Without an adapter the comparison has no evidence
and must say `INCONCLUSIVE`:

```bash
python3 scripts/behavioral-eval.py plan --skill <skill>
python3 scripts/behavioral-eval.py run  --skill <skill> --adapter-command "<adapter>"
```

`do-harness eval` is a possible backend, but its fixture format is not verified as
compatible with `behavioral-eval/v1`, so it needs an adapter and its own tests first.

## Pinned skills

A pinned or forked shared skill changes the scope question, not the rules: update the
pin, then re-derive the affected cases from the changed paths before comparing. See
`agents-docs/PINNED_SKILL_UPDATES.md`.

## What this integration must not become

- **Not a gate.** Schedulers, CI and `do-harness.toml` sensors must not require it: a
  behavioral report needs a model, and a missing model must never fail a product gate.
- **Not a claims shortcut.** A green comparison covers the cases it ran and nothing
  more; skipped cases stay visible as gaps.
- **Not provider-specific.** No adapter, credential or vendor runtime ships here.
