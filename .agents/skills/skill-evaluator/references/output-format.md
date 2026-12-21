# Assertion Rules and Output Format

## Assertion Rules

Good: `evals.json contains at least 3 cases with unique integer IDs` or
`The answer identifies a missing fixture by path and reports behavioral NOT_RUN`.

Bad: `The output is good`, `The skill feels smart`, or `The answer name-drops a tool`.
Every scored assertion needs evidence; definition review does not score behavior.

## Output Format

```text
## Eval Report: <skill-name>
- Mode: static / manual-paired
- Goal and case IDs: <what was checked>
- Structure/schema: PASS/NEEDS_WORK/FAIL (static)
- Definition review: <findings with case IDs>
- Behavioral: NOT_RUN/BLOCKED/PASS/NEEDS_WORK/FAIL (selected cases only)
- Baseline: not run / actual comparison
- Measurements: measured values with sources / not measured
### Assertion Evidence
- <case ID, assertion, result, evidence; definition-only if static>
### Issues and Next Fixes
- <highest-value fix>
### Verdict
<status> (<static or behavioral scope>) — <evidence-based summary>
```
