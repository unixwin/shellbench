# benchsuite

A cross-platform benchmark suite for Bash-style shells — the standard
yardstick every shell binary is measured with, the way redis-benchmark is
the yardstick for Redis. One corpus, one methodology, any binary:
rubash, GNU bash, a system shell — same cases, comparable numbers.

It exists to drive one goal: **beat GNU bash across the board**. The
suite's gap table is the optimisation queue; the baseline mode is the
regression gate.

Performance only — correctness regression testing lives in the shells'
own test suites, not here. Design: [DESIGN.md](DESIGN.md).

## Quick start

Requires Python 3.8+ (standard library only, nothing to install).

```sh
# enumerate the corpus
python3 bench.py list

# time a shell (writes results/<stamp>-<name>.{json,csv,md})
python3 bench.py run --shell /path/to/shell --name myshell

# preferred for gap tables: subject and reference in ONE interleaved pass,
# with the slope metric (start-up cancels; see "Metrics" below)
python3 bench.py run --shell /path/to/shell --shell /path/to/gnu-bash \
    --name myshell --name gnu --slope
python3 bench.py gap results/<stamp>-myshell.json results/<stamp>-gnu.json \
    --metric slope

# regression gate against a saved baseline (exit code != 0 on regressions)
python3 bench.py run --shell /path/to/shell --save-baseline base.json
python3 bench.py compare results/<new>.json --baseline base.json

# issue-mapped hotspot report (rubash#3232/#4324/#4325 families + bars)
python3 bench.py run --shell rubash --shell gnu-bash --name rubash --name gnu \
    --select tools/panels/issue-hotspots.txt --slope
python3 tools/hotspots.py results/<stamp>-rubash.json results/<stamp>-gnu.json
```

Filters on `list`/`run`: `--category strings`, `--tag spawn`,
`--skip-tag bulk`, `--filter 'arrays\..*@1000'`, `--select FILE` (one id regex per line),
`--limit N`. Timing knobs on `run`: `--reps N`, `--warmup N`, `--slope`,
`--target-ms MS`, `--bulk-timeout SEC`. Conditions: `--caps auto|all|<profile>|<list>`,
`--env K=V`, `--path-prepend DIR`, `--workroot DIR` (case workdirs; deleted
after the run unless `--keep-work`), Windows-only `--priority` and
`--console`. A killed run keeps every finished case in
`<stamp>-<name>.partial.jsonl`; `--resume <stamp>` continues it.

## Metrics

Every result row carries, per case: `ns_per_op` (median wall / iters --
the historical figure), `min_ns_per_op`, `cpu_ns_per_op` (user + system CPU
time per operation), and with `--slope` the **marginal** cost
`slope_ns_per_op` = (median wall @iters - median wall @iters/7) /
(iters - iters/7), plus its best-rep variant `slope_min_ns_per_op`.
The runner records each timed launch's CPU scope in `cpu_scopes` and
`cpu_lo_scopes` (the low iteration arm). The row's `cpu_scope` is `tree`
for process-tree accounting, `process` for the Windows parent-only fallback,
or `unsupported` when counters are unavailable. A change of scope across
timed launches gives `mixed`. For `mixed` and `unsupported`, CPU aggregates
are null in JSON and blank in CSV. Wall measurements remain available.

`gap`/`compare` take `--metric wall|wall-min|cpu|slope|slope-min|cpu-slope`.
Use the slope for loop cases whenever the shells' start-up costs differ:
on Windows GNU bash (MSYS) starts in 46–65 ms vs 21–30 ms for rubash,
which inflates GNU's wall-per-op by up to ~4 us at the ~200 ms autorange
target.

## Running on Windows

- **Check what binary you are measuring.** On a machine with niubash
  installed, `bash.exe` faces (including a `C:\Program Files\Git\bin\bash.exe`
  launcher) can be hardlinks to / forwarders of `niu.exe`, and rubash/niu
  answer `--version` with a GNU-bash-shaped banner (MSYS persona). The
  runner records each binary's sha256, full banner, `build:` line and the
  shell's own `$BASH`; `gap` refuses cross-platform pairs and warns when
  subject and reference resolve to the same executable. A real GNU bash
  is Git for Windows' `usr\bin\bash.exe` (msys-2.0.dll beside it).
- Give every shell the same external tools: `--path-prepend
  <Git>\usr\bin` (otherwise MSYS bash finds no `seq`/`cat`/`ls` on a
  Windows PATH while rubash/niu may resolve their own).
- Console attachment is a measurement condition (recorded as
  `console_attached`): console API calls are round-trips to conhost.
  `--console detached` runs the shell without one (output-path A/B only).
- On a machine shared with builds use `--priority above`, put
  `--workroot` on a roomy drive, and read `quiet_at_start`/`quiet_at_end`
  in the result meta before quoting anything.
- `atable/run.py` runs natively too (no taskset/nice there; CPU-busy gate).

## How it works

- **Cases are data** (`cases/`, one module per category): a shell
  snippet plus metadata — execution kind (`loop` / `process` / `script`),
  iteration count, fixtures, environment.
- **Generators** (`generators/`) expand compact spec tables into the
  bulk of the corpus: the full parameter-expansion matrix, one row per
  builtin, operators × evaluation contexts, data ladders
  (10 / 1k / 100k rows). Coverage grows by table rows, not by copying
  code.
- Every case is **verified before it is timed** (exit status + optional
  output regex): a fast wrong run is not data. Loop cases are
  auto-ranged toward ~200 ms per repetition; reports carry
  min / median / p95, ns-per-op and ops/s.
- Several `--shell`s are timed **interleaved** in one pass (the starting
  shell rotates every rep), so machine drift lands on all of them alike.
- Results record their own conditions (binary identity, platform key,
  start/end machine load, priority, console, PATH changes) — numbers
  without conditions are not quotable.
- Cases needing a platform capability (`cap:*` tags) the host profile
  lacks are reported `inapplicable` and not run.

v1 corpus: **409 cases, 16 categories** — startup, parsing, parameter
expansion, arithmetic, builtins, strings, arrays, control flow,
functions, substitution, redirection, globbing, conditionals, jobs and
traps, big-data ladders, and realistic mixed scripts. The full taxonomy
and the growth roadmap live in [DESIGN.md](DESIGN.md).

v2 corpus: **779 cases, 18 categories** (v1 untouched, additions only):
the thin categories at least doubled (parse, funcs, mixed, jobs, glob),
two new categories (coprocesses, error paths), and scale ladders /
form×size matrices across the board. List the expansion with
`python3 bench.py list --tag v2`. Every v2 case also carries
platform-applicability tags (`cap:*` — e.g. `cap:posix-signals`,
`cap:devfs`) naming the platform capabilities it requires; see
DESIGN.md section 7.1 for the cross-platform discipline (gap ratios
are same-platform pairs only, baselines are archived per platform).

Current corpus: **4776 cases, 29 categories** — v2 plus the `hotloop`
per-op dispatch matrices (3523 cases, generators/hotloop_*.py) and the
`probe` category (39 stable-id acceptance probes for the open rubash
performance issues, generators/probe_gen.py), plus 430 coverage cases in
eight `cov-*` categories and five `macro` scripts, which are scored apart
from `hotloop` ([DESIGN.md](DESIGN.md) section 5.1). Since 2026-12-03 every
case (not only v2) carries its `cap:*` tags; 122 cases are inapplicable
on the Windows profile.

## Discipline

An acceptance census pins shellbench master HEAD and records the rev. The
protocol, and how its 1771 cases are selected, is in
[docs/CENSUS.md](docs/CENSUS.md).

Benchmark on a quiet machine (on this project's box: load < 2 and no
compiler running) or the numbers are noise. Never compare numbers
collected on different machines; re-baseline instead. When a quiet
window is impossible (shared CI/agent hosts), interleave the shells in
one pass, use `--slope` and the noise column of `tools/hotspots.py`,
and quote ratios rather than absolute times.
