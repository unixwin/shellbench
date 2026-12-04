# A 表（perf 簇 30 例）— 重建版

重建于 2026-12-02（owner 批准）。原物佚失说明与本重建的证据链见队长卷宗
`~/workspace/unixwin_patrol/lane-atable-rebuild-2026-12-02.md`。

## 原物与佚失

- 原 A 表 = 2026-10-25 性能基线的 perf 簇 30 例精密盘点（墙钟 + rusage
  user 双记），harness 与用例脚本在 `~/workspace/rubash-fix4/clusters/perf/`
  （`harness/drive_rest.sh` 幂等续跑），源报告同树 `REPORT.md`，原始数据
  `results/{release.jsonl, debug.jsonl, ...}`。
- 该树是纯本地资产、从未入任何仓，2026-11-20 工作区清空时佚失，本机 /
  云端 / devin-mac / salvage 清单均无。
- **幸存的原物记录**：用例名 + 双壳墙钟/user 中位 + 比值全表幸存于
  shellbench 仓 `results/PERF-BASELINE-2026-10-25.md` §二（该文件随仓
  入库，故未佚失）；单位成本分解（同文件 §二末）把若干用例的工作量
  定量钉死；2026-10-28 性能轮在 rubash 仓 `docs/` 正页（salvage 补丁中
  幸存）复跑了其中约 15 例并留下语义注记。

## 本重建的性质

- **30 个用例名逐字恢复**（见下表 Oct-25 列）。
- **30 个用例脚本全部为重构**，无一 verbatim：原脚本无任何幸存副本。
  重构依据 = 用例名 + 工作量数字 + 单位成本反推（例：`floor_flat`
  rubash user 0.1472s ÷ 平铺 `:` 单位成本 7.4µs ≈ 20000 条）+ 基线文档
  的语义注记（例：`array_arith_read_8000` = `$((a[i]))` 直读）。
  每例脚本头部注有 `[RECONSTRUCTED 2026-12-02]` 与其反推依据；
  形状把握低的三例（big_scalar / declare_p_dump / pos_5000）另标
  `LOW CONFIDENCE`。
- harness（`run.py`）按原口径复刻：每例新进程、多次取中位、墙钟 +
  rusage user 双记、stdout 逐例 sha256 双壳对账、采样门 load1 ≤ 2.0
  且无 cargo/rustc、taskset -c 0、nice -n 10。startup 两例按
  「反复新进程 `-c` 调用取单次中位」测（与基线 §一 口径一致）。

## 口径纪律

- 性能数字只同平台同机同轮可比；跨轮引用必须连同构建来源
  （出货 CI 构建 vs 本机自建 release 的差异足以移动读数）。
- Oct-25 原表数字是在另一台（未记录的）宿主上测的，与本重建在任何
  机器上的新读数**不可直接判回退**；新基线以重建后首轮同机配对为准。

## 用例清单（Oct-25 原表，秒，中位数；ratio = rubash/GNU）

| case | rubash wall | rubash user | GNU wall | GNU user | ratio wall | ratio user |
|---|---|---|---|---|---|---|
| arith_200k | 2.191 | 2.071 | 0.7326 | 0.7266 | 2.99x | 2.85x |
| arith_20k | 0.2169 | 0.2052 | 0.0756 | 0.0726 | 2.87x | 2.83x |
| array_arith_read_8000 | 0.4533 | 0.4395 | 0.0472 | 0.0400 | 9.60x | 10.98x |
| array_braced_read_8000 | 0.1847 | 0.1776 | 0.0706 | 0.0554 | 2.61x | 3.21x |
| array_fill_30000 | 0.4211 | 0.4061 | 0.1204 | 0.1060 | 3.50x | 3.83x |
| array_fill_4000 | 0.0604 | 0.0552 | 0.0175 | 0.0150 | 3.46x | 3.68x |
| array_iterate_10000 | 0.1982 | 0.1107 | 0.0599 | 0.0385 | 3.31x | 2.87x |
| array_iterate_20000 | 0.3045 | 0.2248 | 0.1264 | 0.0730 | 2.41x | 3.08x |
| array_iterate_40000 | 0.6160 | 0.4557 | 0.1675 | 0.1424 | 3.68x | 3.20x |
| array_literal_100k | 0.2217 | 0.1811 | 0.0846 | 0.0432 | 2.62x | 4.20x |
| assign_20k | 0.1543 | 0.1344 | 0.0474 | 0.0441 | 3.25x | 3.05x |
| assoc_fill_100k | 1.429 | 1.373 | 0.4053 | 0.3510 | 3.53x | 3.91x |
| big_scalar | 0.3983 | 0.2662 | 0.2534 | 0.0518 | 1.57x | 5.14x |
| comsub_loop | 0.0511 | 0.0449 | 0.6851 | 0.3970 | 0.07x | 0.11x |
| comsub_nest50 | 0.0646 | 0.0594 | 0.0440 | 0.0184 | 1.47x | 3.22x |
| declare_p_dump | 0.5157 | 0.2492 | 0.1673 | 0.0618 | 3.08x | 4.04x |
| floor_flat | 0.2074 | 0.1472 | 0.0340 | 0.0302 | 6.09x | 4.88x |
| floor_if | 0.0803 | 0.0719 | 0.0205 | 0.0181 | 3.92x | 3.98x |
| floor_if_redir | 0.1318 | 0.1027 | 0.0210 | 0.0143 | 6.28x | 7.19x |
| floor_redir | 0.0797 | 0.0646 | 0.0433 | 0.0218 | 1.84x | 2.96x |
| func_20k | 0.3316 | 0.3147 | 0.1113 | 0.1087 | 2.98x | 2.90x |
| func_2k | 0.0364 | 0.0315 | 0.0131 | 0.0111 | 2.78x | 2.85x |
| heredoc_10mb | 0.8243 | 0.2942 | 0.1894 | 0.0704 | 4.35x | 4.18x |
| pipe_200 | 0.0074 | 0.0035 | 0.1915 | 0.0747 | 0.04x | 0.05x |
| pos_5000 | 0.0184 | 0.0087 | 0.0150 | 0.0061 | 1.23x | 1.42x |
| read_loop_100k | 2.681 | 1.180 | 0.8571 | 0.4074 | 3.13x | 2.90x |
| spawn_true | 0.3256 | 0.1328 | 0.2448 | 0.1034 | 1.33x | 1.28x |
| startup_colon | 0.0036 | 0.0005 | 0.0026 | ~0 | 1.37x | n/m |
| startup_echo | 0.0036 | 0.0010 | 0.0026 | ~0 | 1.41x | n/m |
| string_ops | 0.3083 | 0.3012 | 0.3698 | 0.2825 | 0.83x | 1.07x |

（数据源：shellbench 仓 `results/PERF-BASELINE-2026-10-25.md` §二，逐字抄录。）

## 用法

```sh
./run.sh <subject-shell> <oracle-shell> [--reps N] [--only REGEX] [--out BASE]
# 任意平台（含 Windows，无需 bash）：
python3 run.py --subject <subject> --oracle <oracle> [--reps N] [--only REGEX]
```

结果落 `results/`（.json + .md）。

2026-12-03 起 `run.py` 跨平台（此前 `import resource`、`/proc/loadavg`、
`pgrep`、`taskset`、`os.uname()` 使其在 Windows 上无法启动）：

- 墙钟与 user 时间经 `benchsuite.proctime` 采集：Linux 为
  RUSAGE_CHILDREN（同前），Windows 为 Job 对象记账（覆盖整棵进程树）；
  Windows 的 CPU 时间是 ~15.6 ms 滴答粒度，user 中位低于 4 个滴答时
  user 比值记 `n/m`；
- 采样门：无 cargo/rustc 在跑 + Linux load1 ≤ 2.0 / Windows 整机 CPU
  忙碌率 ≤ `--max-busy`（默认 25%）；等待上限 `--gate-wait`（默认
  240 s），超时照跑并在 gate log 记 `LOAD-FLAGGED`；
- 绑核：Linux 有 taskset/nice 时照旧 `taskset -c <--cpu> nice -n 10`
  （`--no-pin` 关闭）；Windows 不绑核，可 `--priority above`；
- 主体/参照逐 rep 交错且先手交替（启动两例亦然）；md 增 `rc` 列，
  meta 记两侧二进制身份（sha256、版本横幅、`build:` 行）与平台键；
- Windows 上用 `--path-prepend <Git>\usr\bin` 让两壳用同一套 `seq`/
  `cat`/`true`（`spawn_true` 的 `/bin/true` 两壳均可解析）。2026-10-28 轮的后续比值（供形状对照，
非本机数字）：array_arith_read_8000 2.99x、pipe_200 0.045x、
comsub_loop 0.107x、heredoc_10mb 4.05x、big_scalar 4.85x、
declare_p_dump 4.10x、array_literal_100k 3.87x、floor_if_redir ~9.4x
（user 比值，rubash 仓 docs 正页幸存记录）。

## 永久住所

本目录现居 unixwin/shellbench 仓 `atable/` 子目录（与 B 表同仓），
2026-12-02 经 PR 迁入——不得再留本地孤本。
