"""Pipelines: stage count x stage kind x payload, plus
status, consumer, grouping and early-exit shapes."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_ONE, N_SLOW, N_SPAWN, SUM, Table

T = Table("pipe")
add = T.add

# p: a builtin-only pass-through stage that moves the payload in bulk.
P = "p() { local v; v=$(</dev/stdin); printf '%s\\n' \"$v\"; }"
SIZES = (("100l", "l100.txt", 1), ("1mb", "m1.txt", 0))

STAGES = {
    "builtin": (("printf '%s\\n' \"$d\"", "p"),
                ("printf '%s\\n' \"$d\"", "p", "p"),
                ("printf '%s\\n' \"$d\"", "p", "p", "p", "p")),
    "external": (("cat {f}", "tr a-z A-Z"),
                 ("cat {f}", "tr a-z A-Z", "sort"),
                 ("cat {f}", "tr a-z A-Z", "grep -v ZZZ", "sort", "uniq")),
    "mixed": (("printf '%s\\n' \"$d\"", "tr a-z A-Z"),
              ("printf '%s\\n' \"$d\"", "grep line", "p"),
              ("printf '%s\\n' \"$d\"", "tr a-z A-Z", "p", "sort", "p")),
}
for kind, ladders in STAGES.items():
    for stages in ladders:
        for sname, f, small in SIZES:
            setup = "" if kind == "external" else "%s\nd=$(<%s)" % (P, f)
            add("%d%s_%s" % (len(stages), kind, sname),
                "%d-stage %s pipeline, %s" % (len(stages), kind, sname),
                " | ".join(stages).replace("{f}", f) + " >s/out",
                setup, SUM, N_SPAWN if small else N_BULK)

# Line-at-a-time consumers.
for sname, f, it in (("100l", "l100.txt", N_SPAWN), ("10kl", "l10k.txt", N_BULK)):
    add("while_read_" + sname, "cat | while read, " + sname,
        "cat %s | { n=0; while IFS= read -r l; do n=$((n+${#l})); done; echo $n; } >s/out" % f,
        "", "cat s/out", it if it > N_BULK else N_ONE)
    add("while_read_lastpipe_" + sname, "cat | while read under lastpipe, " + sname,
        "n=0; cat %s | while IFS= read -r l; do n=$((n+${#l})); done" % f,
        "shopt -s lastpipe", "echo $n", it if it > N_BULK else N_ONE)
    add("loop_producer_" + sname, "for loop with printf | cat, " + sname,
        "for ((i=0;i<%s;i++)); do printf 'row %%d\\n' $i; done | cat >s/out"
        % ("100" if it == N_SPAWN else "10000"), "", SUM, it)
    add("while_rewrite_" + sname, "while read ... printf | cat (loop in the middle), " + sname,
        "cat %s | while read -r a b c; do printf '%%s:%%s\\n' \"$b\" \"$a\"; done | cat >s/out" % f,
        "", SUM, it if it > N_BULK else N_ONE)
    add("uniq_count_" + sname, "cut | sort | uniq -c | sort -rn, " + sname,
        "cut -d' ' -f8 %s | sort | uniq -c | sort -k1,1rn -k2 >s/out" % f, "", SUM, it)
    add("capture_" + sname, "x=$(cat | grep | tail -n 1), " + sname,
        "x=$(cat %s | grep line | tail -n 1)" % f, "", "echo \"$x\"", it)
    add("grep_wc_" + sname, "grep | wc -l, " + sname,
        "grep 7 %s | wc -l >s/out" % f, "", "cat s/out", it)
    add("sed_awk_" + sname, "sed | awk column sum, " + sname,
        "sed 's/lorem//' %s | awk '{ t += $NF } END { print t }' >s/out" % f, "", "cat s/out", it)

# Status collection.
add("status_array", "PIPESTATUS from three failing stages",
    "( exit 1 ) | ( exit 2 ) | ( exit 3 ); st=\"${PIPESTATUS[*]}\"", "", "echo \"$st\"",
    N_SLOW)
add("pipefail", "false | : under pipefail", "false | :; r=$?", "set -o pipefail", "echo $r", N_SLOW)
add("negate", "! true | false", "! true | false; r=$?", "", "echo $r", N_SLOW)
add("if_grep_q", "if echo | grep -q", "if echo \"$v\" | grep -q wor; then r=yes; else r=no; fi",
    "v='hello world'", "echo $r")
add("and_or_chain", "a | b && c | d", "echo x | grep -q x && echo y | grep -q z || r=else",
    "", "echo $r")

# Grouping and redirection inside stages.
add("group_stage", "{ ...; } | { ...; }", "{ echo a; echo b; } | { read -r x; read -r y; echo $y$x; } >s/out",
    "", "cat s/out", N_SLOW)
add("subshell_stage", "( ... ) | ( ... )", "( echo a; echo b ) | ( read -r x; echo $x ) >s/out",
    "", "cat s/out", N_SLOW)
add("func_stage", "function | function", "g | h >s/out",
    "g() { printf '%s\\n' a b c; }\nh() { local l; while read -r l; do echo \"<$l>\"; done; }",
    "cat s/out", N_SLOW)
add("stderr_merge", "|& with stderr only", "{ echo e >&2; } |& { read -r x; echo \"got $x\"; } >s/out",
    "", "cat s/out", N_SLOW)
add("stage_redirs", "each stage with its own redirect",
    "{ echo a; echo b >&2; } 2>s/err | cat >s/out", "", "cat s/out s/err")
add("nested", "pipeline inside a pipeline stage", "{ echo b; echo a; } | { sort | cat; } >s/out", "", "cat s/out")
add("heredoc_feed", "cat <<E | tr", "cat <<E | tr a-z A-Z >s/out\nname=$v\nplain\nE", "v=val", "cat s/out")
add("tee_split", "echo | tee file | cat", "echo data | tee s/copy | cat >s/out", "", "cat s/copy s/out")
add("env_prefix_stage", "V=1 cmd in a middle stage", "echo x | V=7 sh -c 'read a; echo $a$V' | cat >s/out",
    "", "cat s/out")
add("case_in_stage", "echo | while case", "printf '%s\\n' k=1 '#c' j=2 | while read -r l; do case $l in '#'*) ;; *=*) echo ${l%%=*};; esac; done >s/out",
    "", "cat s/out", N_SLOW)

# Early-exit consumers: producer killed by SIGPIPE.
add("sigpipe_builtin", "infinite builtin producer | read one", "while :; do echo y; done 2>/dev/null | { read -r x; echo $x; } >s/out",
    "", "cat s/out", N_SLOW)
add("sigpipe_yes_head", "yes | head -n 1", "yes | head -n 1 >s/out; st=\"${PIPESTATUS[*]}\"", "",
    "cat s/out; echo \"$st\"")
add("sigpipe_head_1mb", "cat 1 MB | head -n 1", "cat m1.txt | head -n 1 >s/out", "", "cat s/out")

# Depth.
add("depth10_colon", "ten-stage builtin pipeline, no payload", ": | : | : | : | : | : | : | : | : | :; r=$?", "", "echo $r", 60)
add("depth10_cat", "ten-stage cat pipeline", "echo x | cat | cat | cat | cat | cat | cat | cat | cat | cat >s/out",
    "", "cat s/out", 50)


def cases() -> list:
    return T.cases()
