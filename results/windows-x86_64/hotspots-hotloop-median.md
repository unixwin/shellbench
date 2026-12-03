# Issue hotspot report

- platform: windows-x86_64
- gnu (reference): `D:\Git\usr\bin\bash.exe` -- GNU bash, version 5.2.37(1)-release (x86_64-pc-msys) (sha256 fc362aae1f21...)
- rubash: `D:\orca-targets\o5-shellbench\release\rubash.exe` -- build: acc2eab74 (release) (sha256 73d22e846ebd...)
- metric: auto (per-op; ratio = subject / gnu)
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
| exp: x=${...} matrix | #4324 | 222 | 221 | 2.64x | 2.35x | 195 | 23 | 22.52 us | 8.19 us |
| expw: echo ${...} >/dev/null matrix | #4325/#4324 | 208 | 208 | 3.12x | 2.47x | 173 | 34 | 114.13 us | 34.70 us |
| redirect forms | #4325 | 57 | 56 | 2.48x | 1.33x | 44 | 12 | 93.74 us | 35.49 us |
| test / [ / [[ | #3232 | 11 | 11 | 2.20x | 2.31x | 10 | 0 | 27.17 us | 10.88 us |
| test int, literal operand (error path) | #3232 | 30 | 30 | 11.09x | 16.18x | 30 | 0 | 159.98 us | 13.78 us |
| if / && / || / ! | #3232 | 10 | 10 | 4.34x | 4.60x | 9 | 1 | 54.74 us | 11.15 us |
| control flow | #3232 | 77 | 75 | 3.59x | 3.49x | 75 | 0 | 59.10 us | 17.91 us |
| readonly / shift / getopts | #3232 | 16 | 16 | 2.47x | 2.42x | 16 | 0 | 61.18 us | 24.47 us |
| declare / typeset / eval / let | #3232 | 65 | 65 | 3.24x | 3.37x | 65 | 0 | 47.88 us | 11.75 us |
| mapfile / readarray | #3232 | 15 | 15 | 0.07x | 0.15x | 3 | 12 | 1.38 ms | 20.16 ms |
| function calls | #4324 | 13 | 13 | 3.54x | 3.30x | 13 | 0 | 66.22 us | 18.44 us |
| loop drivers | #3232 | 3 | 3 | 5.32x | 6.51x | 3 | 0 | 49.03 us | 9.22 us |

### Top hotspots by excess time per op (rubash - gnu)

noise = worse side's (median-min)/min of the timed arm's reps; above ~25% the median-based figure is inflated by interference -- prefer --metric auto-min there.

| # | case | rubash | gnu | excess | ratio | noise |
|---|---|---|---|---|---|---|
| 1 | hotloop.mapfile_n1 | 56.35 ms | 20.16 ms | 36.19 ms | 2.80x | 11% |
| 2 | hotloop.readarray_n2 | 57.48 ms | 21.82 ms | 35.66 ms | 2.63x | 14% |
| 3 | hotloop.mapfile_c | 51.35 ms | 18.57 ms | 32.79 ms | 2.77x | 4% |
| 4 | misc2_redir_procsub_read | 50.71 ms | 20.54 ms | 30.18 ms | 2.47x | 9% |
| 5 | misc2_redir_procsub_printf | 55.48 ms | 45.33 ms | 10.15 ms | 1.22x | 2% |
| 6 | misc2_redir_procsub_cat | 52.73 ms | 46.03 ms | 6.70 ms | 1.15x | 4% |
| 7 | hotloop.declare_flag_pdump | 2.12 ms | 249.53 us | 1.87 ms | 8.48x | 2% |
| 8 | hotloop.t_int_lt_i_0_19 | 1.72 ms | 14.83 us | 1.71 ms | 116.04x | 94% |
| 9 | hotloop.t_int_ne_5_i_10 | 1.40 ms | 14.64 us | 1.39 ms | 95.73x | 313% |
| 10 | hotloop.t_int_gt_5_i_28 | 966.98 us | 20.29 us | 946.69 us | 47.67x | 259% |
| 11 | hotloop.t_int_ge_i_0_37 | 884.02 us | 37.57 us | 846.45 us | 23.53x | 166% |
| 12 | hotloop.ctrl_ctl_forin_arr64 | 1.16 ms | 396.61 us | 766.56 us | 2.93x | 8% |
| 13 | hotloop.t_int_ne_m1_i_12 | 630.89 us | 12.74 us | 618.15 us | 49.52x | 95% |
| 14 | hotloop.ctrl_ctl_select_3 | 631.66 us | 69.44 us | 562.22 us | 9.10x | 10% |
| 15 | hotloop.t_int_le_i_i_23 | 465.12 us | 13.88 us | 451.24 us | 33.50x | 82% |
| 16 | hotloop.t_int_gt_m1_i_30 | 461.37 us | 12.08 us | 449.30 us | 38.20x | 46% |
| 17 | hotloop.ctrl_ctl_select_1 | 472.25 us | 51.50 us | 420.75 us | 9.17x | 13% |
| 18 | hotloop.t_int_lt_i_i_17 | 424.26 us | 13.27 us | 410.98 us | 31.96x | 187% |
| 19 | misc2_redir_err_app | 458.66 us | 106.47 us | 352.19 us | 4.31x | 17% |
| 20 | misc2_redir_err_trunc | 433.55 us | 89.85 us | 343.70 us | 4.83x | 17% |
| 21 | hotloop.ctrl_ctl_forin_arr16 | 448.69 us | 108.27 us | 340.42 us | 4.14x | 55% |
| 22 | hotloop.ctrl_ctl_tri_nest | 503.21 us | 170.65 us | 332.56 us | 2.95x | 11% |
| 23 | hotloop.redir_325_787 | 369.03 us | 48.16 us | 320.86 us | 7.66x | 0% |
| 24 | misc2_redir_stderr_null | 356.03 us | 35.23 us | 320.80 us | 10.11x | 6% |
| 25 | misc2_redir_dynfd_dup | 292.84 us | 32.88 us | 259.96 us | 8.91x | 16% |

### Top hotspots by ratio

| # | case | rubash | gnu | ratio | noise |
|---|---|---|---|---|---|
| 1 | hotloop.t_int_lt_i_0_19 | 1.72 ms | 14.83 us | 116.04x | 94% |
| 2 | hotloop.t_int_gt_i_0_31 | 226.00 us | 2.23 us | 101.29x | 12% |
| 3 | hotloop.t_int_ne_5_i_10 | 1.40 ms | 14.64 us | 95.73x | 313% |
| 4 | hotloop.t_int_ne_m1_i_12 | 630.89 us | 12.74 us | 49.52x | 95% |
| 5 | hotloop.exp_word_replace_suf_339 | 70.13 us | 1.42 us | 49.42x | 23% |
| 6 | hotloop.t_int_gt_5_i_28 | 966.98 us | 20.29 us | 47.67x | 259% |
| 7 | hotloop.t_int_gt_m1_i_30 | 461.37 us | 12.08 us | 38.20x | 46% |
| 8 | hotloop.t_int_le_i_i_23 | 465.12 us | 13.88 us | 33.50x | 82% |
| 9 | hotloop.t_int_lt_i_i_17 | 424.26 us | 13.27 us | 31.96x | 187% |
| 10 | hotloop.t_int_ge_i_0_37 | 884.02 us | 37.57 us | 23.53x | 166% |
| 11 | hotloop.and_4290_129 | 97.38 us | 4.67 us | 20.87x | 78% |
| 12 | hotloop.t_int_ge_i_5_33 | 212.68 us | 11.20 us | 18.99x | 8% |
| 13 | hotloop.exp_phrase_trim_suf1_381 | 31.50 us | 2.03 us | 15.48x | 38% |
| 14 | hotloop.t_int_gt_i_5_27 | 193.69 us | 13.93 us | 13.91x | 6% |
| 15 | hotloop.t_int_eq_m1_i_6 | 185.13 us | 14.15 us | 13.08x | 41% |
| 16 | hotloop.redir_789_785 | 269.88 us | 22.26 us | 12.12x | 12% |
| 17 | hotloop.t_int_le_i_5_21 | 158.73 us | 13.16 us | 12.06x | 9% |
| 18 | hotloop.t_int_le_m1_i_24 | 161.23 us | 13.42 us | 12.01x | 4% |
| 19 | hotloop.t_int_ge_i_i_35 | 165.34 us | 14.80 us | 11.17x | 9% |
| 20 | hotloop.t_int_ge_5_i_34 | 178.95 us | 16.25 us | 11.01x | 10% |
| 21 | hotloop.t_int_eq_i_5_3 | 142.98 us | 13.04 us | 10.97x | 10% |
| 22 | hotloop.t_int_ne_i_i_11 | 149.71 us | 13.73 us | 10.90x | 1% |
| 23 | hotloop.t_int_ne_i_0_13 | 145.70 us | 13.78 us | 10.58x | 1% |
| 24 | hotloop.script_while_printf_arith | 204.37 us | 19.33 us | 10.57x | 4% |
| 25 | hotloop.t_int_le_i_0_25 | 142.59 us | 13.54 us | 10.53x | 4% |

### Where rubash leads

| case | rubash | gnu | ratio |
|---|---|---|---|
| misc2_redir_close_stdin | 212.91 us | 27.18 ms | 0.01x |
| misc2_redir_herestring_var | 223.57 us | 27.48 ms | 0.01x |
| misc2_redir_devnull_rw | 366.37 us | 26.96 ms | 0.01x |
| misc2_redir_herestring_cat | 398.80 us | 27.89 ms | 0.01x |
| hotloop.redir_herestring_792 | 421.71 us | 24.56 ms | 0.02x |
| misc2_redir_heredoc_cat | 748.57 us | 27.12 ms | 0.03x |
| misc2_redir_heredoc_cat5 | 744.04 us | 22.17 ms | 0.03x |
| hotloop.exp_bar_plain_407 | 12.41 us | 236.43 us | 0.05x |
| hotloop.mapfile_d_x | 1.01 ms | 19.12 ms | 0.05x |
| hotloop.mapfile_lines_1 | 1.28 ms | 21.69 ms | 0.06x |

### Unmeasurable (4)

status rubash/gnu: ok/timeout x3, ok/verify-failed x1

- hotloop.ctrl_ctl_group_sub (ok / timeout)
- hotloop.ctrl_ctl_group_sub_var (ok / timeout)
- hotloop.exp_word_3963_625 (ok / timeout)
- misc2_redir_procsub_colon (ok / verify-failed)
