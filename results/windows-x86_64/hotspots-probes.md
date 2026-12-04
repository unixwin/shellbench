# Issue hotspot report

- platform: windows-x86_64
- gnu (reference): `D:\Git\usr\bin\bash.exe` -- GNU bash, version 5.2.37(1)-release (x86_64-pc-msys) (sha256 fc362aae1f21...)
- niu: `D:\orca-targets\o5-shellbench\release\niu.exe` -- rubash   git acc2eab74990 (sha256 33b78bf28c47...)
- rubash: `D:\orca-targets\o5-shellbench\release\rubash.exe` -- build: acc2eab74 (release) (sha256 73d22e846ebd...)
- metric: auto-min (per-op; ratio = subject / gnu)
- machine at run start: {"builders": {"cargo": 18, "link": 1, "rustc": 13}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 25, "cl": 1, "link": 3, "rustc": 6}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 18, "link": 1, "rustc": 13}, "cpu_busy_pct": 100.0}; {"builders": {"cargo": 25, "cl": 1, "link": 3, "rustc": 6}, "cpu_busy_pct": 100.0}

## niu vs gnu

### Acceptance bars (issue probes)

Bars are the issues' Linux slope numbers; on windows-x86_64 read the same-platform gnu column and the ratio, not pass/fail against the absolute bar (DESIGN 7.1).

| probe | issue | kind | niu | bar | gnu | ratio | bar met |
|---|---|---|---|---|---|---|---|
| probe.assign_var | rubash#4324 | absolute | 10.22 us | <= 4.00 us | 6.77 us | 1.51x | no |
| probe.colon_devnull | rubash#4325 | absolute | 74.56 us | <= 8.00 us | 30.21 us | 2.47x | no |
| probe.op_assign_default | rubash#4324 | marginal over probe.assign_var | 20.32 us | <= 1.00 us | 522 ns | 38.90x | no |
| probe.op_default | rubash#4324 | marginal over probe.assign_var | 10.95 us | <= 1.00 us | 263 ns | 41.56x | no |
| probe.op_length | rubash#4324 | marginal over probe.assign_var | 18.26 us | <= 1.00 us | 443 ns | 41.23x | no |
| probe.op_nested | rubash#4324 | marginal over probe.assign_var | 27.55 us | <= 1.00 us | 3.88 us | 7.11x | no |
| probe.op_replace | rubash#4324 | marginal over probe.assign_var | 27.34 us | <= 1.00 us | 3.28 us | 8.33x | no |
| probe.op_substr | rubash#4324 | marginal over probe.assign_var | 41.55 us | <= 1.00 us | 3.51 us | 11.82x | no |
| probe.op_trim | rubash#4324 | marginal over probe.assign_var | 21.59 us | <= 1.00 us | 2.52 us | 8.58x | no |

### Marginal costs

| probe | over | what | niu | gnu |
|---|---|---|---|---|
| probe.colon2 | probe.colon_arg | one more dispatched ':' | 10.92 us | 2.24 us |
| probe.true | probe.colon_arg | 'true' vs ': x' | 509 ns | 845 ns |
| probe.colon_devnull | probe.colon_arg | redirect >/dev/null on ':' | 59.65 us | 23.93 us |
| probe.colon_devnull_var | probe.colon_var | redirect on ': $v' | 67.38 us | 24.80 us |
| probe.echo_devnull | probe.echo | redirect >/dev/null on echo | 10.80 us | 23.65 us |
| probe.colon_dup | probe.colon_arg | dup-only redirect 2>&1 | 26.38 us | 12.06 us |
| probe.colon_file | probe.colon_arg | real-file truncate redirect | 286.81 us | 138.04 us |
| probe.colon_var | probe.colon_arg | one $v argument vs literal | 2.32 us | 881 ns |
| probe.assign_lit | probe.colon_arg | assignment word vs ': x' | -4.85 us | -1.22 us |
| probe.assign_var | probe.assign_lit | one $v reference | 156 ns | 1.71 us |
| probe.func_call | probe.colon_arg | function call | 33.13 us | 7.10 us |
| probe.test_bracket | probe.colon_arg | [ ] test | 13.27 us | 5.21 us |
| probe.test_dbracket | probe.colon_arg | [[ ]] test | -215 ns | 3.42 us |
| probe.spawn_k500 | probe.spawn_k0 | +500 exported vars per spawn | -460.75 us | 1.99 ms |

### Issue families

| family | issue | cases | compared | median ratio | geomean | behind | leading | median niu | median gnu |
|---|---|---|---|---|---|---|---|---|---|
| loop drivers | #3232 | 6 | 6 | 2.88x | 1.76x | 5 | 1 | 24.48 us | 8.21 us |
| acceptance probes | all | 39 | 39 | 2.65x | 2.28x | 34 | 5 | 32.50 us | 10.05 us |
| start-up (per launch) | start-up | 24 | 19 | 0.66x | 0.53x | 1 | 18 | 35.24 ms | 49.75 ms |

### Top hotspots by excess time per op (niu - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | niu | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | probe.colon_file | 301.72 us | 144.32 us | 157.40 us | 2.09x | 7% |
| 2 | probe.readonly_p | 120.06 us | 34.55 us | 85.51 us | 3.47x | 22% |
| 3 | probe.echo | 87.13 us | 8.73 us | 78.41 us | 9.98x | 15% |
| 4 | probe.declare_i | 82.46 us | 11.79 us | 70.67 us | 6.99x | 191% |
| 5 | probe.echo_devnull | 97.93 us | 32.38 us | 65.56 us | 3.02x | 12% |
| 6 | probe.drv_user_repro | 77.57 us | 17.14 us | 60.42 us | 4.52x | 5% |
| 7 | probe.colon_devnull_var | 84.61 us | 31.96 us | 52.65 us | 2.65x | 9% |
| 8 | probe.colon_devnull_append | 75.29 us | 28.99 us | 46.30 us | 2.60x | 19% |
| 9 | probe.colon_devnull | 74.56 us | 30.21 us | 44.36 us | 2.47x | 5% |
| 10 | probe.op_substr | 51.77 us | 10.28 us | 41.49 us | 5.04x | 6% |
| 11 | probe.colon_stderr_devnull | 67.89 us | 27.78 us | 40.11 us | 2.44x | 52% |
| 12 | probe.func_call | 48.05 us | 13.37 us | 34.67 us | 3.59x | 32% |
| 13 | probe.op_replace | 37.56 us | 10.05 us | 27.51 us | 3.74x | 6% |
| 14 | probe.op_nested | 37.77 us | 10.64 us | 27.13 us | 3.55x | 13% |
| 15 | probe.drv_while_colon_test | 39.98 us | 13.05 us | 26.94 us | 3.06x | 10% |
| 16 | probe.op_assign_default | 30.54 us | 7.29 us | 23.25 us | 4.19x | 8% |
| 17 | probe.colon_dup | 41.30 us | 18.34 us | 22.96 us | 2.25x | 4% |
| 18 | probe.op_trim | 31.81 us | 9.28 us | 22.53 us | 3.43x | 9% |
| 19 | probe.op_length | 28.48 us | 7.21 us | 21.27 us | 3.95x | 11% |
| 20 | probe.getopts_one | 34.70 us | 13.66 us | 21.04 us | 2.54x | 5% |
| 21 | probe.test_builtin | 30.45 us | 9.47 us | 20.98 us | 3.22x | 76% |
| 22 | probe.colon2 | 25.83 us | 8.51 us | 17.32 us | 3.03x | 70% |
| 23 | probe.shift_reset | 32.50 us | 15.25 us | 17.24 us | 2.13x | 4% |
| 24 | probe.test_bracket | 28.19 us | 11.48 us | 16.70 us | 2.45x | 17% |
| 25 | probe.drv_while_dbracket | 22.93 us | 6.63 us | 16.31 us | 3.46x | 5% |

### Top hotspots by ratio

| # | case | niu | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | probe.echo | 87.13 us | 8.73 us | 9.98x | 15% |
| 2 | probe.declare_i | 82.46 us | 11.79 us | 6.99x | 191% |
| 3 | probe.op_substr | 51.77 us | 10.28 us | 5.04x | 6% |
| 4 | probe.drv_user_repro | 77.57 us | 17.14 us | 4.52x | 5% |
| 5 | probe.op_assign_default | 30.54 us | 7.29 us | 4.19x | 8% |
| 6 | probe.op_length | 28.48 us | 7.21 us | 3.95x | 11% |
| 7 | probe.op_replace | 37.56 us | 10.05 us | 3.74x | 6% |
| 8 | probe.func_call | 48.05 us | 13.37 us | 3.59x | 32% |
| 9 | probe.op_nested | 37.77 us | 10.64 us | 3.55x | 13% |
| 10 | probe.readonly_p | 120.06 us | 34.55 us | 3.47x | 22% |
| 11 | probe.drv_while_dbracket | 22.93 us | 6.63 us | 3.46x | 5% |
| 12 | probe.op_trim | 31.81 us | 9.28 us | 3.43x | 9% |
| 13 | probe.test_builtin | 30.45 us | 9.47 us | 3.22x | 76% |
| 14 | probe.drv_while_colon_test | 39.98 us | 13.05 us | 3.06x | 10% |
| 15 | probe.colon2 | 25.83 us | 8.51 us | 3.03x | 70% |
| 16 | probe.echo_devnull | 97.93 us | 32.38 us | 3.02x | 12% |
| 17 | probe.op_default | 21.17 us | 7.03 us | 3.01x | 202% |
| 18 | probe.drv_while_arith | 12.70 us | 4.72 us | 2.69x | 5% |
| 19 | probe.drv_while_test | 26.03 us | 9.80 us | 2.66x | 27% |
| 20 | probe.colon_devnull_var | 84.61 us | 31.96 us | 2.65x | 9% |
| 21 | probe.colon_devnull_append | 75.29 us | 28.99 us | 2.60x | 19% |
| 22 | probe.getopts_one | 34.70 us | 13.66 us | 2.54x | 5% |
| 23 | probe.colon_devnull | 74.56 us | 30.21 us | 2.47x | 5% |
| 24 | probe.test_bracket | 28.19 us | 11.48 us | 2.45x | 17% |
| 25 | probe.colon_stderr_devnull | 67.89 us | 27.78 us | 2.44x | 52% |

### Where niu leads

| case | niu | gnu | ratio |
|---|---|---|---|
| probe.drv_for_arith | 519 ns | 6.08 us | 0.09x |
| probe.colon | 862 ns | 6.56 us | 0.13x |
| probe.arith_cmd | 6.36 us | 8.55 us | 0.74x |
| probe.spawn_k500 | 19.73 ms | 24.30 ms | 0.81x |
| probe.spawn_k0 | 20.19 ms | 22.31 ms | 0.91x |
| probe.assign_var | 10.22 us | 6.77 us | 1.51x |
| probe.test_dbracket | 14.70 us | 9.69 us | 1.52x |
| probe.assign_lit | 10.06 us | 5.06 us | 1.99x |
| probe.colon_file | 301.72 us | 144.32 us | 2.09x |
| probe.shift_reset | 32.50 us | 15.25 us | 2.13x |

### Start-up (per launch)

| case | niu | gnu | ratio |
|---|---|---|---|
| startup.biglib_source | 162.40 ms | 69.01 ms | 2.35x |
| startup.script_noop | 43.16 ms | 47.34 ms | 0.91x |
| startup.script_small | 40.66 ms | 48.39 ms | 0.84x |
| startup.version_only | 21.75 ms | 25.96 ms | 0.84x |
| startup.lad_env@1000 | 45.91 ms | 59.71 ms | 0.77x |
| startup.noprofile_login_c | 29.60 ms | 38.96 ms | 0.76x |
| startup.true_c | 35.24 ms | 46.89 ms | 0.75x |
| startup.assign_c | 31.46 ms | 43.01 ms | 0.73x |
| startup.posix_c | 25.54 ms | 38.26 ms | 0.67x |
| startup.lad_env@10 | 28.40 ms | 43.31 ms | 0.66x |
| startup.lad_env@100 | 30.43 ms | 49.49 ms | 0.61x |
| startup.norc_c | 31.27 ms | 51.19 ms | 0.61x |
| startup.empty_c | 29.68 ms | 49.75 ms | 0.60x |
| startup.subshell_c | 28.23 ms | 50.01 ms | 0.56x |
| startup.lad_rc@2000 | 62.49 ms | 233.87 ms | 0.27x |
| startup.interactive_c | 36.75 ms | 139.51 ms | 0.26x |
| startup.lad_rc@10 | 47.49 ms | 216.77 ms | 0.22x |
| startup.lad_rc@200 | 39.67 ms | 186.17 ms | 0.21x |
| startup.login_c | 35.81 ms | 488.92 ms | 0.07x |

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
| probe.assign_var | rubash#4324 | absolute | 12.55 us | <= 4.00 us | 6.77 us | 1.86x | no |
| probe.colon_devnull | rubash#4325 | absolute | 75.30 us | <= 8.00 us | 30.21 us | 2.49x | no |
| probe.op_assign_default | rubash#4324 | marginal over probe.assign_var | 19.86 us | <= 1.00 us | 522 ns | 38.02x | no |
| probe.op_default | rubash#4324 | marginal over probe.assign_var | 9.78 us | <= 1.00 us | 263 ns | 37.11x | no |
| probe.op_length | rubash#4324 | marginal over probe.assign_var | 16.34 us | <= 1.00 us | 443 ns | 36.89x | no |
| probe.op_nested | rubash#4324 | marginal over probe.assign_var | 26.16 us | <= 1.00 us | 3.88 us | 6.75x | no |
| probe.op_replace | rubash#4324 | marginal over probe.assign_var | 23.91 us | <= 1.00 us | 3.28 us | 7.28x | no |
| probe.op_substr | rubash#4324 | marginal over probe.assign_var | 42.83 us | <= 1.00 us | 3.51 us | 12.19x | no |
| probe.op_trim | rubash#4324 | marginal over probe.assign_var | 20.36 us | <= 1.00 us | 2.52 us | 8.09x | no |

### Marginal costs

| probe | over | what | rubash | gnu |
|---|---|---|---|---|
| probe.colon2 | probe.colon_arg | one more dispatched ':' | 7.12 us | 2.24 us |
| probe.true | probe.colon_arg | 'true' vs ': x' | -2.37 us | 845 ns |
| probe.colon_devnull | probe.colon_arg | redirect >/dev/null on ':' | 57.70 us | 23.93 us |
| probe.colon_devnull_var | probe.colon_var | redirect on ': $v' | 67.85 us | 24.80 us |
| probe.echo_devnull | probe.echo | redirect >/dev/null on echo | 3.09 us | 23.65 us |
| probe.colon_dup | probe.colon_arg | dup-only redirect 2>&1 | 22.83 us | 12.06 us |
| probe.colon_file | probe.colon_arg | real-file truncate redirect | 273.07 us | 138.04 us |
| probe.colon_var | probe.colon_arg | one $v argument vs literal | 3.55 us | 881 ns |
| probe.assign_lit | probe.colon_arg | assignment word vs ': x' | -8.87 us | -1.22 us |
| probe.assign_var | probe.assign_lit | one $v reference | 3.83 us | 1.71 us |
| probe.func_call | probe.colon_arg | function call | 31.34 us | 7.10 us |
| probe.test_bracket | probe.colon_arg | [ ] test | 13.04 us | 5.21 us |
| probe.test_dbracket | probe.colon_arg | [[ ]] test | -299 ns | 3.42 us |
| probe.spawn_k500 | probe.spawn_k0 | +500 exported vars per spawn | 4.61 ms | 1.99 ms |

### Issue families

| family | issue | cases | compared | median ratio | geomean | behind | leading | median rubash | median gnu |
|---|---|---|---|---|---|---|---|---|---|
| loop drivers | #3232 | 6 | 6 | 3.00x | 2.03x | 5 | 1 | 24.59 us | 8.21 us |
| acceptance probes | all | 39 | 39 | 2.90x | 2.45x | 35 | 4 | 32.96 us | 10.05 us |
| start-up (per launch) | start-up | 24 | 19 | 0.48x | 0.41x | 1 | 18 | 23.58 ms | 49.75 ms |

### Top hotspots by excess time per op (rubash - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | rubash | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | probe.colon_file | 290.67 us | 144.32 us | 146.35 us | 2.01x | 7% |
| 2 | probe.echo | 97.77 us | 8.73 us | 89.04 us | 11.20x | 23% |
| 3 | probe.readonly_p | 114.49 us | 34.55 us | 79.93 us | 3.31x | 22% |
| 4 | probe.declare_i | 87.68 us | 11.79 us | 75.89 us | 7.44x | 191% |
| 5 | probe.echo_devnull | 100.86 us | 32.38 us | 68.49 us | 3.12x | 12% |
| 6 | probe.colon_devnull_var | 89.00 us | 31.96 us | 57.04 us | 2.78x | 9% |
| 7 | probe.drv_user_repro | 72.69 us | 17.14 us | 55.54 us | 4.24x | 10% |
| 8 | probe.colon_stderr_devnull | 81.44 us | 27.78 us | 53.66 us | 2.93x | 52% |
| 9 | probe.colon_devnull_append | 75.35 us | 28.99 us | 46.36 us | 2.60x | 19% |
| 10 | probe.op_substr | 55.38 us | 10.28 us | 45.10 us | 5.39x | 4% |
| 11 | probe.colon_devnull | 75.30 us | 30.21 us | 45.09 us | 2.49x | 5% |
| 12 | probe.func_call | 48.93 us | 13.37 us | 35.56 us | 3.66x | 32% |
| 13 | probe.op_nested | 38.71 us | 10.64 us | 28.07 us | 3.64x | 13% |
| 14 | probe.drv_while_colon_test | 39.71 us | 13.05 us | 26.66 us | 3.04x | 12% |
| 15 | probe.op_replace | 36.46 us | 10.05 us | 26.41 us | 3.63x | 27% |
| 16 | probe.op_assign_default | 32.42 us | 7.29 us | 25.13 us | 4.45x | 10% |
| 17 | probe.op_trim | 32.91 us | 9.28 us | 23.63 us | 3.55x | 9% |
| 18 | probe.getopts_one | 36.92 us | 13.66 us | 23.26 us | 2.70x | 6% |
| 19 | probe.colon_dup | 40.43 us | 18.34 us | 22.09 us | 2.21x | 6% |
| 20 | probe.op_length | 28.89 us | 7.21 us | 21.68 us | 4.01x | 5% |
| 21 | probe.test_builtin | 29.87 us | 9.47 us | 20.40 us | 3.15x | 76% |
| 22 | probe.test_bracket | 30.63 us | 11.48 us | 19.15 us | 2.67x | 10% |
| 23 | probe.shift_reset | 32.96 us | 15.25 us | 17.70 us | 2.16x | 2% |
| 24 | probe.drv_while_dbracket | 23.63 us | 6.63 us | 17.00 us | 3.57x | 7% |
| 25 | probe.colon2 | 24.71 us | 8.51 us | 16.20 us | 2.90x | 70% |

### Top hotspots by ratio

| # | case | rubash | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | probe.echo | 97.77 us | 8.73 us | 11.20x | 23% |
| 2 | probe.declare_i | 87.68 us | 11.79 us | 7.44x | 191% |
| 3 | probe.op_substr | 55.38 us | 10.28 us | 5.39x | 4% |
| 4 | probe.op_assign_default | 32.42 us | 7.29 us | 4.45x | 10% |
| 5 | probe.drv_user_repro | 72.69 us | 17.14 us | 4.24x | 10% |
| 6 | probe.op_length | 28.89 us | 7.21 us | 4.01x | 5% |
| 7 | probe.func_call | 48.93 us | 13.37 us | 3.66x | 32% |
| 8 | probe.op_nested | 38.71 us | 10.64 us | 3.64x | 13% |
| 9 | probe.op_replace | 36.46 us | 10.05 us | 3.63x | 27% |
| 10 | probe.drv_while_dbracket | 23.63 us | 6.63 us | 3.57x | 7% |
| 11 | probe.op_trim | 32.91 us | 9.28 us | 3.55x | 9% |
| 12 | probe.readonly_p | 114.49 us | 34.55 us | 3.31x | 22% |
| 13 | probe.op_default | 22.33 us | 7.03 us | 3.18x | 202% |
| 14 | probe.test_builtin | 29.87 us | 9.47 us | 3.15x | 76% |
| 15 | probe.echo_devnull | 100.86 us | 32.38 us | 3.12x | 12% |
| 16 | probe.drv_while_colon_test | 39.71 us | 13.05 us | 3.04x | 12% |
| 17 | probe.colon_var | 21.14 us | 7.16 us | 2.95x | 6% |
| 18 | probe.drv_while_arith | 13.92 us | 4.72 us | 2.95x | 4% |
| 19 | probe.colon_stderr_devnull | 81.44 us | 27.78 us | 2.93x | 52% |
| 20 | probe.colon2 | 24.71 us | 8.51 us | 2.90x | 70% |
| 21 | probe.colon_arg | 17.60 us | 6.28 us | 2.80x | 66% |
| 22 | probe.colon_devnull_var | 89.00 us | 31.96 us | 2.78x | 9% |
| 23 | probe.getopts_one | 36.92 us | 13.66 us | 2.70x | 6% |
| 24 | probe.test_bracket | 30.63 us | 11.48 us | 2.67x | 10% |
| 25 | probe.drv_while_test | 25.55 us | 9.80 us | 2.61x | 15% |

### Where rubash leads

| case | rubash | gnu | ratio |
|---|---|---|---|
| probe.colon | 1.04 us | 6.56 us | 0.16x |
| probe.drv_for_arith | 1.21 us | 6.08 us | 0.20x |
| probe.spawn_k0 | 18.74 ms | 22.31 ms | 0.84x |
| probe.spawn_k500 | 23.35 ms | 24.30 ms | 0.96x |
| probe.arith_cmd | 10.09 us | 8.55 us | 1.18x |
| probe.assign_lit | 8.72 us | 5.06 us | 1.72x |
| probe.test_dbracket | 17.30 us | 9.69 us | 1.78x |
| probe.assign_var | 12.55 us | 6.77 us | 1.86x |
| probe.colon_file | 290.67 us | 144.32 us | 2.01x |
| probe.true | 15.23 us | 7.12 us | 2.14x |

### Start-up (per launch)

| case | rubash | gnu | ratio |
|---|---|---|---|
| startup.biglib_source | 154.62 ms | 69.01 ms | 2.24x |
| startup.lad_rc@2000 | 183.46 ms | 233.87 ms | 0.78x |
| startup.version_only | 17.11 ms | 25.96 ms | 0.66x |
| startup.true_c | 25.81 ms | 46.89 ms | 0.55x |
| startup.lad_env@1000 | 31.54 ms | 59.71 ms | 0.53x |
| startup.lad_env@100 | 26.11 ms | 49.49 ms | 0.53x |
| startup.script_noop | 24.12 ms | 47.34 ms | 0.51x |
| startup.assign_c | 21.61 ms | 43.01 ms | 0.50x |
| startup.script_small | 23.96 ms | 48.39 ms | 0.50x |
| startup.posix_c | 18.44 ms | 38.26 ms | 0.48x |
| startup.empty_c | 23.58 ms | 49.75 ms | 0.47x |
| startup.noprofile_login_c | 18.41 ms | 38.96 ms | 0.47x |
| startup.lad_env@10 | 20.44 ms | 43.31 ms | 0.47x |
| startup.norc_c | 22.44 ms | 51.19 ms | 0.44x |
| startup.subshell_c | 18.37 ms | 50.01 ms | 0.37x |
| startup.lad_rc@200 | 38.61 ms | 186.17 ms | 0.21x |
| startup.interactive_c | 21.41 ms | 139.51 ms | 0.15x |
| startup.lad_rc@10 | 29.61 ms | 216.77 ms | 0.14x |
| startup.login_c | 22.18 ms | 488.92 ms | 0.05x |

### Unmeasurable (5)

status rubash/gnu: inapplicable/inapplicable x5

- startup.lad_pathhit@100 (inapplicable / inapplicable)
- startup.lad_pathhit@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@100 (inapplicable / inapplicable)
- startup.lad_pathmiss@25 (inapplicable / inapplicable)
- startup.lad_pathmiss@5 (inapplicable / inapplicable)
