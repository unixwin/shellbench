"""External command execution: lookup, argv size,
environment, redirections, status paths, script fallbacks."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_SPAWN, SUM, Table

T = Table("ext")
add = T.add
R = "r=$?"
ER = "echo $r"

# Lookup.
add("abs_true", "absolute path, no args", "/bin/true; " + R, "", ER)
add("path_hashed", "bare name through the hash table", "uname >s/out", "", SUM)
add("path_rehash", "bare name, hash -r each time", "hash -r; uname >s/out", "", SUM)
add("path_long_miss", "bare name behind 50 missing PATH dirs, unhashed",
    "hash -r; uname >s/out", "for ((i=0;i<50;i++)); do pre+=/nonexistent/d$i:; done\nPATH=$pre$PATH", SUM)
add("path_prefix", "PATH=... cmd", "PATH=/usr/bin:/bin uname >s/out", "", SUM)
add("command_cat", "command cat", "command cat l100.txt >s/out", "", SUM)
add("backslash", "\\cat (alias bypass)", "\\cat l100.txt >s/out", "", SUM)
add("var_name", "command name from a variable", "$c l100.txt >s/out", "c=cat", SUM)
add("array_cmd", "\"${cmd[@]}\"", "\"${cmd[@]}\" >s/out", "cmd=(head -n 3 l100.txt)", SUM)
add("rel_path", "./script with #!/bin/sh", "./t.sh a b >s/out", "chmod +x t.sh", "cat s/out",
    files=(("t.sh", "#!/bin/sh\necho \"$# $1\"\n"),))
add("no_shebang", "./script without #! (ENOEXEC fallback)", "./n.sh a b >s/out", "chmod +x n.sh", "cat s/out",
    files=(("n.sh", "echo \"$# $1\"\n"),))
add("sh_c", "sh -c with args", "sh -c 'echo $1-$2' sh a b >s/out", "", "cat s/out")

# argv size.
for n in (1, 10, 100, 1000):
    add("args_%d" % n, "%d arguments" % n, "/bin/echo \"${a[@]}\" >s/out", "a=({1..%d})" % n, SUM)
for name, n in (("1k", 1000), ("100k", 100000)):
    add("longarg_" + name, "one %s-byte argument" % name, "/bin/echo \"$a\" >s/out",
        "printf -v a '%%%ds' x" % n, SUM)
add("glob_args", "glob expanding to 100 file args", "/bin/echo g/* >s/out",
    "mkdir -p g\nfor ((i=0;i<100;i++)); do : >g/f$i; done", SUM + "\nrm -rf g")

# Environment.
add("env_1", "one assignment prefix", "A=1 /usr/bin/env >s/env; grep '^A=' s/env >s/out", "", "cat s/out")
add("env_5", "five assignment prefixes", "A=1 B=2 C=3 D=4 E=5 sh -c 'echo $A$B$C$D$E' >s/out", "", "cat s/out")
add("env_expand", "prefix value from expansions", "A=$v/${v#h} B=$((3*4)) sh -c 'echo $A$B' >s/out", "v=hello", "cat s/out")
add("env_restore", "prefix does not leak", "A=tmp sh -c 'echo $A' >s/out; r=$A", "A=keep", "cat s/out; echo $r")
for n in (100, 1000):
    add("exported_%d" % n, "%d exported variables" % n, "/bin/true; " + R,
        "for ((i=0;i<%d;i++)); do export \"EV$i=value-$i\"; done" % n, "env | grep -c '^EV'")
add("export_dirty", "export changed before each spawn", "export DV=$((__bs_i%2)); sh -c 'echo ${DV:+set}' >s/out", "", "cat s/out")
add("env_i", "env -i cmd", "env -i A=1 /usr/bin/env >s/out", "", "cat s/out")

# Redirections on the external command.
add("out", "cmd >file", "/bin/echo x >s/out", "", "cat s/out")
add("append", "cmd >>file twice", ": >s/out; /bin/echo x >>s/out; /bin/echo y >>s/out", "", "cat s/out")
add("in_out_100l", "cmd <in >out, 100 lines", "cat <l100.txt >s/out", "", SUM)
add("in_out_1mb", "cmd <in >out, ~1 MB", "cat <m1.txt >s/out", "", SUM, 100)
add("err", "cmd 2>file", "sh -c 'echo e >&2' 2>s/out", "", "cat s/out")
add("err_dup", "cmd >file 2>&1", "sh -c 'echo o; echo e >&2' >s/out 2>&1", "", "cat s/out")
add("both", "cmd &>file", "sh -c 'echo o; echo e >&2' &>s/out", "", "cat s/out")
add("heredoc", "cmd <<E with expansion", "cat <<E >s/out\nkey=$v\nE", "v=1", "cat s/out")
add("herestring", "cmd <<< \"$v\"", "cat <<< \"$v\" >s/out", "v='a b'", "cat s/out")
add("fd3_inherit", "child reads inherited fd 3", "sh -c 'read x <&3; echo $x' 3<l100.txt >s/out", "", "cat s/out")
add("env_and_redirs", "prefix + three redirects", "A=1 sh -c 'read x; echo $A$x; echo e >&2' <l100.txt >s/out 2>s/err",
    "", "cat s/out s/err")

# Status paths.
add("status_3", "child exits 3", "sh -c 'exit 3'; " + R, "", ER)
add("signal_143", "child kills itself with TERM", "sh -c 'kill -TERM $$' 2>/dev/null; " + R, "", ER, extra=("cap:posix-signals",))
add("not_found_127", "command not found", "nonexistent_cov_cmd 2>/dev/null; " + R, "", ER)
add("not_exec_126", "permission denied", "./l100.txt 2>/dev/null; " + R, "", ER)
add("if_and", "if ext && ext", "if /bin/true && ! /bin/false; then r=ok; fi", "", ER)

# Contexts.
add("exec_subshell", "( exec cmd )", "( exec cat l100.txt >s/out )", "", SUM)
add("exec_subshell_env", "( exec with prefix and redirects )", "( A=5 exec sh -c 'echo $A' >s/out 2>&1 )", "", "cat s/out")
add("exec_a", "( exec -a name )", "( exec -a myname sh -c 'echo ok' >s/out )", "", "cat s/out")
add("cd_subshell", "( cd dir && cmd )", "( cd d && ls >../s/out )", "mkdir -p d; : >d/one; : >d/two", "cat s/out; rm -rf d")
add("comsub", "x=$(ext)", "x=$(basename /a/b/c.txt .txt)", "", "echo $x")
add("comsub_1mb", "x=$(cat 1 MB)", "x=$(cat m1.txt)", "", "echo ${#x}", N_BULK)
add("in_function", "wrapper function forwarding \"$@\"", "w head -n 2 l100.txt >s/out", "w() { local rc; \"$@\"; rc=$?; return $rc; }", "cat s/out")
add("sequence_3", "three different externals", "basename /a/b >s/a; dirname /a/b >s/b; uname >s/c", "", "cat s/a s/b s/c")
add("xargs", "xargs -n 50 fan-out", "xargs -n 50 echo <w.txt >s/out", "", SUM,
    files=(("w.txt", "@gen:path:200"),))
add("make_dirs", "mkdir + touch + rm per iteration", "mkdir s/w; touch s/w/f; r=$(ls s/w); rm -r s/w", "", ER)


def cases() -> list:
    return T.cases()
