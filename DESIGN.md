# benchsuite — 设计文档

## 1. 定位

benchsuite 是一个**独立的、跨平台的 shell 性能基准套件**：定位类比
redis-benchmark 之于 Redis——一个标准、可复跑、口径固定的基准工具，
任何 shell 二进制放进来都用同一套题跑出可比的数。

它服务于一个总目标：**rubash / niubash 的性能全面超越 GNU bash**。
套件产出的差距清单（哪些项落后、落后多少）就是引擎优化的优先级队列；
每次优化后用基线对照模式复测，数字说了算。

**边界（重要）**：本套件只测性能，不测正确性。正确性回归是另一条线
（各仓自家测试套件，issue 固化成回归用例在那边做）。本套件的用例只带
一个 sanity 守卫（退出码/输出正则校验），目的是防止「跑错了所以显得快」
的假数据进入报表，不构成正确性断言。

## 2. 设计原则

1. **零依赖**：运行器只用 Python 标准库。装了 Python 3.8+ 的机器
   （Linux / Windows / macOS）原样可跑，不引入任何安装摩擦。
2. **被测对象只是路径**：`--shell /path/to/binary`，同一语料跑所有
   shell；版本字符串、主机信息、起始 load 都记进结果元数据。
3. **用例即数据**：用例是带分类标签的 shell 片段 + 规模参数
   （见 `benchsuite/model.py` 的 `Case`）。新增覆盖 = 往表里加一行，
   不是写一段新程序。
4. **规模靠生成器，不靠手写堆量**：运算符×上下文、内建×形态、
   展开式×规模、语料生成器——紧凑的规格表经生成器展开成成千上万条
   微用例。这是本套件长到几万行量级的正道（见 §9 路线图）。
5. **数字要可复现**：预热 + 多轮重复，报 min / median / p95 与
   派生吞吐；结果同时出 JSON（ canonical ，供机器对照）、CSV、Markdown。
6. **基线是一等公民**：`compare` 模式与存档基线比 % 变化、超阈值
   标记并以非零退出码收尾，可直接做版本回归门。

## 3. 架构

```
cases/*.py          手写用例模块（每个分类一册，广度优先）
generators/*.py     规格表 -> 用例列表（矩阵展开 / 阶梯展开 / 语料生成）
        |
        v
benchsuite/model.py     Case / CaseResult 数据模型（wall / cpu / slope 指标）
benchsuite/compile.py   Case -> 脚本文本 / argv（占位符替换）
benchsuite/fixtures.py  主机侧 fixture 生成（@gen:lines:N 等）
benchsuite/proctime.py  单次拉起计量：墙钟 + 进程树 CPU（POSIX rusage /
                        Windows Job 对象），超时整树终止
benchsuite/hostinfo.py  平台键与能力画像、机器负载探针、被测二进制身份
benchsuite/runner.py    校验跑 -> autorange -> 预热 -> 多壳交错计时重复
                        （可选 slope 斜率臂）
benchsuite/report.py    JSON/CSV/MD 输出；基线对照；三档差距表
benchsuite/cli.py       list / run / compare / gap 四个子命令
tools/hotspots.py       议题映射热点报告（验收线、边际成本、族中位、Top-N）
tools/rubash_exec_profile.py  RUBASH_EXEC_PROFILE 分相归因
tools/panels/*.txt      选例面板（--select，一行一条 id 正则）
        |
        v
results/                每次运行的三件套 + 差距表存档（基线进 git）
```

### 用例的三种执行形态（kind）

| kind | 形态 | 指标 |
|---|---|---|
| `loop` | body 被包进进程内计数循环跑 `iters` 次 | ns/op（中位数总时长 / iters） |
| `process` | 每次重复都以给定 argv 拉起 shell（启动族） | 每次启动墙钟 |
| `script` | setup+body 写成脚本文件跑一遍，`iters` = 脚本内处理的操作数（行/元素） | ns/op + ops/s |

### 计时与校验流程（每条用例）

1. 平台适用性：用例的 `cap:*` 需求不被本机画像满足 → `inapplicable`，
   不跑、在报表中列明（§7.1）；
2. 准备独立工作目录（每壳一套），物化 fixture 文件；
3. **校验跑**（不计时、捕获输出）：退出码 ≠ 期望或输出正则不符 →
   `verify-failed`，不计时——错误跑出的「快」不是数据；
4. loop 用例 **autorange**：探针跑一次，把 iters 放大到单次运行
   ≈200 ms（`--target-ms`，上限 ×1000），避免计时分辨率污染微用例；
5. 预热（默认 1 次）后计时重复（默认 5 次），逐次检查退出码；
   多个 `--shell` 时各壳**逐 rep 交错**、每 rep 轮换先手壳；
6. `--slope`：可缩放用例（loop，或含 `{iters}` 的 script）在同一 rep 内
   再跑 iters/7 的低臂，边际成本 = 中位差 / iters 差——启动、setup、
   epilogue 在差分里抵消；
7. 每完成一条即追加写 `<stamp>-<壳>.partial.jsonl`，长跑被杀不丢数，
   `--resume <stamp>` 续跑。

### 统计口径

- 时钟：`time.perf_counter_ns()` 单调纳秒钟，包住子进程全程；同时记
  进程树 CPU（user+sys）：Linux 为 RUSAGE_CHILDREN 差，Windows 为
  Job 对象记账（时钟滴答 ~15.6 ms 粒度，只作负载旁证）；
- 汇总：逐用例报 min / median / p95（重复序列）、中位数派生
  ns/op 与 ops/s；`--slope` 时另报 slope / slope-min（最好 rep 差分，
  共享机上抗单侧干扰）；`gap`/`compare` 以 `--metric` 选口径；
- 环境：**强制** `LC_ALL=C`（此前为 setdefault，启动者导出的 locale
  会漏进数字；`--env` 与用例 env 仍可覆盖）；
- 公平性：同一语料、同一台机器、同一口径；结果元数据记录
  被测二进制身份（sha256、完整版本横幅、`build:` 行、壳自报 `$BASH`
  及其 sha256）、平台键、Python 版本、CPU 数、起止机器负载（loadavg /
  CPU 忙碌率 / 在跑的编译器进程）、优先级、控制台挂载、PATH 改动——
  数字离开采集条件不可引用。

## 4. 分类学全图

覆盖原则：**先全后深**——每个角落先有至少一批用例（哪怕浅），
再按差距结果加深。v1 共 16 类、409 条；v2 扩容后共 **18 类、779 条**
（新增 coproc、errors 两类，逐类 v2 总数见本节末附注）。

| 分类 | 覆盖面 | v1 条数 | 后续加深方向 |
|---|---|---|---|
| startup | 空跑 / `-c` 形态 / 脚本文件 / `--login` / `-i` / 大库 source | 10 | rc 文件规模阶梯、PATH 规模、环境变量规模 |
| parse | `-n` 纯解析语料（简单命令/函数/控制/展开/混合，生成器产 3000–5000 行） | 8 | 10k+ 行语料、深嵌套、长行、注释密度梯度 |
| expand | 参数展开全家：`${}` 全部形态（生成器矩阵 ~71 条）、tilde、brace（范围/笛卡尔/嵌套）、词分裂、嵌套替换 | 71+21 | 每种形态 × 字符串规模（短/中/长）全积 |
| arith | 运算符 × 上下文矩阵（`$(())` / `(())` / `let` / `for((;;))`）：30 算子 × 2 上下文 + 基数/大数/下标 | 67 | 位宽梯度、表达式深度、数组下标表达式面 |
| builtin | 逐个内建至少一行（生成器表 ~68 行）：echo/printf/read/test/declare/local/typeset/mapfile/readarray/cd/pwd/type/hash/jobs/wait/kill/ulimit/umask/shopt/set/export/unset/shift/getopts/eval/exec/command/builtin/alias/… | 68 | 每内建 × 参数形态（选项组合、参数个数阶梯） |
| strings | 字符串构建（+= / 拼接 / 50k 增长）、join、比较、模式匹配、`[[ =~ ]]` 与 BASH_REMATCH、填充格式化 | 18 | 长度阶梯（10/1k/100k 字符）全积、UTF-8 面 |
| arrays | 索引数组与关联数组：填/读/迭代/切片/拷贝删/`declare -p` 转储/稀疏/ 100k 追加 | 20 | 规模阶梯全积、嵌套与复合赋值形态 |
| control | if/elif/for/while/until/case（含 `;&` 落穿）/&&\|\|/取反/分组/子 shell 组/select/PIPESTATUS | 19 | 嵌套深度、分支分布（命中位置）梯度 |
| funcs | 函数调用：空/带参/local/返回码/shift/嵌套链/替换中调用/递归 fib/`declare -f`/`export -f` | 12 | 参数个数阶梯、局部变量层数、递归宽度 |
| subst | 命令替换（内建/外部/自拉起/嵌套/大输出）、反引号、进程替换（读/diff 形/双路）、子 shell | 14 | 捕获体积阶梯、嵌套深度、procsub 并发数 |
| redir | 重定向全形：/dev/null、追加、截断、2>&1、&>、heredoc（含展开）、herestring、fd 开关/复制、管线 2–3 段、10k 行过管 | 18 | fd 数量、管线深度、数据量阶梯 |
| glob | 路径展开：*/**/?/[]/extglob（含否定）、nullglob、点文件、300 项树 | 12 | 树规模阶梯（100/1万 文件）、深目录、排序口径 |
| cond | `[[ ]]` 全形：字符串/整数/文件/变量存在/选项/正则与模式的变量形；`[ ]` 的 -a/-o 组合 | 18 | 文件测试 × 文件系统状态、复合深度 |
| jobs | 后台+wait 扇出、`$!`、kill -TERM/-0、jobs/disown、trap 安装清除/USR1 投递/EXIT/DEBUG | 12 | 并发作业数阶梯、信号风暴、fg/bg 交互形（需 pty，后置） |
| data | 大数据阶梯（生成器：10/1k/100k 行 × 读循环/mapfile/字段切分/assoc 填/数组填）+ 批量输出/大转储/字符串与数组增长曲线 | 34 | 1M 行档、混合读写、二进制安全面 |
| mixed | 真实脚本形状：日志统计、配置解析、文件名变换、报表、状态机、字段手术、派发循环、参数解析 | 8 | 从真实脚本库采样扩充（每类 ≥5 个形状） |
| coproc | 协进程：具名 coproc 请求/响应往返、流式生产者/排序过滤、生成与销毁生命周期（v2 新增） | 10 | 双向大流量背压形、coproc 与管道混编 |
| errors | 错误路径吞吐：命令查找失败、重定向失败、内建失败（含子 shell 守卫的致命形）（v2 新增） | 12 | 语法错误恢复、权限位矩阵（需 fixture chmod 支持） |
| hotloop | 微操作派发成本：同一 `for` 包装下隔离单操作——循环机械、`[`/`[[`/test、各算术形态、各参数展开形态、单内建派发、赋值/复合、命令替换、函数调用、外部 spawn 对照、现场报告复合形（v3 新增，2026-11-06；矩阵扩到 3523 条） | 50 | 每内建 × 最小调用形态全积、嵌套展开组合、while/case 内层形态 |
| probe | 议题验收探针（v4，2026-12-03）：rubash#4325 重定向（`: >/dev/null` 等）、#4324 字展开（`x=$v`、`${…}` 各算子）、#3232 派发（test/`[[`/函数/readonly/getopts/declare -i 与五种循环驱动形）、#4350 子进程环境（K=0/500 导出变量 spawn）；稳定 id，验收线在 `generators/probe_gen.py` | 39 | 每个新开性能议题的验收探针入表 |
| （交互相邻） | history/fc/compgen/complete 等非交互可测面（暂挂 builtin 类） | 含上 | pty 驱动的补全/历史专项（独立 harness，后置） |

分类学维护规则：bash 参考手册每出现一个可测构造，分类学必须有对应
行；暂时测不了的（需要 pty、需要真 Windows 句柄等）显式标注后置，
不许静默缺席。

**v2 附注（2026-10-25 扩容）**：v2 不动 v1 任何用例的语义与编号，
只做加法：薄类翻倍（parse 8→28、funcs 12→36、mixed 8→28、jobs
12→29、glob 12→26），新增 coproc（10）与 errors（12）两类，其余类以
「形态 × 规模」阶梯与矩阵补全加厚（expand 71→124、strings 18→54、
cond 18→42、subst 14→38、control 19→38、data 34→48、redir 18→35、
builtin 68→92、arith 67→79、arrays 20→36、startup 10→24）。全部
v2 用例带 `v2` 标签（`bench.py list --tag v2`），新生成器在
`generators/v2_gen.py`，逐类 v2 总数即上列数字，合计 **779 条**。

**现行规模（2026-12-30）**：29 类、**4776 条**（v2 779 + hotloop 矩阵
3523 + probe 39 + coverage 430 + macro 5；后两项见 §5.1）。

**地板用例的特判陷阱**：引擎可能对「基准形状」做快路径——rubash 的
arith-for 计数快驱动对「循环体恰为一个裸 `:`」整段跳过逐次派发
（`src/executor/compound_exec/control_flow.rs` `for_body_is_bare_colon`），
所以 rubash 的 `probe.colon` / `hotloop.floor_colon_*` 量的是该快驱动、
不是一条命令（#3232 正文「`:` 地板 niu 快 5 倍」即此）。边际成本一律
以会被真实派发的地板 `probe.colon_arg`（`: x`）为基，`probe.colon2`
（`:; :`）给出一条额外 `:` 的派发价。

## 5. 基线对照与回归门

```
python3 bench.py run --shell <new> --save-baseline base.json
python3 bench.py run --shell <new>            # 产出 new.json
python3 bench.py compare new.json --baseline base.json --threshold 5
```

- 逐用例比 ns/op 中位数，Δ% 超 +阈值标 `REGRESSION`、低于 -阈值标
  `IMPROVED`；有回归时退出码非零——可直接挂进 CI / 发版检查单；
- 基线 JSON 连同采集元数据（机器/版本/load）一起进 git 存档，
  换机器必须重采基线，禁止跨机器比数；
- **基线按平台分文件**（§7.1）：一份基线只服务于它的采集平台，
  文件名/目录带平台标识，禁止跨平台 compare / gap——自 2026-12-03 起
  由代码强制：两份结果的平台键（`platform_key`，旧文件由 `platform` +
  `machine` 推导）不同则 compare / gap 拒绝执行（退出码 2），
  `--allow-cross-platform` 才放行且在输出中标注。

## 5.1 Coverage families and macro scripts

430 cases in eight families plus five scripts, tag `cov1`. They time what the
hotloop matrices barely touch: real files, real payloads, external commands.

| category | cases | covers |
|---|---:|---|
| `cov-pipe` | 54 | stage count x stage kind x payload, status, early exit |
| `cov-ext` | 53 | lookup, argument and environment size, redirections, status |
| `cov-psub` | 51 | `<()` and `>()`: producers, readers, held fds |
| `cov-coproc` | 44 | life cycle, round trips, bulk transfer |
| `cov-jobs` | 51 | fan-out, `wait` forms, bounded pools, signals |
| `cov-redir` | 61 | operators, `exec` fds, here-documents by size |
| `cov-read` | 56 | options x file or pipe, whole-file loops |
| `cov-mapf` | 60 | `mapfile` options x file or `<()`, 100 and 10,000 lines |
| `macro` | 5 | complete scripts |

**Scoring.**

- The acceptance median covers the 1771 `hotloop.*` cases only. Coverage cases
  have their own ids (`cov.*`, `macro.*`) and categories and no `hotloop` tag,
  so no hotloop selection includes them. Folding any of them in is a separate
  decision, because it breaks comparison with earlier runs.
- `gap` prints one median per family. Do not merge the families into one number.
- `gap` lists the five scripts one by one, with the difference in ms. Do not
  average them: much of their time is `sort`, `sed` and `awk`, which is the same
  for every shell.

**Checked output.** Every case prints a digest of its result, pinned from GNU
bash 5.3.20 in `generators/cov_expect.json`. A shell that prints anything else
gets `verify-failed` and is not timed. After adding or changing a case, run
`python3 tools/pin_expect.py --shell /path/to/gnu-bash-5.3.20`.

**Bulk cases.** Cases that handle 10,000 lines or about 1 MB per iteration carry
the tag `bulk`. Their limit is 900 s per repetition instead of 180 s, because
`mapfile -C cb -c 1` over 10,000 lines took one rubash release build 26 s per
call and a debug build several minutes. Time them apart from the rest:

```
python3 bench.py run --shell A --shell B --name a --name b --tag cov1 --skip-tag bulk
python3 bench.py run --shell A --shell B --name a --name b --tag bulk --reps 3
```

- `--bulk-timeout SEC` changes the limit for one run. It is recorded in the
  result as `bulk_timeout_s`, and both shells always get the same limit.
- A shell that hits the limit is stopped for that case after one such run. The
  other shell is still timed.
- A timed-out case has no ratio. `gap` lists it under "Unmeasurable" with the
  limit. Quote it as "over N s"; do not drop it or enter the limit as a time.

**Scripts.** One repetition is one run of the whole script in a fresh process.
Use `--category macro --reps 10` or more, both shells in one run, and quote the
difference in ms next to the ratio.

## 6. 差距表（三档）

`bench.py gap <subject.json> <reference.json>`：逐用例
ratio = subject 时间 / reference 时间（<1 表示 subject 更快），三档：

- **已领先**：ratio ≤ 0.98
- **接近**：0.98 < ratio ≤ 1.10
- **明显落后**：ratio > 1.10

附分类中位数汇总与落后项明细（最差在前）——这是优化排期的输入。

- 口径：`--metric wall|wall-min|cpu|slope|slope-min|cpu-slope`；两壳
  启动成本不同（Windows 上 MSYS bash 46–65 ms vs rubash 21–30 ms）时 loop
  用例必须用 slope，否则 wall/iters 把启动摊进每操作（~200 ms 目标下
  最多 4 µs/op 的偏差，足以翻转「接近」档）；
- 身份守卫：主体与参照解析到同一可执行文件（sha256 相同、硬链接、
  或启动器转发——壳自报 `$BASH` 的 sha256 命中对方）时，差距表顶部
  打 WARNING——那不是跨壳对比；
- 议题视角：`tools/hotspots.py` 在同一批结果上出验收线、边际成本、
  议题族中位比与 Top-N 热点（带噪声列）。

## 7. 跨平台方案

- **运行器层**：纯标准库 + `perf_counter_ns` 全平台一致；临时目录、
  路径拼接走 `os.path`；脚本文件统一写 `\n` 换行（被测 shell 均接受）。
- **Linux**：主战场，口径即本文件所述。
- **Windows**：被测对象为 rubash 原生构建（经 niubash 分发）与 Git Bash
  的 bash.exe；运行器用官方 Python for Windows 原样跑。注意点：
  进程创建成本口径不同（CreateProcess vs fork/exec），差距表必须
  同平台内比较；fixture 路径用相对路径避免盘符差异。2026-12-03 首轮
  实测（`results/WINDOWS-HOTSPOTS-2026-12-03.md`）定下的纪律：
  1. **先认清被测二进制**：装了 niubash 的机器上 `bash.exe` 门面（含
     `C:\Program Files\Git\bin\bash.exe` 这类启动器）可能是 `niu.exe`
     的硬链接/转发，且 rubash/niu 的 `--version` 以 MSYS 人格输出
     GNU 形横幅——版本串不是身份。GNU 参照用 Git for Windows 的
     `usr\bin\bash.exe`（旁有 msys-2.0.dll），以 sha256 与 `$BASH`
     核验；运行器自动记录，差距表遇同一二进制即告警；
  2. **外部工具对齐**：MSYS bash 在 Windows PATH 下找不到 `seq`/`cat`/
     `ls`，rubash/niu 则可能解析到自家工具——用 `--path-prepend
     <Git>\usr\bin` 让各壳拿到同一套外部命令；
  3. **控制台挂载是测量条件**：控制台 API 是对 conhost 的往返；被测壳
     继承控制台与否可使输出类用例相差 7 倍（rubash 1.5.3 逐次写都调
     `SetConsoleOutputCP`）。结果记 `console_attached`，A/B 用
     `--console detached`；
  4. **启动成本悬殊**：MSYS bash 启动 46–65 ms、rubash 21–30 ms，loop
     用例用 `--slope`；
  5. **共享机**：Job 对象 CPU 记账为 ~15.6 ms 滴答粒度，只作旁证；用
     `--priority above`、交错多壳、slope-min 与噪声列；路径一律以正斜杠
     拼进 shell 代码（`{work}`、脚本路径），反斜杠会被引号移除吃掉。
- **macOS**：系统自带 bash 3.2 仅作兼容性参照（不在超越目标内）；
  GNU bash 5.x 经 Homebrew 安装后同口径跑。
- **Android/Termux**：后置；运行器本身可跑，待 rubash 移动端构建
  就绪后接入同一语料（与 niu #352 的移动端矩阵呼应）。

### 7.1 跨平台纪律（铁规）

1. **绝对值禁止跨平台比较**：进程创建成本跨平台差一个量级
   （Windows 的 CreateProcess 尤甚），同一用例的 ns/op 绝对值
   离开采集平台毫无意义。**差距比值永远是同平台内的对**：
   「同平台 rubash vs 同平台 GNU」——ratio 随平台各采一份，
   跨平台只许比 ratio 的形状，不许比绝对值。
2. **基线按平台分文件存档**：结果与基线文件名带平台标识
   （如 `results/linux-x86_64/…`、`results/windows-x86_64/…`），
   compare / gap 只接受同平台两份输入；换平台 = 在该平台重采
   GNU 基线，不存在「一份基线走天下」。
3. **用例的平台适用性是语料数据的一部分**（v2 起；2026-12-03 起推导
   覆盖全部用例——两条 v1 trap 用例用了 USR1 却未标注，在 Windows 上
   照跑）：带 Unix 专属假设的用例必须在数据里显式标注能力谓词（`cap:*`
   标签，注册表 `cases/__init__.py` 内集中定义与推导），不满足的平台
   该例**不适用**（跳过并在报表中列明），不许在其他平台静默
   失效或产出假数。执行由 `bench.py run --caps` 落实（默认 `auto` =
   本机画像，`benchsuite/hostinfo.py` `PROFILES`；`all` 全跑；也可给
   画像名或逗号列表），不适用者状态记 `inapplicable`。谓词表：

   | 谓词 | 含义 |
   |---|---|
   | `cap:devfs` | 引用 `/dev/...` 设备路径（Windows 上由 shell 层提供，假设仍须显式） |
   | `cap:posix-signals` | 使用 USR1/USR2/CHLD/PIPE 等 POSIX 信号名 |
   | `cap:utf8-locale` | 钉住 `LC_ALL=C.UTF-8`（glibc 拼写的 UTF-8 locale） |
   | `cap:posix-path` | Unix PATH 形态（`:` 分隔、`/usr/bin` 式根） |
   | `cap:case-sensitive-fs` | 要求仅大小写不同的文件共存 |

   平台能力画像（概要）：Linux 五项全备；macOS 缺
   `cap:utf8-locale` 的 glibc 拼写（需本地化变体后才适用），且默认
   APFS 大小写不敏感，故亦缺 `cap:case-sensitive-fs`；
   Windows 原生：`cap:devfs` 由 shell 层（rubash / MSYS）提供
   故适用，但 `cap:posix-signals`、`cap:posix-path` 不备、
   `cap:case-sensitive-fs` 默认不备——相应案例在该平台不适用；
   Android/Termux 近 Unix 画像，locale 拼写需按当地核实。
   无 `cap:*` 标签的用例在所有目标平台适用。

## 8. 已知限制（v1，2026-12-03 修订）

1. ~~两 shell 顺序跑~~：已解决——`run` 接受多个 `--shell`，逐 rep
   交错并轮换先手；单壳分跑的旧结果仍受漂移影响，引用时注明。
2. 无 CPU 绑核/频率锁定（`taskset` 等属可选增强，跨平台口径不一；
   A 表 Linux 腿保留 taskset/nice，Windows 腿不绑核），结果以中位数
   与 slope-min 抗噪。
3. process 族（spawn）的下限是 OS 进程创建成本，跨平台不可比，
   只做同平台内对照。
4. 交互路径（补全呈现、历史搜索）只测了非交互可达的部分，
   pty 专项后置。
5. Windows 腿已于 2026-12-03 首测（共享机、高负载，见结果文档的
   条件说明）；macOS / Android 腿仍待实测。
6. 地板特判：引擎可对基准形状做快路径（见 §4 末附注），新增「地板」
   类用例须确认不会被特判吞掉。
7. Windows 的 CPU 时间为滴答粒度，per-launch CPU 只作负载旁证。

## 9. 分期路线图（长到几万行的正道）

规模 = 生成器展开的乘积，不是手写行数。增长引擎有四个：

1. **矩阵补全**：展开式形态 × 字符串规模、内建 × 参数形态、
   运算符 × 表达式深度——现有三张规格表全积展开，量级 ×10；
2. **语料生成器**：解析语料从 5k 行长到 100k 行（参数化语法
   模板），数据阶梯加 1M 档；
3. **真实脚本采样**：从公开脚本与自家运维脚本中提炼 mixed 形状
   库，每形状多规模；
4. **差分语料回收**：正确线差分审计的用例语料（246+ 条及后续）
   性能无害的，自动转成 parse/expand 微用例——找茬线喂养基准线。

| 期 | 内容 | 量级目标 |
|---|---|---|
| P0（本期） | 运行器核心 + 分类学全图 + 广度语料 + 差距表 v1 | 409 条 / 16 类 |
| P1 | 逐用例交错对照（2026-12-03 已落地）、重复数自适应、CI 门接法文档；矩阵全积第一波（hotloop 已到 3523 条） | ~2,000 条 |
| P2 | Windows 腿实测（2026-12-03 首测：probe/startup/hotloop 议题族 + A 表）+ 语料生成器升级（100k 行解析语料、1M 数据档） | ~8,000 条 |
| P3 | mixed 形状库、历史趋势存档、多机基线库 | 10,000+ 条，语料与生成代码合计几万行 |

每期收尾都重采 GNU 基线并更新差距表；「明显落后」清单清零且
全表 ratio 中位数 < 1.00 之日，即「全面超越」达成之时——以本套件
的数字为准，不靠感觉。
