# Optimizing Skill Descriptions

## Core Writing Principles

1. **Use imperative phrasing** — "Use this skill when..." rather than "This skill does..."
2. **Focus on user intent, not implementation** — Describe what the user is trying to achieve
3. **Err on the side of being pushy** — Explicitly list contexts where the skill applies
4. **Keep it concise** — A few sentences; max 1024 characters

## Testing & Evaluation

5. **Design trigger eval queries** — Create ~20 realistic prompts (8-10 should-trigger, 8-10 should-not-trigger)
6. **Vary should-trigger queries** along multiple axes: phrasing, explicitness, detail, complexity
7. **Create strong should-not-trigger queries** — Use near-misses that share keywords but need something different
8. **Run each query multiple times** — Model behavior is nondeterministic; run 3 times
9. **Use train/validation splits** — ~60% train / ~40% validation

## The Optimization Loop

10. **Evaluate on both sets** — Train results guide changes; validation tells if changes generalize
11. **Identify failures in train set only** — Keep validation results hidden during iteration
12. **Revise strategically:**
    - Should-trigger failing → broaden scope or add context
    - Should-not-trigger false-triggering → add specificity about what the skill does *not* do
13. **Select best iteration by validation pass rate**
14. **Check the 1024-character limit**

## Paired Behavioral Runs (Opt-In)

Static validation (`eval-skills.sh`, `run-evals.py`) cannot measure behavior.
When behavior matters, use the same `evals/evals.json` cases with an adapter:

```bash
python3 scripts/behavioral-eval.py plan --skill my-skill --cases 1,4
BEHAVIORAL_EVAL_ADAPTER="my-adapter --json" \
  python3 scripts/behavioral-eval.py run --skill my-skill \
  --provider-name <agent> --provider-model <model>
```

Every case runs with and without the skill, and both sides must grade before a
result counts. Negative cases fail on false activation. Statuses are
`graded`/`blocked`/`not_run`; exit codes are `0`/`1`/`2`/`3`; tokens and cost are
`unavailable` unless an adapter measured them. A baseline is blessed only by an
explicit reviewed `bless --accept --blessed-by`, never by a run. The adapter
contract and artifact schema are in
`skill-evaluator/references/evaluating-skills.md`.
