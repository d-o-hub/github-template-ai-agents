# Development environment

Hook wiring, binary resolution and build memory for a development checkout.
These are environment procedures rather than agent rules, so they live here and
the entry point carries the short form plus a link.

## Hooks

`do-harness hook install` writes .git/hooks/pre-commit (fmt + loc, run with
`--record` so beats persist), commit-msg (commitlint), and pre-push (full
verify); uninstall/status remove/inspect managed hooks.

The `pre-commit` hook first refuses a commit created on a protected branch
(`do-harness hook guard`, list in `[hooks] protected-branches`, default
`main`/`master`): git protects a branch on the receive side
(`receive.denyCurrentBranch`) and GitHub on the push side, so the mistake would
otherwise surface only at push time. `git commit --no-verify` bypasses every
hook — which is exactly why this repository forbids that option.

Hooks resolve the binary from `DO_HARNESS_BIN`, PATH, or
`target/release/do-harness` (build it or set the env var in dev).

`.pre-commit-config.yaml` runs the same `verify --fail-fast --only fmt --only loc`
gate for contributors who use the pre-commit framework, and builds that binary
only when it is missing (`test -x "$bin" || cargo build --release -p do-harness`).
The compile measured nothing the gate reads — `fmt` and `loc` inspect the working
tree — while a build that could not run (an exhausted process table, an OOM, a
broken dependency) blocked a commit whose own checks were already green. A stale
binary stays refused by the CLI's `is older than workspace sources` check, and a
build failure belongs to `verify` and pre-push.

## Keep the PATH-installed binary current

After `cargo build --release -p do-harness` in a dev checkout, also refresh the
installed binary
(`cp target/release/do-harness "$(command -v do-harness)"`) so plain
`do-harness` invocations — scripts, skills, operator muscle memory — never run a
stale release; a stale PATH binary is the same defect class as a stale
`target/release` one (it predates the config schema and fails closed on new
fields), and every session uses the latest version on PATH.

## Leave `CARGO_TARGET_DIR` unset in a development checkout

The Cargo Book's default is a private `target` at the workspace root, and a
shared target dir is the one setting that silently decouples the binary from the
tree — `target/release/do-harness` then goes stale, the binary predates the
schema (fail-closed `doctor`/`init-db --check` skew), and hooks verify old code.

Redirect it only for a deliberate isolated purpose (a coverage or sandbox target
dir), never as a machine-wide convenience: over one target dir Cargo locks the
entire build cache, so concurrent jobs serialise and `cargo clean` removes every
workspace's cache (Rust Project Goals, "Rework Cargo Build Dir Layout"), while
cross-checkout interference has produced spurious `can't find crate` failures
(rust-lang/cargo#14053). To share *build results* across workspaces use
`RUSTC_WRAPPER=sccache`, which the Cargo Book's "Shared cache" section documents
for exactly that purpose, instead of sharing the target dir.

If a checkout is already redirected, do not guess the path — resolve it with
`cargo metadata --format-version 1 --no-deps | jq -r .target_directory` and
export `DO_HARNESS_BIN=<that>/release/do-harness` (after
`cargo build --release -p do-harness`) for every verify, hook, and commit
invocation, and treat the `is older than workspace sources` warning as a hard
stop, never background noise.

## Memory-constrained machines

On memory-constrained machines also export `CARGO_BUILD_JOBS=2` and
`CARGO_INCREMENTAL=0` (the CI setting in `verify.yml`) before any verify or push:
an uncapped full verify invoked the host OOM killer on 2026-10-14.

### The two memory failure classes

Distinguish them before acting, because the remedies differ.

- The kernel OOM killer sends `SIGKILL` — `exit 137`, `128 + signal` (Rust
  Project Primer, "Linking"), with matching `memory.events` `oom_kill` counts in
  the container.
- A graceful `SIGTERM`/`signal: 15` at a reproducible early point in one large
  link, with `oom 0`/`oom_kill 0` and no `dmesg` kill line, is a container or
  orchestrator watchdog and is **not** fixed by `CARGO_BUILD_JOBS`. For that
  class the documented remedy is `[profile.dev] split-debuginfo = "packed"`,
  which the Cargo maintainer measures at "half of the memory usage per
  invocation" (rust-lang/cargo#9157) and which The Rust Project Primer's
  "Linking" chapter lists among the three ways to cut linker work; measured here
  on 2026-11-16, it lowered a 6.24 GB link peak to 5.70 GB and linked clean in
  31 s.

Do not reach for `-C codegen-units=N` or `-C debuginfo=0`: the first changes
codegen to solve a linker problem, and the second is already covered by this
workspace's `debug = "line-tables-only"`. Do not assume `lld` is the fix either —
since Rust 1.90 `rust-lld` is already the default linker on
`x86_64-unknown-linux-gnu` (Rust Blog, "Faster linking times with 1.90.0 stable
on Linux using the LLD linker"); confirm with `readelf -p .comment <binary>`
before changing a linker setting. Where `swapon` is unavailable (some containers
reject it with `Invalid argument`), the CI "add a 4 GB swap file" remedy does not
exist and the profile fix is the only lever.

Any flag used only to make a build *complete* is never sensor evidence — warm the
cache with it if it helps, then run the sensor with the repository's real
configuration, and in CI let `verify.yml` be the authority when a local container
cannot reproduce the build at all.

## Process-table exhaustion

A container whose PID 1 does not reap orphans fills its cgroup `pids.max` with
zombies, and every further `fork` returns `EAGAIN` — "Resource temporarily
unavailable", os error 11. The suite then fails in its fixtures rather than in
the code they measure: a child spawn reports the refusal, and a nested
`do-harness` that started but could not create a worker thread panics inside
`library/std/src/thread/functions.rs`. The same sources pass minutes earlier, so
the run-to-run difference is the PID budget, not the diff.

Nothing in the workspace can fix this: run the suite under a reaping init
(`tini`, `docker run --init`, or a supervisor that reaps orphans), or raise the
container's `pids.max`. Size the budget from what the suite forks — the run
recorded on 2026-12-19 held 2,265 zombie `git` processes against a `pids.max` of
2,357.

The fixture helpers name the cause instead of hiding it: `support::spawn_or_diagnose`
panics with the process table and `pids.max` when a child cannot be started, and
`support::assert_exit` reports a child whose output carries the refusal as
exhaustion rather than as a wrong verdict. A fixture that says `verify must
decide pass/fail, not error` therefore means a real verification regression.
