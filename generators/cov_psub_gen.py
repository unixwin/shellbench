"""Process substitution: feeding, draining, several at
once, long-lived fds, early-stopping readers. Every >() is waited for via $!.
That only works when the shell itself opens it: for an external command bash
expands >() in the forked child, so $! is not set and wait would race."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_ONE, N_SLOW, N_SPAWN, SUM, Table

T = Table("psub")
add = T.add

PRODUCERS = (
    ("builtin", "printf '%s\\n' \"$d\""),
    ("external", "cat {f}"),
    ("pipeline", "cat {f} | tr a-z A-Z"),
)
CONSUMERS = (
    ("cat", "cat {p} >s/out", SUM),
    ("mapfile", "mapfile -t a < {p}", "printf '%s\\n' \"${#a[@]}\" \"${a[@]: -1}\""),
    ("slurp", "x=$(< {p})", "echo ${#x}"),
)
SIZES = (("100l", "l100.txt", N_SPAWN), ("1mb", "m1.txt", N_BULK))
for pn, prod in PRODUCERS:
    for cn, cons, epi in CONSUMERS:
        # mapfile reads a pipe a byte at a time in bash: 400 KB, not 1 MB.
        for sn, f, it in (SIZES if cn != "mapfile" else (SIZES[0], ("10kl", "l10k.txt", N_ONE))):
            add("%s_%s_%s" % (pn, cn, sn), "%s <(%s producer), %s" % (cn, pn, sn),
                cons.replace("{p}", "<(" + prod.replace("{f}", f) + ")"),
                "d=$(<%s)" % f if pn == "builtin" else "", epi, it)
for sn, f, it in (("100l", "l100.txt", N_SPAWN), ("10kl", "l10k.txt", N_BULK)):
    add("while_read_" + sn, "while read; done < <(cat), " + sn,
        "n=0; while IFS= read -r l; do n=$((n+${#l})); done < <(cat %s)" % f, "", "echo $n", it if it > N_BULK else N_ONE)
    add("diff_two_" + sn, "diff <(sort) <(sort), " + sn,
        "diff <(sort %s) <(sort -r %s | sort); r=$?" % (f, f), "", "echo $r", it)
    add("tee_two_" + sn, "tee into a >() held on fd 3, " + sn,
        "exec 3> >(cksum >s/a); p=$!; tee /dev/fd/3 <%s >s/out; exec 3>&-; wait $p" % f, "", "cat s/a; " + SUM, it)

# Small fixed-cost shapes.
add("read_one", "read -r x < <(echo)", "read -r x < <(echo hi)", "", "echo $x", N_SLOW)
add("read_fields", "read -r a b c < <(printf)", "read -r a b c < <(printf '1 2 3\\n')", "", "echo $c$b$a", N_SLOW)
add("empty", "cat <(:)", "cat <(:) >s/out; r=$?", "", "echo $r; " + SUM)
add("function_producer", "producer is a function", "read -r x < <(g 5)", "g() { local i=$1; echo $((i*2)); }", "echo $x", N_SLOW)
add("loop_producer", "producer is a loop", "mapfile -t a < <(for i in 1 2 3; do echo $i; done)", "", "echo ${a[*]}", N_SLOW)
add("path_text", "expanded word is a /dev/fd or fifo path", "x=$(echo <(:)); [[ $x == /* ]]; r=$?", "", "echo $r", N_SLOW)
add("test_p", "[[ -r <(:) ]]", "[[ -r <(:) ]]; r=$?", "", "echo $r", N_SLOW)
add("func_arg", "function reading $1 from <()", "f <(echo hi)", "f() { read -r x <\"$1\"; }", "echo $x", N_SLOW)
add("source", "source <(echo assignments)", "source <(echo 'sv=42')", "", "echo $sv", N_SLOW)
add("paste_three", "paste of three substitutions", "paste <(echo a) <(echo b) <(echo c) >s/out", "", "cat s/out", 100)
add("comm_sorted", "comm -12 of two sorted lists", "comm -12 <(printf '%s\\n' a b c) <(printf '%s\\n' b c d) >s/out", "", "cat s/out")
add("nested", "cat <(cat <(echo))", "cat <(cat <(echo deep)) >s/out", "", "cat s/out", 100)
add("in_comsub", "x=$(cat <(echo) <(echo))", "x=$(cat <(echo hi) <(echo ho))", "", "echo $x")
add("parallel_read", "two loops' fds read in step", "while read -r a <&3 && read -r b <&4; do r=$a$b; done 3< <(printf '1\\n2\\n') 4< <(printf 'x\\ny\\n')", "", "echo $r", N_SLOW)

# Early stop against an endless producer (census head 9: mapfile -n / -C).
add("early_read", "read one line from endless yes", "read -r x < <(yes 2>/dev/null)", "", "echo $x")
add("early_mapfile_n", "mapfile -n 5 from endless yes", "mapfile -n 5 -t a < <(yes 2>/dev/null)", "", "echo ${#a[@]}")
add("early_head", "head -n 1 <(cat 1 MB)", "head -n 1 <(cat m1.txt 2>/dev/null) >s/out", "", "cat s/out", 100)

# Long-lived descriptors.
add("exec_fd", "exec 3< <(...); read; exec 3<&-", "exec 3< <(printf '1\\n2\\n'); read -r a <&3; read -r b <&3; exec 3<&-", "", "echo $a$b", N_SLOW)
add("exec_varfd", "exec {fd}< <(...)", "exec {fd}< <(echo v); read -r a <&$fd; exec {fd}<&-", "", "echo $a", N_SLOW)
add("exec_out_fd", "exec 3> >(cat); wait", "exec 3> >(cat >s/out); p=$!; echo one >&3; echo two >&3; exec 3>&-; wait $p", "", "cat s/out")

# Output side.
for sn, f, it in SIZES:
    add("out_builtin_" + sn, "printf > >(cat), " + sn, "printf '%s\\n' \"$d\" > >(cat >s/out); wait $!", "d=$(<%s)" % f, SUM, it)
add("out_external", "{ cat file; } > >(tr)", "{ cat l100.txt; } > >(tr a-z A-Z >s/out); wait $!", "", SUM)
add("out_err", "2> >(cat)", "{ echo o; echo e >&2; } >s/o 2> >(cat >s/out); wait $!", "", "cat s/o s/out")
add("out_reader_builtin", "> >(read) builtin on both ends", "echo hi > >(read -r x; echo \"$x\" >s/out); wait $!", "", "cat s/out", N_SLOW)
add("wait_status", "wait $! returns the substitution's status", "read -r x < <(echo hi; exit 7); wait $!; r=$?", "", "echo $r", N_SLOW)
add("out_group", "{ group } > >(sort)", "{ echo b; echo a; } > >(sort >s/out); wait $!", "", "cat s/out")


def cases() -> list:
    return T.cases()
