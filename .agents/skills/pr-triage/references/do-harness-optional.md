# do-harness (optional)

`do-harness` is an optional token reducer for review and no-effect analysis.
CI classification is the exception: `scripts/checks.sh` and the pre-merge CI
gate call `do-harness pr checks`, and refuse to merge (exit 3 / `CI-UNKNOWN`)
when the binary is unavailable. There is no shell fallback parser, because a
second classifier is exactly the merge-authorization gap this contract closes.
`scripts/preflight.sh` fails the sweep when `pr checks` is unavailable, so the
missing dependency surfaces before any review work rather than at the check step.

## Probe

Use it only when the probe succeeds. Resolution mirrors git-hook order:
`DO_HARNESS_BIN`, then `do-harness` on `PATH`, then the repo-local
`<repo>/target/release/do-harness[.exe]` dev-checkout build:

```bash
harness_bin="${DO_HARNESS_BIN:-}"
if [ -z "$harness_bin" ] && command -v do-harness >/dev/null 2>&1; then
  harness_bin="$(command -v do-harness)"
fi
if [ -z "$harness_bin" ]; then
  repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
  for candidate in "$repo_root/target/release/do-harness" \
    "$repo_root/target/release/do-harness.exe"; do
    [ -x "$candidate" ] && harness_bin="$candidate" && break
  done
fi
command -v "$harness_bin" >/dev/null 2>&1 && "$harness_bin" pr review --help >/dev/null 2>&1
```

If the probe fails, silently fall back to `gh pr diff`. `scripts/preflight.sh`
performs the same probe and reports which binary it found; substitute
`$harness_bin` for `do-harness` in the commands below.

## Commands

| Step | Command | Fallback |
|------|---------|----------|
| No effect | `do-harness pr no-effect PR --format json` | `scripts/no-effect.sh PR` (delegates to this command; `unknown` exit 3 without the binary) |
| Review input | `do-harness pr review PR --format json` | `gh pr diff PR` |
| Recompute | `do-harness pr review PR --recompute` | n/a |
| CI truth | `do-harness pr checks PR --format json` | none: fail closed |
| Documentation impact | `python3 scripts/docs.py impact --base BASE --head HEAD --format json` | `gh pr diff PR` |

The `scripts/no-effect.sh` wrapper consumes this command's JSON and reports
`no-effect` only when the merge-impact verdict is `NO_TREE_EFFECT` with a
verified base and a derived `closure_recommendation`, then re-reads both base and
head OIDs before signalling closure. This proves merging the PR would not change
the base tree — a **no tree effect** verdict, not an absence of incidental
meaning; never describe it as "no semantic impact". Without a usable binary the
wrapper prints `unknown` and exits 3 and never degrades to a shell branch diff.

Use the documentation packet only when all freshness and size gates pass:
`revisions.base` equals the current PR base SHA, `revisions.head` equals the PR
head SHA, `revisions.merge_base` equals the resolved base/head merge-base,
`reviewer_packet.status` is `complete`, `reviewer_packet.complete` is true,
all local mechanical checks are trusted, and `reviewer_packet.bytes` is less
than `reviewer_packet.raw_equivalent_bytes`. Otherwise review the raw
documentation diff. The report records the merge-base policy and checker/input
identities; never substitute head policy or external artifact claims. This
packet is only documentation context: continue the complete
`do-harness pr review` / raw code review path, and never remove or skip code
units based on it.

`pr review` returns the semantic residual: changed units that evidence could not
prove, with minimal context and an audit list of skipped (proven) units. Review
only the residual units. If `false_proven` guards or parse errors appear in the
output, treat those units as unresolved and escalate.

Check `measurement.verdict` before using the residual: review the residual only
when it is `reduced`; on `no-go` the residual is not smaller than the raw diff,
so use `gh pr diff PR`. Record `t_raw`, `t_res`, `ratio`, and `verdict` in the
sweep report for every PR where `pr review` ran.

In the full-autonomy path, mechanical and dependency-only changes merge with
zero LLM review; the residual is the only thing sent to the model.

`do-harness` works in any git repository: no `do-harness.toml` and no
initialization are required. Gate policy, when present, is read from
`.github/pr-gate.toml` at the **merge-base revision only** (never the PR head);
absent, malformed, or partially invalid policy means nothing is proven. A valid
`[proof]` table opts in: `mechanical` globs may be skipped, `behavioral` globs
never are, and structural rename-only/mode-only units are skipped. Contradicted
mechanical claims appear in `false_proven` and stay residual.

## State

The skill's state file under `.git/pr-triage/` is independent of `do-harness`
and stays authoritative for sweep progress. Do not write `do-harness` state
into the repository tree.
