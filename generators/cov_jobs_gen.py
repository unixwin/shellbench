"""Background jobs and wait: fan-out, wait forms, exit
status collection, bounded pools, signals. Output goes through files or status
values, never through completion order."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_SLOW, N_SPAWN, SUM, Table

T = Table("jobs")
add = T.add
SIG = ("cap:posix-signals",)

for n in (1, 2, 4, 8, 16):
    add("fan_builtin_%d" % n, "%d subshell jobs, bare wait" % n,
        "for ((j=0;j<%d;j++)); do ( : ) & done; wait; r=$?" % n, "", "echo $r", max(50, N_SLOW // n))
for n in (1, 4, 16):
    add("fan_external_%d" % n, "%d external jobs, bare wait" % n,
        "for ((j=0;j<%d;j++)); do /bin/true & done; wait; r=$?" % n, "", "echo $r", max(30, N_SPAWN // n))

# Status collection.
add("wait_pid", "( exit 5 ) & wait $!", "( exit 5 ) & wait $!; r=$?", "", "echo $r", N_SLOW)
add("wait_ext_pid", "external job status", "sh -c 'exit 4' & wait $!; r=$?", "", "echo $r")
for n in (4, 16):
    add("collect_%d" % n, "%d pids in an array, status of each" % n,
        "ps=(); for ((j=0;j<%d;j++)); do ( exit $j ) & ps+=($!); done; r=; for p in \"${ps[@]}\"; do wait $p; r+=$?,; done" % n,
        "", "echo $r", 200 if n == 4 else 60)
add("collect_assoc", "statuses keyed by name in an assoc array",
    "for k in a b c; do ( [ $k = b ] ) & pid[$k]=$!; done; for k in a b c; do wait ${pid[$k]}; st[$k]=$?; done",
    "declare -A pid st", "echo ${st[a]}${st[b]}${st[c]}", 200)
add("wait_many", "wait p1 p2 p3 returns the last status",
    "( exit 1 ) & a=$!; ( exit 2 ) & b=$!; ( exit 3 ) & c=$!; wait $a $b $c; r=$?", "", "echo $r", 200)
add("wait_twice", "status remembered for a second wait", "( exit 6 ) & p=$!; wait $p; wait $p; r=$?", "", "echo $r", N_SLOW)
add("wait_unknown", "wait for a pid that is not a child", "wait 1 2>/dev/null; r=$?", "", "echo $r", 10000)
add("wait_none", "wait -n with no jobs", "wait -n; r=$?", "", "echo $r", 10000)
add("wait_jobspec", "wait %%", "( exit 3 ) & wait %%; r=$?", "", "echo $r", N_SLOW)
add("wait_f", "wait -f pid", "( exit 2 ) & wait -f $!; r=$?", "", "echo $r", N_SLOW)

# wait -n.
add("waitn_one", "wait -n, one job", "( exit 7 ) & wait -n; r=$?", "", "echo $r", N_SLOW)
add("waitn_p", "wait -n -p VAR", "( exit 7 ) & p=$!; wait -n -p w; r=$?; [ \"$w\" = $p ]; r=$r$?", "", "echo $r", N_SLOW)
add("waitn_pids", "wait -n pid pid", "( exit 3 ) & a=$!; ( exit 3 ) & b=$!; wait -n $a $b; r=$?; wait", "", "echo $r", 300)
for n in (4, 16):
    add("waitn_drain_%d" % n, "wait -n loop until %d jobs are drained, sum of statuses" % n,
        "for ((j=1;j<=%d;j++)); do ( exit $j ) & done; r=0; for ((j=1;j<=%d;j++)); do wait -n; r=$((r+$?)); done" % (n, n),
        "", "echo $r", 200 if n == 4 else 60)
for total, width, it in ((8, 2, 100), (32, 4, 30)):
    add("pool_%d_%d" % (total, width), "bounded pool: %d jobs, %d at a time" % (total, width),
        "k=0; for ((j=0;j<%d;j++)); do ((k>=%d)) && { wait -n; k=$((k-1)); }; echo $j >s/$j & k=$((k+1)); done; wait; cat s/[0-9]* >s/out" % (total, width),
        "", SUM, it)

# Job kinds.
add("job_group", "{ list; } &", "{ :; r=1; exit 4; } & wait $!; r=$?", "", "echo $r", N_SLOW)
add("job_function", "function &", "f 3 & wait $!; r=$?", "f() { return $1; }", "echo $r", N_SLOW)
add("job_builtin", "builtin &", "echo x >s/out & wait $!", "", "cat s/out", N_SLOW)
add("job_pipeline", "pipeline &", "echo b | cat >s/out & wait $!; r=$?", "", "echo $r; cat s/out")
add("job_loop", "for loop &", "for i in 1 2 3; do echo $i; done >s/out & wait $!", "", "cat s/out", N_SLOW)
add("job_and_list", "a && b &", "true && ( exit 3 ) & wait $!; r=$?", "", "echo $r", N_SLOW)
add("job_nested", "( job & wait ) &", "( ( exit 2 ) & wait $! ) & wait $!; r=$?", "", "echo $r", 100)
add("job_env_prefix", "V=1 cmd &", "V=8 sh -c 'exit $V' & wait $!; r=$?", "", "echo $r")
add("job_stdin_null", "background stdin is empty", "cat >s/out & wait $!; r=$?", "", "echo $r; " + SUM)
add("job_stdin_file", "cmd <file &", "cat <l100.txt >s/out & wait $!", "", SUM)
add("job_in_comsub", "x=$(job & wait)", "x=$( ( echo hi ) & wait )", "", "echo $x", N_SLOW)

# Parallel work on real data.
for sn, f, it in (("100l", "l100.txt", 100), ("1mb", "m1.txt", N_BULK)):
    add("par4_ext_" + sn, "four parallel sorts, joined, " + sn,
        "for j in 1 2 3 4; do sort %s >s/$j & done; wait; cat s/1 s/2 s/3 s/4 >s/out" % f, "", SUM, it)
    add("par4_builtin_" + sn, "four parallel builtin writers, " + sn,
        "for j in 1 2 3 4; do printf '%s\\n' \"$d\" >s/$j & done; wait; cat s/1 s/2 s/3 s/4 >s/out", "d=$(<%s)" % f, SUM, it)

# Job table queries and signals.
add("jobs_p", "jobs -p count", "sleep 30 & a=$!; sleep 30 & b=$!; x=($(jobs -p)); r=${#x[@]}; kill $a $b; wait $a $b 2>/dev/null", "", "echo $r", 200, SIG)
add("jobs_r", "jobs -r text", "sleep 30 & p=$!; r=$(jobs -r); kill $p; wait $p 2>/dev/null", "", "echo \"$r\"", 200, SIG)
add("kill_wait", "kill -TERM; wait gives 143", "sleep 30 & kill -TERM $!; wait $! 2>/dev/null; r=$?", "", "echo $r", N_SPAWN, SIG)
add("kill_jobspec", "kill %%", "sleep 30 & kill %%; wait $! 2>/dev/null; r=$?", "", "echo $r", N_SPAWN, SIG)
add("kill_0", "kill -0 on a live job", "sleep 30 & p=$!; kill -0 $p; r=$?; kill $p; wait $p 2>/dev/null", "", "echo $r", N_SPAWN, SIG)
add("trap_chld", "CHLD trap fires for each job", "n=0; ( : ) & wait $!; ( : ) & wait $!; r=$((n>=1))", "trap 'n=$((n+1))' CHLD", "echo $r", 100, SIG)
add("trap_term_job", "job with its own TERM trap",
    "coproc J { trap 'exit 9' TERM; echo up; while :; do read -r -t 5 _; done; }; p=$!; read -r _ <&${J[0]}; kill -TERM $p; wait $p; r=$?", "", "echo $r", 20, SIG)
add("disown_h", "disown -h, then wait for the job", "( exit 3 ) & p=$!; disown -h $p; wait $p; r=$?", "", "echo $r", N_SLOW)
add("monitor_mode", "set -m job in its own process group", "( exit 3 ) & wait $!; r=$?", "set -m", "echo $r", N_SLOW)
add("async_then_fg", "job overlapping foreground work", "( exit 5 ) & p=$!; for ((j=0;j<50;j++)); do :; done; /bin/true; wait $p; r=$?", "", "echo $r")


def cases() -> list:
    return T.cases()
