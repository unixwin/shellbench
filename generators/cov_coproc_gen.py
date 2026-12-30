"""Coprocesses: life cycle, round trips, bulk transfer,
shutdown and status. A coproc is always kept alive until its fds have been
read: bash drops ${C[@]} when it reaps the child."""

from __future__ import annotations

from generators.cov_common import N, N_BULK, N_ONE, N_SLOW, N_SPAWN, SUM, Table

T = Table("coproc")
add = T.add

ECHO = "coproc C { while IFS= read -r l; do printf '%s\\n' \"$l\"; done; }"
CLOSE = "exec {C[1]}>&-; wait $p"

# Per-iteration life cycle.
add("spawn_wait", "spawn a trivial named coproc and wait", "coproc C { read -r _; }; p=$!; " + CLOSE + "; r=$?", "", "echo $r", N_SLOW)
add("spawn_unnamed", "spawn an unnamed coproc and wait", "coproc { read -r _; }; p=$!; exec {COPROC[1]}>&-; wait $p; r=$?", "", "echo $r", N_SLOW)
add("spawn_simple", "simple-command coproc", "coproc cat; p=$!; echo hi >&${COPROC[1]}; read -r x <&${COPROC[0]}; exec {COPROC[1]}>&-; wait $p", "", "echo $x")
add("spawn_subshell", "coproc NAME ( list )", "coproc C ( read -r a; echo \"<$a>\"; read -r _ ); p=$!; echo hi >&${C[1]}; read -r x <&${C[0]}; " + CLOSE, "", "echo \"$x\"", N_SLOW)
add("spawn_func", "coproc running a function", "coproc C { w; }; p=$!; echo 21 >&${C[1]}; read -r x <&${C[0]}; " + CLOSE,
    "w() { local n; while read -r n; do echo $((n*2)); done; }", "echo $x", N_SLOW)
add("spawn_while", "coproc NAME while ...", "coproc C while read -r a; do echo $a$a; done; p=$!; echo z >&${C[1]}; read -r x <&${C[0]}; " + CLOSE, "", "echo $x", N_SLOW)
add("spawn_redirect", "coproc with its own stderr redirect", "coproc C { read -r a; echo \"$a\" >&2; } 2>s/out; p=$!; echo hi >&${C[1]}; wait $p", "", "cat s/out", N_SLOW)
add("spawn_status", "exit status through wait", "coproc C { read -r _; exit 9; }; p=$!; " + CLOSE + "; r=$?", "", "echo $r", N_SLOW)
add("spawn_kill", "TERM a coproc", "coproc C { read -r _; }; p=$!; kill -TERM $p; wait $p 2>/dev/null; r=$?", "", "echo $r", N_SLOW, extra=("cap:posix-signals",))
add("spawn_pid_var", "C_PID matches $!", "coproc C { read -r _; }; p=$!; [ \"$C_PID\" = $p ]; r=$?; " + CLOSE, "", "echo $r", N_SLOW)
add("spawn_fd_vars", "both fds allocated above 9", "coproc C { read -r _; }; p=$!; r=$(( ${#C[@]} == 2 && C[0] > 9 && C[1] > 9 )); " + CLOSE, "", "echo $r", N_SLOW)
add("close_both", "close both ends, then wait", "coproc C { read -r _; }; p=$!; exec {C[0]}<&- {C[1]}>&-; wait $p; r=$?", "", "echo $r", N_SLOW)
add("close_dup", "move fds with exec 3>&N-", "coproc C { read -r a; echo $a; read -r _; }; p=$!; exec 3>&${C[1]}- 4<&${C[0]}-; echo hi >&3; read -r x <&4; exec 3>&- 4<&-; wait $p", "", "echo $x", N_SLOW)
add("eof_drain", "send, close, read reply to EOF", "coproc C { mapfile -t a; echo ${#a[@]}; }; p=$!; exec 4<&${C[0]}; printf '1\\n2\\n3\\n' >&${C[1]}; exec {C[1]}>&-; read -r x <&4; exec 4<&-; wait $p", "", "echo $x", N_SLOW)
add("two_seq", "two coprocs one after the other",
    "for k in 1 2; do coproc C { read -r a; echo $a; read -r _; }; p=$!; echo $k >&${C[1]}; read -r x <&${C[0]}; " + CLOSE + "; done", "", "echo $x", N_SLOW)
for tool, cmd in (("cat", "cat"), ("sed", "sed -u s/h/H/"), ("grep", "grep --line-buffered h")):
    add("spawn_ext_" + tool, "external worker per iteration: " + tool,
        "coproc C { %s; }; p=$!; echo hi >&${C[1]}; read -r x <&${C[0]}; " % cmd + CLOSE, "", "echo $x")

# Round trips per spawn.
for n, it in ((1, N_SLOW), (10, N_SLOW), (100, 100), (1000, N_BULK)):
    add("rounds_%d" % n, "spawn, %d echo round trips, close" % n,
        ECHO + "; p=$!; for ((j=0;j<%d;j++)); do echo m$j >&${C[1]}; read -r x <&${C[0]}; done; " % n + CLOSE, "", "echo $x", it)

# One coproc for the whole loop: the round trip alone.
PEPI = "exec {C[1]}>&-; wait $p; echo \"$r ${#x}\""
for name, setup in (("builtin", ECHO), ("cat", "coproc C { cat; }"), ("sed", "coproc C { sed -u s/a/b/; }")):
    for sn, n in (("16b", 16), ("4kb", 4000)):
        add("live_%s_%s" % (name, sn), "round trip to a live %s worker, %s line" % (name, sn),
            "printf '%s\\n' \"$m\" >&${C[1]}; IFS= read -r x <&${C[0]}; r=$?",
            setup + "\np=$!\nprintf -v m '%%0%dd' 7" % n, PEPI, N if sn == "16b" else 200, extra=("persistent",))
add("live_arith", "live arithmetic server", "echo \"$((__bs_i%7)) 5\" >&${C[1]}; read -r x <&${C[0]}; [ $x = $((__bs_i%7+5)) ]; r=$?",
    "coproc C { while read -r a b; do echo $((a+b)); done; }\np=$!", "exec {C[1]}>&-; wait $p; echo $r", N, extra=("persistent",))
add("live_kv", "live key/value lookup server", "echo k$((__bs_i%3)) >&${C[1]}; read -r x <&${C[0]}; r=${x%-*}",
    "coproc C { declare -A m=([k0]=v-0 [k1]=v-1 [k2]=v-2); while read -r k; do echo ${m[$k]}; done; }\np=$!", "exec {C[1]}>&-; wait $p; echo $r", N, extra=("persistent",))
add("live_multiline", "reply of 10 lines with an end marker",
    "echo go >&${C[1]}; n=0; while read -r x <&${C[0]} && [ $x != . ]; do n=$((n+1)); done",
    "coproc C { while read -r _; do for i in 0 1 2 3 4 5 6 7 8 9 .; do echo $i; done; done; }\np=$!", "exec {C[1]}>&-; wait $p; echo $n", 2000, extra=("persistent",))
add("live_read_u", "read -u on the coproc fd", "echo a b >&${C[1]}; read -r -u ${C[0]} x y; r=$y$x", ECHO + "\np=$!", "exec {C[1]}>&-; wait $p; echo $r", N, extra=("persistent",))
add("live_read_t", "read -t 5 on the coproc fd", "echo a >&${C[1]}; read -r -t 5 x <&${C[0]}; r=$?", ECHO + "\np=$!", "exec {C[1]}>&-; wait $p; echo $r$x", N, extra=("persistent",))
add("live_static_fd", "round trip through dup'ed fixed fds", "echo a >&4; read -r x <&3", ECHO + "\np=$!\nexec 3<&${C[0]}- 4>&${C[1]}-", "exec 4>&- 3<&-; wait $p; echo $x", N, extra=("persistent",))

# Bulk transfer.
for sn, f, it in (("100l", "l100.txt", N_SPAWN), ("1mb", "m1.txt", N_BULK)):
    add("feed_" + sn, "parent writes, coproc digests, " + sn, "coproc C { cksum >s/out; }; p=$!; cat %s >&${C[1]}; " % f + CLOSE, "", "cat s/out", it)
    add("feed_builtin_" + sn, "parent printf, coproc digests, " + sn, "coproc C { cksum >s/out; }; p=$!; printf '%s\\n' \"$d\" >&${C[1]}; " + CLOSE, "d=$(<%s)" % f, "cat s/out", it)
    add("drain_" + sn, "coproc produces, parent reads to EOF, " + sn,
        "coproc C { read -r _; cat %s; }; p=$!; exec 3<&${C[0]}; echo go >&${C[1]}; cat <&3 >s/out; exec 3<&-; wait $p" % f, "", SUM, it)
    add("through_" + sn, "background writer, parent reader, " + sn,
        "coproc C { tr a-z A-Z; }; p=$!; exec 3<&${C[0]}- 4>&${C[1]}-; cat %s >&4 & q=$!; exec 4>&-; cat <&3 >s/out; exec 3<&-; wait $q $p" % f, "", SUM, it)
for sn, f, it in (("100l", "l100.txt", N_SPAWN), ("10kl", "l10k.txt", N_BULK)):
    add("drain_mapfile_" + sn, "coproc produces, parent mapfile, " + sn,
        "coproc C { read -r _; cat %s; }; p=$!; exec 3<&${C[0]}; echo go >&${C[1]}; mapfile -t a <&3; exec 3<&-; wait $p" % f, "", "echo ${#a[@]}", it if it > N_BULK else N_ONE)


def cases() -> list:
    return T.cases()
