"""Redirection matrix: operators, fd management,
compound-command redirects, here-documents and here-strings by size.
Real files on purpose: the present cases nearly all target /dev/null."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_FILE, N_SPAWN, SUM, Table

T = Table("redir")
add = T.add
CAT = "cat s/out"

# Operator x payload, builtin writer.
D = "d=$(<%s)"
SIZES = (("100l", "l100.txt", N_FILE), ("1mb", "m1.txt", 10))
for op, name in ((">", "out"), ("&>", "both"), (">|", "clobber")):
    for sn, f, it in SIZES:
        add("%s_%s" % (name, sn), "printf %sfile, %s" % (op, sn), "printf '%%s\\n' \"$d\" %ss/out" % op, D % f, SUM, it)
for sn, f, it in SIZES:
    add("append_" + sn, "truncate then two appends, " + sn,
        ": >s/out; printf '%s\\n' \"$d\" >>s/out; printf '%s\\n' \"$d\" >>s/out", D % f, SUM, it)
    add("slurp_" + sn, "x=$(<file), " + sn, "x=$(<%s)" % f, "", "echo ${#x}", it)
    add("err_" + sn, "group stderr 2>file, " + sn, "{ printf '%s\\n' \"$d\" >&2; } 2>s/out", D % f, SUM, it)

# Small-write operator shapes.
add("echo_out", "echo >file", "echo x >s/out", "", CAT, N_FILE)
add("truncate", ": >file", ": >s/out", "", "wc -c <s/out", N_FILE)
add("bare_truncate", ">file with no command", ">s/out", "", "wc -c <s/out", N_FILE)
add("append_both", "&>>file", ">s/out; { echo o; echo e >&2; } &>>s/out", "", CAT, N_FILE)
add("out_then_dup", ">file 2>&1", "{ echo o; echo e >&2; } >s/out 2>&1", "", CAT, N_FILE)
add("dup_then_out", "2>&1 >file order", "{ { echo o; echo e >&2; } 2>&1 >s/out; } >s/e", "", "cat s/out s/e", N_FILE)
add("split", ">a 2>b", "{ echo o; echo e >&2; } >s/out 2>s/e", "", "cat s/out s/e", N_FILE)
add("swap", "swap stdout and stderr 3>&1 1>&2 2>&3 3>&-", "{ { echo o; echo e >&2; } 3>&1 1>&2 2>&3 3>&-; } >s/out 2>s/e", "", "cat s/out s/e", N_FILE)
add("readwrite", "<>file read then write", "echo abc >s/out; { read -r x; echo def; } <>s/out >&0", "", CAT + "; echo $x", N_FILE)
add("var_target", "target from an expansion", "echo x >\"$dir/${n}ut\"", "dir=s n=o", CAT, N_FILE)
add("five_redirs", "five redirects on one command", "echo x 3>s/3 4>s/4 5>s/5 <l100.txt >s/out", "", CAT, N_FILE)
add("close_stderr", "2>&-", "{ echo o; echo e >&2; } 2>&- >s/out; r=$?", "", CAT + "; echo $r", N_FILE)

# Error paths.
add("missing_in", "< missing file", "read -r x 2>/dev/null <nofile; r=$?", "", "echo $r", N_FILE)
add("missing_dir", "> missing directory", "{ echo x >nodir/f; } 2>/dev/null; r=$?", "", "echo $r", N_FILE)
add("noclobber", "> existing file under set -C", "{ echo new >l100.txt; } 2>/dev/null; r=$?", "set -C", "echo $r", N_FILE)
add("bad_fd", ">&9 not open", "{ echo x >&9; } 2>/dev/null; r=$?", "", "echo $r", N_FILE)

# Descriptor management (census head 10: exec N>file / N>&-).
add("exec_out_close", "exec 3>file; write; exec 3>&-", "exec 3>s/out; echo x >&3; exec 3>&-", "", CAT, N_FILE)
add("exec_in_close", "exec 3<file; read; exec 3<&-", "exec 3<l100.txt; read -r x <&3; exec 3<&-", "", "echo $x", N_FILE)
add("exec_varfd", "exec {fd}>file; exec {fd}>&-", "exec {fd}>s/out; echo x >&$fd; exec {fd}>&-", "", CAT, N_FILE)
add("exec_save_restore", "save, redirect and restore stdout", "exec 3>&1 >s/out; echo x; exec >&3 3>&-", "", CAT, N_FILE)
add("exec_dup_move", "exec 4>&3- (move)", "exec 3>s/out; exec 4>&3-; echo x >&4; exec 4>&-", "", CAT, N_FILE)
add("exec_multi", "exec opening three fds at once", "exec 3>s/a 4>s/b 5<l100.txt; read -r x <&5; echo $x >&3; echo b >&4; exec 3>&- 4>&- 5<&-", "", "cat s/a s/b", N_FILE)
add("fd_reuse", "write to an fd held open by the loop", "echo x >&3", "exec 3>/dev/null", "exec 3>&-; echo done", 10000, ("persistent",))
add("dup_out", "echo >&2 dup only", "{ echo x >&2; } 2>&3", "exec 3>/dev/null", "exec 3>&-; echo done", 10000, ("persistent",))
for name, body in (("reopen", "for ((j=0;j<100;j++)); do echo $j >>s/out; done"),
                   ("held", "exec 3>>s/out; for ((j=0;j<100;j++)); do echo $j >&3; done; exec 3>&-"),
                   ("loop", "for ((j=0;j<100;j++)); do echo $j; done >s/out")):
    add("100w_" + name, "100 writes, file %s" % {"reopen": "reopened each time", "held": "held by exec", "loop": "opened once by the loop"}[name],
        ": >s/out; " + body, "", SUM, 50)

# Compound commands.
add("group", "{ list; } >file", "{ echo a; echo b; } >s/out", "", CAT, N_FILE)
add("subshell", "( list ) >file", "( echo a; echo b ) >s/out", "", CAT, 200)
add("if", "if ... fi >file", "if :; then echo a; fi >s/out", "", CAT, N_FILE)
add("case", "case ... esac >file", "case x in x) echo a;; esac >s/out", "", CAT, N_FILE)
add("func_call", "function call >file", "f >s/out", "f() { echo a; echo b; }", CAT, N_FILE)
add("func_def", "redirect attached to the definition", "f", "f() { echo a; echo b; } >s/out", CAT, N_FILE)
for sn, f, it in (("100l", "l100.txt", 100), ("10kl", "l10k.txt", N_BULK)):
    add("while_in_out_" + sn, "while read; done <in >out, " + sn, "while IFS= read -r l; do printf '%%s\\n' \"$l\"; done <%s >s/out" % f, "", SUM, it)

# Here-documents: builtin reader, so only the shell's own cost is timed.
def _lines(n, tail):
    return "".join("line %d of the document%s\n" % (i, tail) for i in range(n))


for n, it in ((1, N_FILE), (100, 500), (2000, 30)):
    add("heredoc_lit_%d" % n, "quoted here-document, %d lines" % n, "{ mapfile -t a; } <<'E'\n%sE" % _lines(n, " $x"), "", "echo ${#a[@]} \"${a[@]: -1}\"", it)
    add("heredoc_exp_%d" % n, "expanding here-document, %d lines" % n, "{ mapfile -t a; } <<E\n%sE" % _lines(n, " $v ${#v}"), "v=val", "echo ${#a[@]} \"${a[@]: -1}\"", it)
add("heredoc_tabs", "<<- with tab stripping", "{ mapfile -t a; } <<-E\n\t\tone $v\n\ttwo\n\tE", "v=1", "echo \"${a[@]}\"", N_FILE)
add("heredoc_1mb_ext", "here-document expanding to ~1 MB, external reader", "cat <<E >s/out\n$d\nE", D % "m1.txt", SUM, 2)
add("heredoc_two", "two here-documents on one command", "{ read -r x; read -r y <&3; } <<A 3<<B\nin $v\nA\nthree\nB", "v=1", "echo $x $y", N_FILE)
# Here-strings on both sides of the pipe-capacity limit.
for sn, n, it in (("16b", 16, N_FILE), ("4kb", 4000, 200), ("60kb", 60000, 20), ("100kb", 100000, 20), ("1mb", 1000000, 2)):
    add("herestring_" + sn, "<<< %s string" % sn, "{ mapfile a; } <<<\"$v\"", "printf -v v '%%0%dd' 7" % n, "echo ${#a[@]} ${#a[0]}", it)


def cases() -> list:
    return T.cases()
