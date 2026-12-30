# Issue hotspot report

- platform: windows-x86_64
- gnu (reference): `D:\Git\usr\bin\bash.exe` -- GNU bash, version 5.2.37(1)-release (x86_64-pc-msys) (sha256 fc362aae1f21...)
- niu: `D:\orca-targets\o5-shellbench\release\niu.exe` -- rubash   git acc2eab74990 (sha256 33b78bf28c47...)
- rubash: `D:\orca-targets\o5-shellbench\release\rubash.exe` -- build: acc2eab74 (release) (sha256 73d22e846ebd...)
- metric: auto (per-op; ratio = subject / gnu)
- machine at run start: {"builders": {"cargo": 18, "link": 1, "rustc": 13}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 25, "cl": 1, "link": 3, "rustc": 6}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 18, "link": 1, "rustc": 13}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 25, "cl": 1, "link": 3, "rustc": 6}, "cpu_busy_pct": 100.0}

## niu vs gnu

### Acceptance bars (issue probes)

Bars are the issues' Linux slope numbers; on windows-x86_64 read the same-platform gnu column and the ratio, not pass/fail against the absolute bar (DESIGN 7.1).

| probe | issue | kind | niu | bar | gnu | ratio | bar met |
|---|---|---|---|---|---|---|---|
| probe.assign_var | rubash#4324 | absolute | 11.83 us | <= 4.00 us | 8.39 us | 1.41x | no |
| probe.colon_devnull | rubash#4325 | absolute | 77.93 us | <= 8.00 us | 30.87 us | 2.52x | no |
| probe.op_assign_default | rubash#4324 | marginal over probe.assign_var | 20.87 us | <= 1.00 us | -1.69 us | - | no |
| probe.op_default | rubash#4324 | marginal over probe.assign_var | 19.36 us | <= 1.00 us | 23.48 us | 0.82x | no |
| probe.op_length | rubash#4324 | marginal over probe.assign_var | 18.98 us | <= 1.00 us | -1.08 us | - | no |
| probe.op_nested | rubash#4324 | marginal over probe.assign_var | 25.63 us | <= 1.00 us | 2.98 us | 8.59x | no |
| probe.op_replace | rubash#4324 | marginal over probe.assign_var | 26.58 us | <= 1.00 us | 842 ns | 31.56x | no |
| probe.op_substr | rubash#4324 | marginal over probe.assign_var | 42.50 us | <= 1.00 us | 1.52 us | 27.94x | no |
| probe.op_trim | rubash#4324 | marginal over probe.assign_var | 20.59 us | <= 1.00 us | 2.07 us | 9.96x | no |

### Marginal costs

| probe | over | what | niu | gnu |
|---|---|---|---|---|
| probe.colon2 | probe.colon_arg | one more dispatched ':' | 15.99 us | -732 ns |
| probe.true | probe.colon_arg | 'true' vs ': x' | -2.29 us | -566 ns |
| probe.colon_devnull | probe.colon_arg | redirect >/dev/null on ':' | 59.24 us | 23.30 us |
| probe.colon_devnull_var | probe.colon_var | redirect on ': $v' | 68.09 us | 24.53 us |
| probe.echo_devnull | probe.echo | redirect >/dev/null on echo | -1.45 us | 25.84 us |
| probe.colon_dup | probe.colon_arg | dup-only redirect 2>&1 | 22.75 us | 9.28 us |
| probe.colon_file | probe.colon_arg | real-file truncate redirect | 303.72 us | 135.48 us |
| probe.colon_var | probe.colon_arg | one $v argument vs literal | 4.26 us | -110 ns |
| probe.assign_lit | probe.colon_arg | assignment word vs ': x' | -8.25 us | -2.58 us |
| probe.assign_var | probe.assign_lit | one $v reference | 1.38 us | 3.40 us |
| probe.func_call | probe.colon_arg | function call | 26.14 us | 9.45 us |
| probe.test_bracket | probe.colon_arg | [ ] test | 6.72 us | 2.62 us |
| probe.test_dbracket | probe.colon_arg | [[ ]] test | -1.50 us | 877 ns |
| probe.spawn_k500 | probe.spawn_k0 | +500 exported vars per spawn | 3.29 ms | -373.00 us |

### Issue families

| family | issue | cases | compared | median ratio | geomean | behind | leading | median niu | median gnu |
|---|---|---|---|---|---|---|---|---|---|
| loop drivers | #3232 | 6 | 6 | 3.41x | 1.95x | 5 | 1 | 25.28 us | 6.58 us |
| acceptance probes | all | 39 | 39 | 2.64x | 2.33x | 34 | 4 | 34.69 us | 10.18 us |
| start-up (per launch) | start-up | 24 | 19 | 0.64x | 0.53x | 1 | 18 | 39.96 ms | 62.93 ms |

### Top hotspots by excess time per op (niu - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | niu | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | probe.spawn_k500 | 25.69 ms | 24.50 ms | 1.19 ms | 1.05x | 29% |
| 2 | probe.colon_file | 322.41 us | 143.05 us | 179.37 us | 2.25x | 7% |
| 3 | probe.echo | 99.68 us | 9.20 us | 90.48 us | 10.83x | 15% |
| 4 | probe.readonly_p | 112.65 us | 37.87 us | 74.78 us | 2.97x | 22% |
| 5 | probe.echo_devnull | 98.22 us | 35.04 us | 63.19 us | 2.80x | 12% |
| 6 | probe.drv_user_repro | 79.55 us | 16.65 us | 62.90 us | 4.78x | 5% |
| 7 | probe.colon_devnull_var | 91.04 us | 31.99 us | 59.05 us | 2.85x | 9% |
| 8 | probe.declare_i | 75.74 us | 21.84 us | 53.89 us | 3.47x | 191% |
| 9 | probe.colon_stderr_devnull | 90.53 us | 37.16 us | 53.37 us | 2.44x | 52% |
| 10 | probe.colon_devnull | 77.93 us | 30.87 us | 47.07 us | 2.52x | 5% |
| 11 | probe.colon_devnull_append | 77.16 us | 31.11 us | 46.05 us | 2.48x | 19% |
| 12 | probe.op_substr | 54.33 us | 9.91 us | 44.42 us | 5.48x | 6% |
| 13 | probe.drv_while_colon_test | 44.06 us | 13.24 us | 30.82 us | 3.33x | 10% |
| 14 | probe.op_replace | 38.41 us | 9.23 us | 29.17 us | 4.16x | 6% |
| 15 | probe.colon2 | 34.69 us | 6.83 us | 27.85 us | 5.08x | 70% |
| 16 | probe.func_call | 44.84 us | 17.01 us | 27.82 us | 2.64x | 32% |
| 17 | probe.op_nested | 37.46 us | 11.37 us | 26.09 us | 3.29x | 13% |
| 18 | probe.op_assign_default | 32.70 us | 6.70 us | 26.00 us | 4.88x | 8% |
| 19 | probe.colon_dup | 41.44 us | 16.85 us | 24.60 us | 2.46x | 4% |
| 20 | probe.op_length | 30.81 us | 7.31 us | 23.50 us | 4.21x | 11% |
| 21 | probe.getopts_one | 36.52 us | 13.21 us | 23.31 us | 2.76x | 5% |
| 22 | probe.op_trim | 32.43 us | 10.46 us | 21.97 us | 3.10x | 9% |
| 23 | probe.drv_while_test | 27.18 us | 6.46 us | 20.72 us | 4.21x | 27% |
| 24 | probe.shift_reset | 33.22 us | 14.61 us | 18.61 us | 2.27x | 4% |
| 25 | probe.drv_while_dbracket | 23.38 us | 6.69 us | 16.69 us | 3.50x | 5% |

### Top hotspots by ratio

| # | case | niu | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | probe.echo | 99.68 us | 9.20 us | 10.83x | 15% |
| 2 | probe.op_substr | 54.33 us | 9.91 us | 5.48x | 6% |
| 3 | probe.colon2 | 34.69 us | 6.83 us | 5.08x | 70% |
| 4 | probe.op_assign_default | 32.70 us | 6.70 us | 4.88x | 8% |
| 5 | probe.drv_user_repro | 79.55 us | 16.65 us | 4.78x | 5% |
| 6 | probe.op_length | 30.81 us | 7.31 us | 4.21x | 11% |
| 7 | probe.drv_while_test | 27.18 us | 6.46 us | 4.21x | 27% |
| 8 | probe.op_replace | 38.41 us | 9.23 us | 4.16x | 6% |
| 9 | probe.drv_while_dbracket | 23.38 us | 6.69 us | 3.50x | 5% |
| 10 | probe.declare_i | 75.74 us | 21.84 us | 3.47x | 191% |
| 11 | probe.drv_while_colon_test | 44.06 us | 13.24 us | 3.33x | 10% |
| 12 | probe.op_nested | 37.46 us | 11.37 us | 3.29x | 13% |
| 13 | probe.op_trim | 32.43 us | 10.46 us | 3.10x | 9% |
| 14 | probe.colon_var | 22.95 us | 7.45 us | 3.08x | 31% |
| 15 | probe.readonly_p | 112.65 us | 37.87 us | 2.97x | 22% |
| 16 | probe.drv_while_arith | 13.26 us | 4.50 us | 2.95x | 5% |
| 17 | probe.colon_devnull_var | 91.04 us | 31.99 us | 2.85x | 9% |
| 18 | probe.echo_devnull | 98.22 us | 35.04 us | 2.80x | 12% |
| 19 | probe.getopts_one | 36.52 us | 13.21 us | 2.76x | 5% |
| 20 | probe.func_call | 44.84 us | 17.01 us | 2.64x | 32% |
| 21 | probe.colon_devnull | 77.93 us | 30.87 us | 2.52x | 5% |
| 22 | probe.test_bracket | 25.41 us | 10.18 us | 2.50x | 17% |
| 23 | probe.colon_devnull_append | 77.16 us | 31.11 us | 2.48x | 19% |
| 24 | probe.arith_cmd | 11.35 us | 4.58 us | 2.48x | 48% |
| 25 | probe.colon_arg | 18.70 us | 7.56 us | 2.47x | 66% |

### Where niu leads

| case | niu | gnu | ratio |
|---|---|---|---|
| probe.drv_for_arith | 502 ns | 6.31 us | 0.08x |
| probe.colon | 953 ns | 6.95 us | 0.14x |
| probe.spawn_k0 | 22.40 ms | 24.87 ms | 0.90x |
| probe.op_default | 31.19 us | 31.87 us | 0.98x |
| probe.spawn_k500 | 25.69 ms | 24.50 ms | 1.05x |
| probe.assign_var | 11.83 us | 8.39 us | 1.41x |
| probe.test_builtin | 10.17 us | 6.41 us | 1.59x |
| probe.test_dbracket | 17.20 us | 8.44 us | 2.04x |
| probe.assign_lit | 10.45 us | 4.99 us | 2.10x |
| probe.colon_file | 322.41 us | 143.05 us | 2.25x |

### Start-up (per launch)

| case | niu | gnu | ratio |
|---|---|---|---|
| startup.biglib_source | 181.65 ms | 76.33 ms | 2.38x |
| startup.script_noop | 44.62 ms | 49.98 ms | 0.89x |
| startup.script_small | 45.15 ms | 54.11 ms | 0.83x |
| startup.noprofile_login_c | 35.00 ms | 46.39 ms | 0.75x |
| startup.version_only | 23.91 ms | 32.24 ms | 0.74x |
| startup.lad_env@100 | 37.67 ms | 51.89 ms | 0.73x |
| startup.posix_c | 30.67 ms | 46.08 ms | 0.67x |
| startup.lad_env@10 | 33.36 ms | 51.94 ms | 0.64x |
| startup.true_c | 40.98 ms | 64.05 ms | 0.64x |
| startup.lad_env@1000 | 49.88 ms | 78.01 ms | 0.64x |
| startup.empty_c | 33.25 ms | 54.96 ms | 0.60x |
| startup.assign_c | 37.29 ms | 62.93 ms | 0.59x |
| startup.lad_rc@2000 | 183.64 ms | 324.74 ms | 0.57x |
| startup.subshell_c | 33.03 ms | 59.79 ms | 0.55x |
| startup.norc_c | 39.96 ms | 75.61 ms | 0.53x |
| startup.lad_rc@200 | 53.45 ms | 205.35 ms | 0.26x |
| startup.interactive_c | 38.49 ms | 155.51 ms | 0.25x |
| startup.lad_rc@10 | 55.01 ms | 410.89 ms | 0.13x |
| startup.login_c | 42.68 ms | 536.13 ms | 0.08x |

### Unmeasurable (5)

status niu/gnu: inapplicable/inapplicable x5

- startup.lad_pathhit@100 (inapplicable / inapplicable)
- startup.lad_pathhit@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@100 (inapplicable / inapplicable)
- startup.lad_pathmiss@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@5 (inapplicable / inapplicable)

## rubash vs gnu

### Acceptance bars (issue probes)

Bars are the issues' Linux slope numbers; on windows-x86_64 read the same-platform gnu column and the ratio, not pass/fail against the absolute bar (DESIGN 7.1).

| probe | issue | kind | rubash | bar | gnu | ratio | bar met |
|---|---|---|---|---|---|---|---|
| probe.assign_var | rubash#4324 | absolute | 13.20 us | <= 4.00 us | 8.39 us | 1.57x | no |
| probe.colon_devnull | rubash#4325 | absolute | 78.74 us | <= 8.00 us | 30.87 us | 2.55x | no |
| probe.op_assign_default | rubash#4324 | marginal over probe.assign_var | 22.50 us | <= 1.00 us | -1.69 us | - | no |
| probe.op_default | rubash#4324 | marginal over probe.assign_var | 12.43 us | <= 1.00 us | 23.48 us | 0.53x | no |
| probe.op_length | rubash#4324 | marginal over probe.assign_var | 16.51 us | <= 1.00 us | -1.08 us | - | no |
| probe.op_nested | rubash#4324 | marginal over probe.assign_var | 25.85 us | <= 1.00 us | 2.98 us | 8.67x | no |
| probe.op_replace | rubash#4324 | marginal over probe.assign_var | 25.50 us | <= 1.00 us | 842 ns | 30.29x | no |
| probe.op_substr | rubash#4324 | marginal over probe.assign_var | 43.37 us | <= 1.00 us | 1.52 us | 28.51x | no |
| probe.op_trim | rubash#4324 | marginal over probe.assign_var | 19.72 us | <= 1.00 us | 2.07 us | 9.53x | no |

### Marginal costs

| probe | over | what | rubash | gnu |
|---|---|---|---|---|
| probe.colon2 | probe.colon_arg | one more dispatched ':' | 11.37 us | -732 ns |
| probe.true | probe.colon_arg | 'true' vs ': x' | -250 ns | -566 ns |
| probe.colon_devnull | probe.colon_arg | redirect >/dev/null on ':' | 62.93 us | 23.30 us |
| probe.colon_devnull_var | probe.colon_var | redirect on ': $v' | 66.93 us | 24.53 us |
| probe.echo_devnull | probe.echo | redirect >/dev/null on echo | -19.09 us | 25.84 us |
| probe.colon_dup | probe.colon_arg | dup-only redirect 2>&1 | 25.98 us | 9.28 us |
| probe.colon_file | probe.colon_arg | real-file truncate redirect | 297.04 us | 135.48 us |
| probe.colon_var | probe.colon_arg | one $v argument vs literal | 5.97 us | -110 ns |
| probe.assign_lit | probe.colon_arg | assignment word vs ': x' | -4.59 us | -2.58 us |
| probe.assign_var | probe.assign_lit | one $v reference | 1.97 us | 3.40 us |
| probe.func_call | probe.colon_arg | function call | 36.14 us | 9.45 us |
| probe.test_bracket | probe.colon_arg | [ ] test | 12.31 us | 2.62 us |
| probe.test_dbracket | probe.colon_arg | [[ ]] test | 5.02 us | 877 ns |
| probe.spawn_k500 | probe.spawn_k0 | +500 exported vars per spawn | 2.91 ms | -373.00 us |

### Issue families

| family | issue | cases | compared | median ratio | geomean | behind | leading | median rubash | median gnu |
|---|---|---|---|---|---|---|---|---|---|
| loop drivers | #3232 | 6 | 6 | 3.60x | 2.37x | 5 | 1 | 27.81 us | 6.58 us |
| acceptance probes | all | 39 | 39 | 2.87x | 2.50x | 34 | 4 | 35.69 us | 10.18 us |
| start-up (per launch) | start-up | 24 | 19 | 0.46x | 0.38x | 1 | 18 | 25.78 ms | 62.93 ms |

### Top hotspots by excess time per op (rubash - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | rubash | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | probe.spawn_k500 | 26.72 ms | 24.50 ms | 2.22 ms | 1.09x | 13% |
| 2 | probe.colon_file | 312.85 us | 143.05 us | 169.80 us | 2.19x | 7% |
| 3 | probe.echo | 119.48 us | 9.20 us | 110.28 us | 12.99x | 23% |
| 4 | probe.readonly_p | 118.27 us | 37.87 us | 80.40 us | 3.12x | 22% |
| 5 | probe.declare_i | 88.40 us | 21.84 us | 66.56 us | 4.05x | 191% |
| 6 | probe.echo_devnull | 100.39 us | 35.04 us | 65.36 us | 2.87x | 12% |
| 7 | probe.drv_user_repro | 80.70 us | 16.65 us | 64.05 us | 4.85x | 10% |
| 8 | probe.colon_devnull_var | 88.70 us | 31.99 us | 56.71 us | 2.77x | 9% |
| 9 | probe.colon_devnull | 78.74 us | 30.87 us | 47.87 us | 2.55x | 5% |
| 10 | probe.op_substr | 56.57 us | 9.91 us | 46.66 us | 5.71x | 4% |
| 11 | probe.colon_devnull_append | 77.21 us | 31.11 us | 46.10 us | 2.48x | 19% |
| 12 | probe.colon_stderr_devnull | 81.66 us | 37.16 us | 44.50 us | 2.20x | 52% |
| 13 | probe.func_call | 51.95 us | 17.01 us | 34.94 us | 3.05x | 32% |
| 14 | probe.drv_while_colon_test | 44.94 us | 13.24 us | 31.70 us | 3.39x | 12% |
| 15 | probe.op_replace | 38.70 us | 9.23 us | 29.47 us | 4.19x | 27% |
| 16 | probe.op_assign_default | 35.69 us | 6.70 us | 29.00 us | 5.33x | 10% |
| 17 | probe.op_nested | 39.05 us | 11.37 us | 27.68 us | 3.43x | 13% |
| 18 | probe.getopts_one | 38.82 us | 13.21 us | 25.61 us | 2.94x | 6% |
| 19 | probe.colon_dup | 41.79 us | 16.85 us | 24.94 us | 2.48x | 6% |
| 20 | probe.drv_while_test | 30.09 us | 6.46 us | 23.63 us | 4.66x | 15% |
| 21 | probe.op_trim | 32.92 us | 10.46 us | 22.46 us | 3.15x | 9% |
| 22 | probe.op_length | 29.71 us | 7.31 us | 22.40 us | 4.06x | 5% |
| 23 | probe.colon2 | 27.18 us | 6.83 us | 20.35 us | 3.98x | 70% |
| 24 | probe.drv_while_dbracket | 25.52 us | 6.69 us | 18.83 us | 3.81x | 7% |
| 25 | probe.shift_reset | 33.19 us | 14.61 us | 18.58 us | 2.27x | 2% |

### Top hotspots by ratio

| # | case | rubash | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | probe.echo | 119.48 us | 9.20 us | 12.99x | 23% |
| 2 | probe.op_substr | 56.57 us | 9.91 us | 5.71x | 4% |
| 3 | probe.op_assign_default | 35.69 us | 6.70 us | 5.33x | 10% |
| 4 | probe.drv_user_repro | 80.70 us | 16.65 us | 4.85x | 10% |
| 5 | probe.drv_while_test | 30.09 us | 6.46 us | 4.66x | 15% |
| 6 | probe.op_replace | 38.70 us | 9.23 us | 4.19x | 27% |
| 7 | probe.op_length | 29.71 us | 7.31 us | 4.06x | 5% |
| 8 | probe.declare_i | 88.40 us | 21.84 us | 4.05x | 191% |
| 9 | probe.colon2 | 27.18 us | 6.83 us | 3.98x | 70% |
| 10 | probe.drv_while_dbracket | 25.52 us | 6.69 us | 3.81x | 7% |
| 11 | probe.test_builtin | 22.98 us | 6.41 us | 3.59x | 76% |
| 12 | probe.op_nested | 39.05 us | 11.37 us | 3.43x | 13% |
| 13 | probe.drv_while_colon_test | 44.94 us | 13.24 us | 3.39x | 12% |
| 14 | probe.drv_while_arith | 14.28 us | 4.50 us | 3.17x | 4% |
| 15 | probe.op_trim | 32.92 us | 10.46 us | 3.15x | 9% |
| 16 | probe.readonly_p | 118.27 us | 37.87 us | 3.12x | 22% |
| 17 | probe.func_call | 51.95 us | 17.01 us | 3.05x | 32% |
| 18 | probe.getopts_one | 38.82 us | 13.21 us | 2.94x | 6% |
| 19 | probe.colon_var | 21.77 us | 7.45 us | 2.92x | 6% |
| 20 | probe.echo_devnull | 100.39 us | 35.04 us | 2.87x | 12% |
| 21 | probe.colon_devnull_var | 88.70 us | 31.99 us | 2.77x | 9% |
| 22 | probe.test_bracket | 28.11 us | 10.18 us | 2.76x | 10% |
| 23 | probe.arith_cmd | 11.71 us | 4.58 us | 2.56x | 23% |
| 24 | probe.colon_devnull | 78.74 us | 30.87 us | 2.55x | 5% |
| 25 | probe.colon_devnull_append | 77.21 us | 31.11 us | 2.48x | 19% |

### Where rubash leads

| case | rubash | gnu | ratio |
|---|---|---|---|
| probe.colon | 1.10 us | 6.95 us | 0.16x |
| probe.drv_for_arith | 1.19 us | 6.31 us | 0.19x |
| probe.op_default | 25.62 us | 31.87 us | 0.80x |
| probe.spawn_k0 | 23.80 ms | 24.87 ms | 0.96x |
| probe.spawn_k500 | 26.72 ms | 24.50 ms | 1.09x |
| probe.assign_var | 13.20 us | 8.39 us | 1.57x |
| probe.colon_arg | 15.81 us | 7.56 us | 2.09x |
| probe.colon_file | 312.85 us | 143.05 us | 2.19x |
| probe.colon_stderr_devnull | 81.66 us | 37.16 us | 2.20x |
| probe.true | 15.56 us | 7.00 us | 2.22x |

### Start-up (per launch)

| case | rubash | gnu | ratio |
|---|---|---|---|
| startup.biglib_source | 177.36 ms | 76.33 ms | 2.32x |
| startup.version_only | 21.64 ms | 32.24 ms | 0.67x |
| startup.lad_rc@2000 | 199.33 ms | 324.74 ms | 0.61x |
| startup.lad_env@100 | 29.33 ms | 51.89 ms | 0.57x |
| startup.lad_env@1000 | 42.52 ms | 78.01 ms | 0.55x |
| startup.script_noop | 25.78 ms | 49.98 ms | 0.52x |
| startup.posix_c | 22.35 ms | 46.08 ms | 0.48x |
| startup.empty_c | 25.72 ms | 54.96 ms | 0.47x |
| startup.true_c | 29.72 ms | 64.05 ms | 0.46x |
| startup.lad_env@10 | 24.08 ms | 51.94 ms | 0.46x |
| startup.script_small | 24.51 ms | 54.11 ms | 0.45x |
| startup.noprofile_login_c | 20.81 ms | 46.39 ms | 0.45x |
| startup.subshell_c | 23.74 ms | 59.79 ms | 0.40x |
| startup.assign_c | 23.40 ms | 62.93 ms | 0.37x |
| startup.norc_c | 27.26 ms | 75.61 ms | 0.36x |
| startup.lad_rc@200 | 42.80 ms | 205.35 ms | 0.21x |
| startup.interactive_c | 23.89 ms | 155.51 ms | 0.15x |
| startup.lad_rc@10 | 34.07 ms | 410.89 ms | 0.08x |
| startup.login_c | 25.94 ms | 536.13 ms | 0.05x |

### Unmeasurable (5)

status rubash/gnu: inapplicable/inapplicable x5

- startup.lad_pathhit@100 (inapplicable / inapplicable)
- startup.lad_pathhit@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@100 (inapplicable / inapplicable)
- startup.lad_pathmiss@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@5 (inapplicable / inapplicable)
