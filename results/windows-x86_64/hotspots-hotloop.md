# Issue hotspot report

- platform: windows-x86_64
- gnu (reference): `D:\Git\usr\bin\bash.exe` -- GNU bash, version 5.2.37(1)-release (x86_64-pc-msys) (sha256 fc362aae1f21...)
- rubash: `D:\orca-targets\o5-shellbench\release\rubash.exe` -- build: acc2eab74 (release) (sha256 73d22e846ebd...)
- metric: auto-min (per-op; ratio = subject / gnu)
- machine at run start: {"builders": {"cargo": 2, "rustc": 1}, "cpu_busy_pct": 46.6}; {"builders": {"cargo": 2, "rustc": 1}, "cpu_busy_pct": 46.6}

## rubash vs gnu

### Acceptance bars (issue probes)

Bars are the issues' Linux slope numbers; on windows-x86_64 read the same-platform gnu column and the ratio, not pass/fail against the absolute bar (DESIGN 7.1).

| probe | issue | kind | rubash | bar | gnu | ratio | bar met |
|---|---|---|---|---|---|---|---|
| probe.assign_var | rubash#4324 | absolute | - | <= 4.00 us | - | - | n/m |
| probe.colon_devnull | rubash#4325 | absolute | - | <= 8.00 us | - | - | n/m |
| probe.op_assign_default | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_default | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_length | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_nested | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_replace | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_substr | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |
| probe.op_trim | rubash#4324 | marginal over probe.assign_var | - | <= 1.00 us | - | - | n/m |

### Marginal costs

| probe | over | what | rubash | gnu |
|---|---|---|---|---|

### Issue families

| family | issue | cases | compared | median ratio | geomean | behind | leading | median rubash | median gnu |
|---|---|---|---|---|---|---|---|---|---|
| exp: x=${...} matrix | #4324 | 222 | 221 | 2.63x | 2.42x | 200 | 19 | 22.20 us | 7.88 us |
| expw: echo ${...} >/dev/null matrix | #4325/#4324 | 208 | 208 | 3.13x | 2.49x | 174 | 33 | 110.15 us | 33.56 us |
| redirect forms | #4325 | 57 | 56 | 2.55x | 1.38x | 43 | 12 | 88.76 us | 34.64 us |
| test / [ / [[ | #3232 | 11 | 11 | 2.12x | 2.31x | 11 | 0 | 24.64 us | 11.41 us |
| test int, literal operand (error path) | #3232 | 30 | 30 | 10.62x | 11.66x | 30 | 0 | 150.50 us | 13.90 us |
| if / && / || / ! | #3232 | 10 | 10 | 4.45x | 3.57x | 9 | 1 | 55.07 us | 12.32 us |
| control flow | #3232 | 77 | 75 | 3.37x | 3.35x | 75 | 0 | 57.55 us | 16.97 us |
| readonly / shift / getopts | #3232 | 16 | 16 | 2.56x | 2.54x | 16 | 0 | 60.23 us | 21.20 us |
| declare / typeset / eval / let | #3232 | 65 | 65 | 3.18x | 3.26x | 65 | 0 | 47.25 us | 12.35 us |
| mapfile / readarray | #3232 | 15 | 15 | 0.07x | 0.15x | 3 | 12 | 1.40 ms | 19.17 ms |
| function calls | #4324 | 13 | 13 | 3.79x | 3.56x | 13 | 0 | 69.58 us | 17.78 us |
| loop drivers | #3232 | 3 | 3 | 4.58x | 5.61x | 3 | 0 | 48.14 us | 12.14 us |

### Top hotspots by excess time per op (rubash - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | rubash | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | hotloop.readarray_n2 | 56.64 ms | 19.02 ms | 37.62 ms | 2.98x | 14% |
| 2 | hotloop.mapfile_c | 50.50 ms | 18.25 ms | 32.24 ms | 2.77x | 4% |
| 3 | misc2_redir_procsub_read | 49.16 ms | 18.71 ms | 30.45 ms | 2.63x | 9% |
| 4 | hotloop.mapfile_n1 | 50.70 ms | 20.37 ms | 30.34 ms | 2.49x | 11% |
| 5 | misc2_redir_procsub_printf | 54.32 ms | 45.44 ms | 8.89 ms | 1.20x | 2% |
| 6 | misc2_redir_procsub_cat | 50.21 ms | 44.79 ms | 5.42 ms | 1.12x | 4% |
| 7 | hotloop.declare_flag_pdump | 2.15 ms | 240.51 us | 1.91 ms | 8.95x | 2% |
| 8 | hotloop.t_int_lt_i_0_19 | 939.36 us | 28.18 us | 911.18 us | 33.33x | 94% |
| 9 | hotloop.ctrl_ctl_forin_arr64 | 1.05 ms | 403.78 us | 648.53 us | 2.61x | 8% |
| 10 | hotloop.ctrl_ctl_select_3 | 600.15 us | 64.46 us | 535.69 us | 9.31x | 10% |
| 11 | hotloop.ctrl_ctl_select_1 | 435.33 us | 57.58 us | 377.75 us | 7.56x | 13% |
| 12 | hotloop.t_int_ge_i_0_37 | 395.89 us | 22.41 us | 373.47 us | 17.66x | 166% |
| 13 | misc2_redir_err_trunc | 405.07 us | 66.29 us | 338.78 us | 6.11x | 17% |
| 14 | hotloop.redir_325_787 | 370.64 us | 48.87 us | 321.77 us | 7.58x | 0% |
| 15 | misc2_redir_stderr_null | 349.89 us | 33.82 us | 316.06 us | 10.34x | 6% |
| 16 | hotloop.t_int_ne_m1_i_12 | 321.37 us | 13.07 us | 308.30 us | 24.59x | 95% |
| 17 | misc2_redir_err_app | 388.61 us | 98.17 us | 290.44 us | 3.96x | 17% |
| 18 | hotloop.t_int_gt_m1_i_30 | 291.54 us | 15.55 us | 275.99 us | 18.75x | 46% |
| 19 | hotloop.ctrl_ctl_tri_nest | 432.51 us | 165.05 us | 267.47 us | 2.62x | 11% |
| 20 | misc2_redir_dynfd_dup | 261.77 us | 27.96 us | 233.81 us | 9.36x | 16% |
| 21 | hotloop.t_int_ne_5_i_10 | 227.72 us | 15.33 us | 212.39 us | 14.85x | 313% |
| 22 | hotloop.t_int_le_i_i_23 | 224.61 us | 13.48 us | 211.13 us | 16.66x | 82% |
| 23 | hotloop.redir_789_785 | 232.41 us | 22.86 us | 209.54 us | 10.16x | 12% |
| 24 | hotloop.t_int_gt_i_0_31 | 206.70 us | 19.68 us | 187.03 us | 10.51x | 12% |
| 25 | hotloop.t_int_ge_i_5_33 | 197.34 us | 12.55 us | 184.79 us | 15.73x | 8% |

### Top hotspots by ratio

| # | case | rubash | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | hotloop.t_int_lt_i_0_19 | 939.36 us | 28.18 us | 33.33x | 94% |
| 2 | hotloop.t_int_ne_m1_i_12 | 321.37 us | 13.07 us | 24.59x | 95% |
| 3 | hotloop.exp_word_trim_pre1_325 | 43.98 us | 2.33 us | 18.90x | 47% |
| 4 | hotloop.t_int_gt_m1_i_30 | 291.54 us | 15.55 us | 18.75x | 46% |
| 5 | hotloop.t_int_ge_i_0_37 | 395.89 us | 22.41 us | 17.66x | 166% |
| 6 | hotloop.t_int_le_i_i_23 | 224.61 us | 13.48 us | 16.66x | 82% |
| 7 | hotloop.t_int_ge_i_5_33 | 197.34 us | 12.55 us | 15.73x | 8% |
| 8 | hotloop.t_int_ne_5_i_10 | 227.72 us | 15.33 us | 14.85x | 313% |
| 9 | hotloop.t_int_gt_i_i_29 | 183.88 us | 12.74 us | 14.43x | 56% |
| 10 | hotloop.t_int_ge_i_i_35 | 173.32 us | 13.46 us | 12.88x | 9% |
| 11 | hotloop.exp_empty_trim_suf2_227 | 20.34 us | 1.59 us | 12.81x | 80% |
| 12 | hotloop.t_int_gt_i_5_27 | 178.40 us | 13.98 us | 12.76x | 6% |
| 13 | hotloop.t_int_ge_5_i_34 | 180.88 us | 14.22 us | 12.72x | 10% |
| 14 | hotloop.t_int_le_m1_i_24 | 160.54 us | 13.36 us | 12.02x | 4% |
| 15 | hotloop.t_int_le_5_i_22 | 158.35 us | 14.35 us | 11.04x | 3% |
| 16 | hotloop.t_int_ne_i_i_11 | 152.82 us | 14.08 us | 10.85x | 1% |
| 17 | hotloop.t_int_ne_i_0_13 | 148.17 us | 13.79 us | 10.74x | 1% |
| 18 | hotloop.t_int_gt_i_0_31 | 206.70 us | 19.68 us | 10.51x | 12% |
| 19 | hotloop.t_int_le_i_5_21 | 143.69 us | 13.77 us | 10.43x | 9% |
| 20 | hotloop.t_int_eq_i_i_5 | 145.44 us | 13.99 us | 10.40x | 1% |
| 21 | hotloop.t_int_eq_i_0_7 | 125.57 us | 12.10 us | 10.38x | 4% |
| 22 | hotloop.t_int_ne_i_5_9 | 145.75 us | 14.07 us | 10.36x | 2% |
| 23 | misc2_redir_stderr_null | 349.89 us | 33.82 us | 10.34x | 6% |
| 24 | hotloop.t_int_eq_5_i_4 | 142.63 us | 13.99 us | 10.20x | 4% |
| 25 | hotloop.redir_789_785 | 232.41 us | 22.86 us | 10.16x | 12% |

### Where rubash leads

| case | rubash | gnu | ratio |
|---|---|---|---|
| misc2_redir_herestring_var | 233.27 us | 27.40 ms | 0.01x |
| misc2_redir_close_stdin | 223.70 us | 24.50 ms | 0.01x |
| misc2_redir_herestring_cat | 388.62 us | 27.94 ms | 0.01x |
| misc2_redir_devnull_rw | 392.25 us | 24.47 ms | 0.02x |
| hotloop.redir_herestring_792 | 388.49 us | 22.48 ms | 0.02x |
| misc2_redir_heredoc_cat | 744.64 us | 26.86 ms | 0.03x |
| misc2_redir_heredoc_cat5 | 727.80 us | 22.16 ms | 0.03x |
| hotloop.mapfile_d_x | 978.01 us | 18.95 ms | 0.05x |
| hotloop.mapfile_d_empty | 1.34 ms | 20.86 ms | 0.06x |
| hotloop.mapfile_O1 | 1.32 ms | 20.38 ms | 0.06x |

### Unmeasurable (4)

status rubash/gnu: ok/timeout x3, ok/verify-failed x1

- hotloop.ctrl_ctl_group_sub (ok / timeout)
- hotloop.ctrl_ctl_group_sub_var (ok / timeout)
- hotloop.exp_word_3963_625 (ok / timeout)
- misc2_redir_procsub_colon (ok / verify-failed)
