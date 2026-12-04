# Windows leg — shellbench audit and rubash/niubash hotspot survey (2026-12-03)

> First measured Windows leg of the suite (DESIGN.md section 7, roadmap P2).
> Scope: make the harness run cleanly on Windows against the latest
> rubash / niubash master builds, and rank the remaining micro-op /
> start-up / redirect / expansion hotspots behind rubash#3232 (hot-loop
> micro-op dispatch), rubash#4324 (word-expansion path) and rubash#4325
> (redirect setup). Ratios here are **same-platform only**: never compare
> these absolute times with the Linux numbers in the issues (DESIGN 7.1).

## 1. What was measured

| role | binary | build | sha256 (first 16) |
|---|---|---|---|
| subject | `rubash.exe` | rubash master `acc2eab749901044ff9f0d7248f0a5b5afa35753` (PR #4361 merge; includes #4342 redirect-walk collapse and #4350 one-pass child env), release profile (opt 3, fat LTO, cgu 1), MSVC x86_64 | `73d22e846ebda2db` |
| subject | `niu.exe` | niubash master `66178b57792a4e08b5406d3f3ce14be0479cb1ca` (PR #1163 merge) with rubash `acc2eab74` via the `[patch] ../rubash` lane; release (thin LTO, cgu 1, panic=abort); no winuxcmd payload beside it | `33b78bf28c47143d` |
| reference | `D:\Git\usr\bin\bash.exe` | **GNU bash 5.2.37(1)-release (x86_64-pc-msys)**, Git for Windows | `fc362aae1f217d34` |

Both subjects were built from clean detached worktrees of the fetched
masters into `D:\orca-targets\o5-shellbench` (`cargo build --release
--locked`, 7m45s + 7m46s). The reference is 5.2.37, not 5.3: there is no
genuine GNU bash 5.3 on this host (every "5.3.20" banner on it is
rubash/niu's MSYS persona, see section 2.1).

Host: Windows 10 Pro 19045, Xeon w5-3433 (16C/32T), Python 3.11.9.
**The host was shared with other agents' Rust builds for the whole
session**: the result metadata records up to 100% whole-machine CPU busy
with up to 25 `cargo`, 13 `rustc` and 3 linkers at run starts (panel A
and A2 started at 100%; the A-table gate saw 65–90% and 15–19
cargo+rustc at every case); the quietest window was A3 at 13% busy.
Every pass is therefore interleaved (subject and reference alternate rep
by rep), uses the slope metric, runs the shells at `--priority above`,
and the hotspot tables carry a noise column. Two of my own passes
overlapped in time (stream A: probes + A-table; stream B: hotloop
families) — both are internally interleaved, so the overlap is
symmetric across shells.

Common flags: `--slope --priority above --path-prepend D:\Git\usr\bin`
(every shell resolves the same MSYS `seq`/`cat`/`true`), console inherited
(`console_attached` — see 3.1), `LC_ALL=C`.

## 2. Harness audit (origin/master `d9b640b`) — what broke or misled on Windows

### 2.1 The reference trap: `bash.exe` was niu
On this host `C:\Program Files\Git\bin\bash.exe` is a 5 KB launcher that
forwards to `…\Niubash\winuxcmd\bin\bash.exe`, which is a **hardlink to
`niu.exe`** (fsutil: niu.exe, bash.exe, sh.exe ×2 share one file). It
prints `GNU bash, version 5.3.20(1)-release (x86_64-pc-msys)`; so does
`rubash.exe --version` (MSYS persona; the build line is on line 7). The
old runner recorded only the first banner line, so a "GNU" gap table on
this machine would have been rubash-vs-rubash and labelled as GNU.
Fix: `benchsuite/hostinfo.py shell_identity()` records sha256, size, the
full banner, the `build:` line and the shell's own `$BASH` (resolved and
hashed); `gap` warns when subject and reference resolve to the same
executable — verified on this host: niu 1.5.2 vs the Git launcher →
`subject and reference resolve to the SAME executable (sha256
107e4ca2d52fb933…)`.

### 2.2 Methodology holes and Windows breakage (all fixed in this change)
| # | finding | effect | fix |
|---|---|---|---|
| 1 | `atable/run.py` imported `resource`, read `/proc/loadavg`, ran `pgrep`/`taskset`/`nice`, called `os.uname()` | A-table could not start on Windows | cross-platform via `benchsuite.proctime` (Job-object CPU accounting) + `hostinfo` gate (CPU-busy %, builders) |
| 2 | `{work}` spliced as `C:\…` into `-c` code | backslashes eaten by quote removal: `startup.biglib_source` verify-failed on GNU (passed on niu, which keeps them) | `{work}`/script paths spelled with `/` on Windows |
| 3 | cap:* tags only enforced by documentation | `cap:posix-signals` etc. cases ran anyway; 2 v1 trap cases using USR1 were untagged | `run --caps auto` (host profile) → `inapplicable`; annotation covers every case (113 inapplicable on Windows) |
| 4 | sequential A-then-B runs | drift lands on one shell (DESIGN 8.1) | `run --shell A --shell B …`: interleaved reps, rotating first shell |
| 5 | per-op = wall/iters | GNU-msys start-up is ~46–65 ms vs ~21–30 ms for rubash (section 3.5): at the 200 ms target that inflates GNU's per-op by up to ~4 µs (smoke run: GNU `:` 9.2 µs wall/iter vs 5.2 µs slope) | `--slope`: marginal cost from iters vs iters/7 in the same reps (+ best-rep `slope-min`) |
| 6 | results written only at the end | a 2-hour pass killed at case 648/729 lost everything (happened here) | per-case `.partial.jsonl` checkpoint + `--resume STAMP` |
| 7 | runner temp root on `%TEMP%`, never deleted | fixtures leak on the system drive | `--workroot`, deleted after the run unless `--keep-work` |
| 8 | `LC_ALL` via `setdefault` | a locale exported by the launcher leaked into the numbers | forced `LC_ALL=C` (`--env` overrides) |
| 9 | compare/gap never checked platforms | DESIGN 7.1's iron rule unenforced | platform key in meta (derived for old files); cross-platform pairs refused (`--allow-cross-platform` to override) |
| 10 | Windows `subprocess` timeout kills only the direct child, then blocks on pipes held by grandchildren | possible hang on timeout | Job object: timeout terminates the whole tree |
| 11 | no CPU time | wall-only on a shared box | per-rep process-tree CPU (`cpu_ns`); tick-granular on Windows, used as a load cross-check |
| 12 | autorange scales only up | slow ops (≥ 100 µs) at 10000 iters ran 1–3 s per rep | opt-in `--autorange-down` (floor 100 iters) |
| 13 | README documents `list --filter`/`--limit` | argparse rejected them | added (plus `--select FILE` panels) |
| 14 | docs: 779 cases / hotloop 50 | stale | README/DESIGN: 4341 cases, 20 categories |

### 2.3 Corpus caveats found (documented, ids/semantics unchanged)
- **Benchmark-shaped fast path.** rubash's arith-for counter fast driver
  (`src/executor/compound_exec/control_flow.rs`, `for_body_is_bare_colon`)
  skips per-iteration dispatch when the loop body is exactly one bare `:`.
  `hotloop.floor_colon_*`, `probe.colon` and `probe.drv_for_arith` measure
  that driver, not a command — this is the "bare `:` floor is ~5x faster"
  in #3232's body. Marginals in this report use the dispatched floor
  `probe.colon_arg` (`: x`); `probe.colon2` (`:; :`) prices one more `:`.
- **Every `hotloop.t_int_*` row has a literal `i` operand**
  (`INT_PAIRS` in generators/hotloop_gen.py: `test i -eq 5`, `test 5 -lt
  i`, …): all 30 run the *error* path (`integer expression expected` on
  stderr every iteration; the script still exits 0 because `unset
  __bs_i` follows the loop, so verification passes). On Windows those
  rows measure rubash's stderr-diagnostic path; `tools/hotspots.py`
  reports them as their own family.
- Id namespaces are mixed (`hotloop.*` vs bare `misc2_*`/`jobs2_*`/…) and
  hotloop ids carry positional suffixes (`exp_word_plain_303`); the new
  `probe.*` ids are stable names.

## 3. Findings

Unless stated otherwise the figures are **best-rep slope** per-op costs
(`tools/hotspots.py --metric auto-min`; the median-based slope agrees
within ~20% on rows whose noise column is low, see
`windows-x86_64/hotspots-probes-*.md`), rubash `acc2eab74` vs GNU bash
5.2.37 (MSYS), same host, interleaved. niu (same engine) tracks rubash
within noise on every in-process probe; it differs only at start-up.

### 3.0 Ranked remaining hotspots (Windows leg)

| # | hotspot | issue | rubash | GNU (msys) | ratio | where (rubash) |
|---|---|---|---|---|---|---|
| H1 | builtin write to an inherited stdout/stderr while a console is attached (`echo x`) | #3232 (Windows-only) | 97.8 us | 8.7 us | 11.2x | `src/executor/shell_options.rs` `windows_raw_stdio::write_handle` calls `SetConsoleOutputCP(CP_UTF8)` before **every** `WriteFile` — a conhost round-trip; no console: 16.8 us |
| H2 | redirect setup, `: >/dev/null` | #4325 | 75.3 us | 30.2 us | 2.49x | marginal over `: x` **57.7 vs 23.9 us**; profiled: ~52 us in execute_materialized_command + ~30 us elsewhere in dispatch |
| H3 | `${…}` operators in an assignment (marginal over `x=$v`) | #4324 D1 | 9.8–42.8 us | 0.3–3.9 us | 7–38x | assignment-only path: 2.4 us for `x=$v` -> 13–44 us per operator (profiled `empty` phase); worst `${v:1:2}` +42.8 us |
| H4 | function call (marginal over `: x`) | #4324 C4 | +31.3 us | +7.1 us | 4.4x | profiled: ~18 us in the alias/time/if/pipe matcher chain per call |
| H5 | `declare -i n=1+2` / `readonly -p NAME >/dev/null` | #3232 P1 | 87.7 / 114.5 us | 11.8 / 34.6 us | 7.4x / 3.3x | |
| H6 | while-loop drivers (`(( ))`, `[ ]`, `[[ ]]`, `: + [ ]`; user repro) | #3232 P4, #4324 C5 | 13.9–39.7 us/iter (repro 72.7) | 4.7–13.0 us/iter (repro 17.1) | 2.6–3.6x (repro 4.2x) | arith-for driver alone ~5.3 us/iter (profiled `for_test` + `for_update`) |
| H7 | per-command base: one more dispatched `:`; `x=$v`; `: $v` | #4324 C1/C2 | 7.1 / 12.6 / 21.1 us | 2.2 / 6.8 / 7.2 us | 3.2x / 1.9x / 2.9x | one `$v` argv word ~8 us in expand_command_words (profiled) |
| H8 | `[ $v = hello ]` / `test $v = hello` / `[[ $v == hello ]]` | #3232 P3 | 30.6 / 29.9 / 17.3 us | 11.5 / 9.5 / 9.7 us | 2.7x / 3.2x / 1.8x | `[`: ~14 us in word expansion (profiled) |
| H9 | start-up: sourcing a 2000-function library | parse | 177 ms | 76 ms | 2.32x | every other start-up case leads (section 3.5) |
| H10 | flat scripts: each top-level command (`:` / `v=N` lines, no loop) | #3232 P0 + parse | ~18 us/line | ~2.4 us/line | ~7.5x | linear in script length (2.5k–40k lines); A-table `floor_flat` 7.81x, `assign_20k` 8.32x (section 4) |
| H11 | process substitution whose consumer stops before EOF (`mapfile -n 1`, `read x < <(…)`, `mapfile -C`) | — (Windows) | ~50 ms/op | 18–20 ms/op | 2.5–3.0x | flat ~50 ms = a timed wait in producer teardown; reading to EOF is 13x faster than GNU (section 3.7) |

Not resolvable on this host: the #4350 child-environment probe (external
`true` with +500 exported variables vs none). MSYS `true.exe` start-up
(19–25 ms per spawn) and its noise swamp the effect — rubash came out at
+4.6 ms, niu (same engine) at −0.5 ms, GNU at +2.0 ms. A native,
millisecond-scale child is needed for this probe on Windows (owed).

The issue bars (Linux, slope): `: >/dev/null` <= 8 us (#4325) and
`x=$v` <= 4 us, operator marginal <= 1 us (#4324) — not met on Windows
either; read the same-platform ratios above, not the absolute bars.
These ratios come from saturated passes and lean high: a quiet-window
check (section 3.6) put the same probes 13–53% lower, still all behind.

### 3.1 H1 — the console round-trip on every builtin write

Probe A/B (same binaries, shell launched inheriting the runner's console
vs `DETACHED_PROCESS`; scratch slope 6000 vs 600 iters, best of 3):

| body | rubash, console | rubash, no console | GNU, console | GNU, no console |
|---|---|---|---|---|
| `echo x` | 119.2 us | 16.8 us | 14.7 us | 8.4 us |
| `printf x` | 109.3 us | 24.0 us | 8.0 us | 7.4 us |
| `echo x >&2` | 286.6 us | 54.4 us | 20.7 us | 29.0 us |
| `: x` (control) | 10.0 us | 9.4 us | 7.5 us | 4.7 us |

`echo -n ''` (an empty write returns before the call) costs 23.9 us; after
`exec >file` the same `echo x` is 22.6 us (the write no longer goes through
`write_handle`). The call sits on every builtin output path to an
inherited std handle, including stderr diagnostics (the `t_int` error-path
family: median 150.5 us/op in rubash vs 13.9 us in GNU, section 3.7). `SetConsoleOutputCP`
is idempotent, so the fix shape is to assert the code page once per
process (or only when the handle is a console, re-asserting after an
external command returns in case a child such as `chcp` changed it);
behaviour stays the same. Suite run of the same A/B: section 3.6.

### 3.2 H2 — redirect setup (rubash#4325)

| probe (best-rep slope) | rubash | GNU | ratio | rubash marginal | GNU marginal |
|---|---|---|---|---|---|
| `: x` (dispatched floor) | 17.6 us | 6.3 us | 2.80x | | |
| `: >/dev/null` | 75.3 us | 30.2 us | 2.49x | +57.7 us over `: x` | +23.9 us |
| `: >>/dev/null` | 75.4 us | 29.0 us | 2.60x | | |
| `: 2>/dev/null` | 81.4 us | 27.8 us | 2.93x | | |
| `: 2>&1` (dup only, no open) | 40.4 us | 18.3 us | 2.21x | +22.8 us | +12.1 us |
| `: $v >/dev/null` | 89.0 us | 32.0 us | 2.78x | +67.9 us over `: $v` | +24.8 us |
| `echo x >/dev/null` | 100.9 us | 32.4 us | 3.12x | | |
| `: >probe.tmp` (real NTFS file) | 290.7 us | 144.3 us | 2.01x | +273 us | +138 us |

After #4342 the Linux redirect delta was 20.6 us (issue comment); on
Windows the same engine pays ~58 us per redirected command, 2.4x the
same-platform GNU delta. Even a dup-only redirect (`2>&1`, no open) costs
+22.8 us, so the per-command redirect bookkeeping (save/apply/restore of
the std handles, the walks #4342 collapsed) is the larger half; the NUL /
file opens are the rest (profiled: ~52 us in execute_materialized_command,
~30 us elsewhere in dispatch).

### 3.3 H3/H7 — word expansion (rubash#4324)

| probe | rubash | GNU | rubash marginal over `x=$v` | GNU marginal |
|---|---|---|---|---|
| `x=hello` | 8.7 us | 5.1 us | | |
| `x=$v` | 12.6 us | 6.8 us | (bar <= 4 us, Linux) | |
| `x=${v:-DEF}` | 22.3 us | 7.0 us | +9.8 us | +0.3 us |
| `x=${#v}` | 28.9 us | 7.2 us | +16.3 us | +0.4 us |
| `x=${v#h}` | 32.9 us | 9.3 us | +20.4 us | +2.5 us |
| `x=${v:=DEF}` | 32.4 us | 7.3 us | +19.9 us | +0.5 us |
| `x=${v/o/0}` | 36.5 us | 10.0 us | +23.9 us | +3.3 us |
| `x=${u:-${u2:-$v}}` | 38.7 us | 10.6 us | +26.2 us | +3.9 us |
| `x=${v:1:2}` | 55.4 us | 10.3 us | +42.8 us | +3.5 us |
| `: $v` | 21.1 us | 7.2 us | +3.6 us over `: x` | +0.9 us |

The plain-reference path is within 2x of GNU; the operator forms are not
(3.2–5.4x). The profile puts the operator cost in the assignment-only
path (2.4 us/iter for `x=$v` -> 13–44 us/iter with an operator), i.e. the
#4324 D1 "operator fast route" is the lever, not the per-reference
fan-out alone.

### 3.4 H4–H8 — dispatch (rubash#3232)

| probe | rubash | GNU | ratio |
|---|---|---|---|
| `true` | 15.2 us | 7.1 us | 2.14x |
| `:; :` (two dispatched) | 24.7 us | 8.5 us | 2.90x |
| `((n += 1))` | 10.1 us | 8.6 us | 1.18x (median 2.56x; noisy) |
| `f` (empty function) | 48.9 us | 13.4 us | 3.66x |
| `[ $v = hello ]` | 30.6 us | 11.5 us | 2.67x |
| `test $v = hello` | 29.9 us | 9.5 us | 3.15x |
| `[[ $v == hello ]]` | 17.3 us | 9.7 us | 1.78x |
| `set -- a b c; shift` | 33.0 us | 15.3 us | 2.16x |
| `OPTIND=1; getopts a o` | 36.9 us | 13.7 us | 2.70x |
| `declare -i n=1+2` | 87.7 us | 11.8 us | 7.44x |
| `readonly -p RO_P >/dev/null` | 114.5 us | 34.6 us | 3.31x |
| `while ((i < N)); do ((i++)); done` (per iter) | 13.9 us | 4.7 us | 2.95x |
| `while [ $i -lt N ]; …` | 25.6 us | 9.8 us | 2.61x |
| `while [[ $i -lt N ]]; …` | 23.6 us | 6.6 us | 3.57x |
| `while :; do [ $i -ge N ] && break; …` | 39.7 us | 13.0 us | 3.04x |
| #3232 user repro `while [ ]; printf; ((i++)); done >/dev/null` | 72.7 us | 17.1 us | 4.24x |

`for ((…)); do :; done` measures 1.2 vs 6.1 us/iter (0.20x): that is the
bare-`:` fast driver (2.3), not a lead in dispatch. The builtin base is
not a PATH search: `true` costs the same under the host's 51-entry PATH
and a 3-entry PATH (13.6 vs 11.4 us, scratch best-of-3, within noise).

### 3.5 Start-up (per launch, median wall, panel A)

| case | rubash | niu | GNU | rubash/GNU | niu − rubash |
|---|---|---|---|---|---|
| `-c ''` (empty_c) | 25.7 ms | 33.2 ms | 55.0 ms | 0.47x | +7.5 ms |
| `-c true` | 29.7 ms | 41.0 ms | 64.1 ms | 0.46x | +11.3 ms |
| `--norc -c` | 27.3 ms | 40.0 ms | 75.6 ms | 0.36x | +12.7 ms |
| `--posix -c` | 22.4 ms | 30.7 ms | 46.1 ms | 0.48x | +8.3 ms |
| script file, no-op | 25.8 ms | 44.6 ms | 50.0 ms | 0.52x | +18.8 ms |
| script file, small | 24.5 ms | 45.2 ms | 54.1 ms | 0.45x | +20.6 ms |
| `--version` | 21.6 ms | 23.9 ms | 32.2 ms | 0.67x | +2.3 ms |
| env +1000 vars | 42.5 ms | 49.9 ms | 78.0 ms | 0.55x | +7.4 ms |
| source 2000-function lib | 177.4 ms | 181.6 ms | 76.3 ms | **2.32x** | +4.3 ms |

rubash out-starts the MSYS runtime on every start-up case but one; the
exception is parse/define throughput (`biglib_source`, cf. the parse
category on Linux). niu's host layer adds 7–14 ms to `-c` start-up and
~19–21 ms to running a script file (the niubash #562 non-interactive fast
path territory, measured here on Windows). `login_c`/`interactive_c` are
not comparable on this host (GNU runs Git's MSYS `/etc/profile` chain:
536/156 ms; rubash/niu do not read it). The `lad_path*` ladders are
`cap:posix-path` and were reported inapplicable.

### 3.6 Console A/B through the suite (`--console detached`)

Two separate passes (A2 console inherited, 21:58–22:15; A3 detached,
22:44, `windows-x86_64/detached/`), median slope us/op:

| probe | rubash inherited | rubash detached | GNU inherited | GNU detached |
|---|---|---|---|---|
| `echo x` | 119.5 | **11.7** | 9.2 | 6.8 |
| `echo x >/dev/null` | 100.4 | 53.9 | 35.0 | 22.8 |
| `: >/dev/null` | 78.7 | 43.1 | 30.9 | 20.4 |
| `: x` | 15.8 | 10.0 | 7.6 | 5.4 |
| `: $v` | 21.8 | 13.2 | 7.5 | 6.9 |
| `true` | 15.6 | 10.8 | 7.0 | 6.5 |
| #3232 user repro (per iter) | 80.7 | 46.5 | 16.7 | 12.9 |

A2 started at 100% CPU busy (25 cargo, 6 rustc), A3 at 13% — so GNU's
own rows dropped 1.1–1.5x between the passes and rubash's non-writing
rows by a similar factor; the console-specific effect is the `echo x`
row alone: 10.2x for rubash vs 1.35x for GNU. The per-row interleaved
A/B in 3.1 isolates it the same way (`: x`, `: >/dev/null`, `echo x
>/dev/null` unaffected). Redirected writes do not take the
`write_handle` path; only writes to the inherited std handles do.

A3 doubles as a quiet-window check of the saturated passes: its
rubash/GNU ratios are `: x` 1.85x, `true` 1.66x, `: $v` 1.91x,
`: >/dev/null` 2.11x, `echo x >/dev/null` 2.36x, user repro 3.60x,
against 2.09x / 2.22x / 2.92x / 2.55x / 2.87x / 4.85x in the 100%-busy
A2 pass (median slope). **Saturation inflates rubash more than GNU: the
saturated ratios in this report run 13–53% above a quiet window** — read
them as upper-leaning. Every row stays behind GNU in both windows.

### 3.7 hotloop issue families (729 cases, rubash vs GNU)

`--select tools/panels/issue-hotspots.txt --category hotloop`, reps 3,
slope, `--autorange-down`; rubash 729/729 ok, GNU 725/729 (three verify
runs timed out at 180 s — 10000 MSYS `fork()`s at ~17 ms each — and
`cat <(:)` failed under MSYS). Full tables:
`windows-x86_64/hotspots-hotloop.md` (best-rep) and
`hotspots-hotloop-median.md`. The first 718 cases ran 22:03–00:03 local
under the same saturation as A2; a 2-hour job limit stopped the pass and
`--resume` measured the last 11 (redirect-family rows) at 02:53–03:19
(47% busy) — the result meta records that resume pass's conditions.

| family | issue | compared | median ratio (best-rep) | median ratio (median) | median rubash | median GNU |
|---|---|---|---|---|---|---|
| exp: `x=${…}` matrix | #4324 | 221 | **2.63x** | 2.64x | 22.2 us | 7.9 us |
| expw: `echo ${…} >/dev/null` matrix | #4325 / #4324 | 208 | **3.13x** | 3.12x | 110.2 us | 33.6 us |
| redirect forms | #4325 | 56 | **2.55x** | 2.48x | 88.8 us | 34.6 us |
| test / `[` / `[[` | #3232 | 11 | 2.12x | 2.20x | 24.6 us | 11.4 us |
| test int, literal operand (error path) | #3232 | 30 | 10.62x | 11.09x | 150.5 us | 13.9 us |
| if / && / \|\| / ! | #3232 | 10 | 4.45x | 4.34x | 55.1 us | 12.3 us |
| control flow | #3232 | 75 | 3.37x | 3.59x | 57.6 us | 17.0 us |
| readonly / shift / getopts | #3232 | 16 | 2.56x | 2.47x | 60.2 us | 21.2 us |
| declare / typeset / eval / let | #3232 | 65 | 3.18x | 3.24x | 47.3 us | 12.4 us |
| function calls | #4324 | 13 | 3.79x | 3.54x | 69.6 us | 17.8 us |
| loop drivers (`script_while_*`) | #3232 | 3 | 4.58x | 5.32x | 48.1 us | 12.1 us |
| mapfile / readarray | #3232 | 15 | 0.07x | 0.07x | 1.40 ms | 19.17 ms |

Against the issues' family bars (exp/expw <= 1.5x; Linux values 3.91x /
2.70x after #4342): Windows exp **2.63x**, expw **3.13x** — the expw
family carries both the redirect (H2) and the expansion cost (H3/H7).

What the Top-N adds beyond the probes:
- **H1 everywhere output happens**: `declare -p` dumps (2.15 ms vs
  0.24 ms, 8.95x), `select` menus on stderr (7.6–9.3x), `echo x
  2>/dev/null` (10.3x), `exec {fd}>&1; echo x >&$fd` (9.4x),
  `echo x 2>err.txt` (6.1x) — all write to an inherited (or duplicated)
  std handle while a console is attached.
- **H11 — process-substitution early stop costs ~50 ms.**
  `mapfile -t ma < <(printf …)` is 13x *faster* than GNU (1.3 vs 17.7 ms:
  rubash does not fork), but every row whose consumer stops before EOF
  or runs a callback pays a flat ~50 ms: `mapfile -n 1` 50.7 ms,
  `readarray -n 2` 56.6 ms, `mapfile -C mcb -c 1` 50.5 ms, `read x <
  <(echo hi)` 49.2 ms (GNU 18–20 ms; 2.5–3.0x). The flat value points
  at a timed wait in the Windows teardown of the producer; candidates
  (unconfirmed): `pipeline_exec.rs` `wait_pipeline_member_interruptibly`
  (50 ms wait slices on non-unix) and the non-unix natural-exit window
  (100 ms, 5 ms poll) that emulates SIGPIPE for an early-closed reader.
- `for y in "${a[@]}"` over 64 elements: 1.05 ms vs 0.40 ms (2.6x,
  ~16 vs ~6 us per element).
- The error-path `t_int` rows (10.6x) are H1 on stderr plus the
  diagnostic formatting (2.3).

### 3.8 Where rubash leads on Windows

- **Command substitution**: `x=$(echo x)` 50.5 us vs 16.2 ms per op
  (scratch slope; MSYS emulates `fork()`), ~320x — the in-process comsub
  model is the single largest Windows win (A-table `comsub_loop`
  0.003x, `pipe_200` 0.008x, section 4).
- **Here-docs / here-strings into `cat`** (`cat <<< hi`, `cat <<EOF`):
  0.23–0.74 ms vs 22–28 ms (0.01–0.03x) — no process is spawned;
  likewise `mapfile … < <(printf …)` read to EOF (0.06–0.07x) and the
  fork-heavy subshell rows GNU could not finish in 180 s.
- **Start-up**: 0.36–0.67x of GNU-MSYS on every start-up case except
  library sourcing (section 3.5).
- **External spawn** is at par (19–25 ms per MSYS `true.exe` child for
  all three shells; it is the child's runtime start-up, not the shell).
- Not a lead: `for ((…)); do :; done` (0.2x) and `hotloop.floor_colon`
  are the bare-`:` fast driver (section 2.3).

## 4. A-table on Windows (atable/run.py)

rubash `acc2eab74` vs GNU 5.2.37 (MSYS); reps 5 (start-up 20),
interleaved with alternating order, medians, seconds; `--priority above`,
`--path-prepend D:\Git\usr\bin`. **All 30 cases: stdout sha256 identical
to GNU, rc ok.** Every case started outside the quiet gate (65–90% CPU
busy, 15–19 cargo+rustc) and is LOAD-FLAGGED in the gate log. Raw:
`atable/results/windows-20261203-rubash-vs-gnu.{json,md}`.

| case | rubash wall | GNU wall | ratio wall | ratio user | Linux 12-02 (1.5.3, wall) |
|---|---|---|---|---|---|
| assign_20k | 0.9649 | 0.1160 | **8.32x** | 15.00x | 10.08x |
| floor_flat | 0.6661 | 0.0853 | **7.81x** | 10.25x | 8.55x |
| string_ops | 4.2202 | 0.7621 | **5.54x** | 5.78x | 6.95x |
| big_scalar | 0.2739 | 0.0889 | 3.08x | n/m | 3.28x |
| array_fill_30000 | 0.8979 | 0.3138 | 2.86x | 3.06x | 4.20x |
| heredoc_10mb | 0.6817 | 0.2497 | 2.73x | 4.29x | 5.43x |
| func_20k | 0.6463 | 0.2394 | 2.70x | 2.86x | 4.18x |
| floor_if | 0.1905 | 0.0710 | 2.68x | 2.75x | 5.56x |
| array_braced_read_8000 | 0.4024 | 0.1539 | 2.61x | 3.83x | 6.13x |
| assoc_fill_100k | 3.0621 | 1.2136 | 2.52x | 2.71x | 4.28x |
| array_iterate_40000 | 0.6386 | 0.3035 | 2.10x | 2.19x | 4.07x |
| array_iterate_20000 | 0.4455 | 0.2138 | 2.08x | 2.67x | 4.36x |
| pos_5000 | 0.2861 | 0.1417 | 2.02x | 2.14x | 7.12x |
| array_arith_read_8000 | 0.3050 | 0.1554 | 1.96x | 2.67x | 4.35x |
| floor_if_redir | 0.1880 | 0.0975 | 1.93x | n/m | 4.80x |
| array_iterate_10000 | 0.4361 | 0.2431 | 1.79x | 1.71x | 4.49x |
| read_loop_100k | 5.7681 | 3.2439 | 1.78x | 2.27x | 3.61x |
| arith_200k | 2.7582 | 1.7227 | 1.60x | 1.63x | 2.86x |
| array_fill_4000 | 0.1365 | 0.0895 | 1.52x | n/m | 3.77x |
| floor_redir | 0.2567 | 0.1716 | 1.50x | 2.00x | 4.31x |
| array_literal_100k | 0.7099 | 0.4874 | 1.46x | 1.57x | 1.56x |
| declare_p_dump | 0.3754 | 0.2594 | 1.45x | 1.53x | 0.90x |
| arith_20k | 0.2656 | 0.1932 | 1.37x | 1.50x | 2.74x |
| func_2k | 0.0867 | 0.0747 | 1.16x | n/m | 3.61x |
| spawn_true | 8.4376 | 7.6949 | 1.10x | 0.97x | 11.94x |
| comsub_nest50 | 0.5356 | 0.8695 | 0.62x | 1.61x | 8.11x |
| startup_echo | 0.0295 | 0.0528 | 0.56x | n/m | 1.51x |
| startup_colon | 0.0247 | 0.0533 | 0.46x | n/m | 1.60x |
| pipe_200 | 0.0507 | 6.2193 | **0.008x** | n/m | 0.06x |
| comsub_loop | 0.0572 | 16.3658 | **0.003x** | n/m | 0.11x |

The Linux column (atable/results/smoke-153-2026-12-02, different host and
build) is for shape only — never a regression verdict across platforms
(DESIGN 7.1). The Windows shape: the flat-script floor is the outlier.
`floor_flat`/`assign_20k` are 20000 top-level lines with no loop; a
scaling probe (flat `:` / `v=N` scripts of 2.5k–40k lines, best of 3)
gives rubash a **linear ~18 us per top-level line vs ~2.4 us for GNU
(7.5x)** — each fresh top-level command pays its parse (~6 us) on top of
the ~12 us dispatch base, so it is H7 plus the per-command parse, not a
quadratic scan. Small-N cases (`func_2k`, `array_fill_4000`) understate
ratios because MSYS start-up (~50 ms) is inside the timed wall.

niu `66178b57` subset vs GNU (`atable/results/windows-20261203-niu-vs-gnu.*`):
in-process rows track rubash (`floor_flat` 6.00x, `floor_if` 2.64x,
`floor_redir` 1.70x, `arith_20k` 1.21x, `func_2k` 1.82x); `comsub_loop`
0.01x and `pipe_200` 0.01x; start-up `startup_colon` 37.1 ms vs rubash
24.7 ms vs GNU 52.7 ms (niu's host adds ~12 ms).

## 5. Phase attribution (RUBASH_EXEC_PROFILE=1)

`tools/rubash_exec_profile.py`, 20000 iterations per probe, microseconds
per loop iteration including profiler overhead (full table:
`windows-x86_64/exec-profile-rubash.md`). `for_body` is the probe body;
`for_test` + `for_update` the arith-for driver.

| probe | for_body | dominant inner phase(s) | reading |
|---|---|---|---|
| `: x` | 11.9 | matcmd 3.2, chain 1.9 | dispatched floor; driver adds for_test 1.6 + for_update 3.2 |
| `x=$v` | 9.9 | empty 2.5, chain 2.3 | assignment-only path |
| `x=${v:-DEF}` … `x=${v:1:2}` | 18.3 … 47.2 | empty 11.4 … 39.7 | the operator cost lives in the assignment path (H3) |
| `: $v` | 30.2 | expand 10.9, matcmd 5.3 | one `$v` argv word (H7) |
| `[ $v = hello ]` / `test …` | 24.6 / 20.6 | expand 10.8 / 7.4 | word expansion of test operands (H8) |
| `[[ $v == hello ]]` | 10.6 | (none above 2) | conditional path avoids argv expansion |
| `f` | 40.5 | chain 13.9, matcmd 3.7 | function call (H4) |
| `: >/dev/null` | 92.6 | matcmd 50.1, linecmd 4.1, expand 4.1 | ~30 us outside the named phases (H2) |
| `: 2>&1` | 33.8 | matcmd 8.9 | dup-only redirect |
| `echo x` (console attached) | 523.2 | matcmd 499.4 | the console call (H1); 202.6 in a first run — conhost latency varies |
| `declare -i n=1+2` | 87.5 | matcmd 61.5, expand 10.7 | H5 |
| `readonly -p RO_P >/dev/null` | 107.6 | matcmd 64.8 | H5 (+ redirect) |
| `OPTIND=1; getopts a o` | 48.1 | matcmd 22.6 | |
| `test i -eq 5 2>/dev/null` | 129.2 | matcmd 74.7 | error diagnostic + redirect |

Absolute values move between runs on this host (two runs: `echo x`
for_body 202.6 vs 523.2 us), the attribution pattern does not.

## 6. Reproduce

```powershell
# builds (detached worktrees of the fetched masters; target dir on D:)
$env:CARGO_TARGET_DIR = 'D:\orca-targets\o5-shellbench'
cargo build --release --locked --bin rubash   # in <rubash acc2eab74>
cargo build --release --locked --bin niu      # in <niubash 66178b57>, ../rubash = acc2eab74
$T='D:\orca-targets\o5-shellbench'; $G='D:\Git\usr\bin\bash.exe'
$C='--slope','--priority','above','--path-prepend','D:\Git\usr\bin','--workroot',"$T\work"

# start-up family + first probe pass (panel A) -> windows-x86_64/20261203-100011-*
python bench.py run --shell $T\release\rubash.exe --shell $T\release\niu.exe --shell $G `
  --name rubash --name niu --name gnu --filter '^(probe|startup)\.' --reps 7 @C
# probe category, final set (A2; resumed once under the same stamp) -> windows-x86_64/20261203-135802-*
python bench.py run (same three shells) --category probe --reps 7 @C
# output-path A/B without a console (A3) -> windows-x86_64/detached/20261203-144403-*
python bench.py run --shell $T\release\rubash.exe --shell $G --name rubash --name gnu `
  --filter '^probe\.(colon_arg|echo|echo_devnull|colon_devnull|colon_var|true|drv_user_repro)$' `
  --reps 7 --console detached @C
# hotloop issue families (B; killed by a 2 h job limit at 718/729, finished with --resume)
#   -> windows-x86_64/20261203-140308-*
python bench.py run --shell $T\release\rubash.exe --shell $G --name rubash --name gnu `
  --select tools\panels\issue-hotspots.txt --category hotloop --reps 3 --target-ms 120 `
  --autorange-down @C   [--resume 20261203-140308]
# A-table -> atable/results/windows-20261203-{rubash,niu}-vs-gnu.*
python atable\run.py --subject $T\release\rubash.exe --oracle $G --reps 5 --startup-reps 20 `
  --gate-wait 20 --max-busy 50 --priority above --path-prepend D:\Git\usr\bin
python atable\run.py --subject $T\release\niu.exe --oracle $G ... `
  --only '^(startup_|floor_|spawn_true|comsub_loop|pipe_200|func_2k|arith_20k)'
# analysis
python tools\hotspots.py results\windows-x86_64\20261203-100011-*.json `
  results\windows-x86_64\20261203-135802-*.json --reference gnu --metric auto-min
python tools\hotspots.py results\windows-x86_64\20261203-140308-*.json --reference gnu --metric auto-min
python tools\rubash_exec_profile.py --rubash $T\release\rubash.exe --iters 20000
```

The scratch A/B probes quoted in 2.x/3.1/4 (console A/B, PATH-length
A/B, flat-script scaling) were one-off best-of-3 slope runs outside the
suite; their suite equivalents are A3 (console) and the A-table
(`floor_flat`, `assign_20k`).

## 7. Owed (not run in this pass)

- A quiet-machine re-run: every pass here ran on a host saturated by
  other agents' builds (section 1). Ratios are robust to that (interleaved,
  slope), absolute microseconds are not quotable outside this report.
- A genuine GNU bash **5.3** on Windows (the reference here is 5.2.37).
- Full-corpus `--verify-only` hygiene on Windows (4341 cases × shells);
  only the panels above were run.
- The `cond` (358), `glob2`, `jobs2`, `data2`, `misc2` (non-redirect)
  hotloop families on Windows; the Linux leg of the new probe category.
- Re-measurement after the rubash lanes land fixes (the probe bars are
  pinned for exactly that).
