"""read: option x source, whole-file loops at 100 and
10000 lines, chunked and per-character reads, IFS shapes."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_FILE, N_ONE, N_SLOW, Table

T = Table("read")
add = T.add

# One call per iteration: option x (file, pipe). rc is part of the digest.
FORMS = (
    ("r", "read -r x", "\"$x\""),
    ("plain", "read x", "\"$x\""),
    ("reply", "read -r", "\"$REPLY\""),
    ("a", "read -ra x", "\"${#x[@]} ${x[2]}\""),
    ("fields3", "read -r x y z", "\"$x/$y/$z\""),
    ("ifs", "IFS=: read -r x y", "\"$x/$y\""),
    ("d", "read -r -d : x", "\"$x\""),
    ("d_nul", "read -r -d '' x", "${#x}"),
    ("n", "read -r -n 5 x", "\"$x\""),
    ("N", "read -r -N 40 x", "${#x}"),
    ("t", "read -r -t 5 x", "\"$x\""),
)
ONE = (("one.txt", "alpha be\\ta gamma:delta epsilon\nsecond line:x\nthird line of the file\n"),)
for name, cmd, show in FORMS:
    add("file_" + name, cmd + " <file", cmd + " <one.txt; r=$?", "", "echo $r " + show, N_FILE, files=ONE)
    add("pipe_" + name, "producer | { %s; }" % cmd, "printf '%%s' \"$d\" | { %s; echo $? %s >s/out; }" % (cmd, show),
        "d=$(<one.txt)", "cat s/out", N_SLOW, files=ONE)
add("u", "read -u N, fd opened per iteration", "exec 4<one.txt; read -r -u 4 x; read -r -u 4 y; exec 4<&-", "", "echo \"$x|$y\"", N_FILE, files=ONE)
add("eof", "read at end of file", "read -r x </dev/null; r=$?", "", "echo $r", N_FILE)
add("array_elem", "read into a[i] and assoc[k]", "read -r 'a[3]' 'm[k]' <<<'v w'", "declare -A m", "echo ${a[3]}${m[k]}", N_FILE)
add("long_line_100b", "one 100-byte line", "read -r x <long.txt", "", "echo ${#x}", N_FILE, files=(("long.txt", "x" * 100 + "\n"),))
add("long_line_100kb", "one 100 KB line", "read -r x <long.txt", "", "echo ${#x}", 50, files=(("long.txt", "x" * 100000 + "\n"),))
add("fields_100", "read -ra with 100 fields", "read -ra x <<<\"$d\"", "d=$(echo {1..100})", "echo ${#x[@]}", 1000)
add("utf8", "read -n 3 under a UTF-8 locale", "read -r -n 3 x <u.txt", "LC_ALL=C.UTF-8", "echo ${#x} $x", N_FILE,
    extra=("cap:utf8-locale",), files=(("u.txt", "\u00e9\u00e8\u4e2dabc\n"),))

# Whole-input loops: loop form x source x line count.
LOOPS = (
    ("r", "while IFS= read -r l; do n=$((n+${#l})); done", "while IFS= read -r"),
    ("fields", "while read -r a b c; do n=$((n+b)); done", "while read -r a b c"),
    ("a", "while read -ra f; do n=$((n+${#f[@]})); done", "while read -ra"),
)
SIZES = (("100l", "l100.txt", 100), ("10kl", "l10k.txt", N_BULK // 2))
for sn, f, it in SIZES:
    for name, loop, title in LOOPS:
        add("loop_%s_file_%s" % (name, sn), "%s <file, %s" % (title, sn), "n=0; %s <%s" % (loop, f), "", "echo $n", it)
        add("loop_%s_pipe_%s" % (name, sn), "cat | %s, %s" % (title, sn), "cat %s | { n=0; %s; echo $n >s/out; }" % (f, loop), "", "cat s/out", it if it > N_BULK else N_ONE)
    add("loop_u_" + sn, "while read -u 3, " + sn, "n=0; exec 3<%s; while IFS= read -r -u 3 l; do n=$((n+${#l})); done; exec 3<&-" % f, "", "echo $n", it)
    k = 100 if sn == "100l" else 10000
    add("loop_nul_" + sn, "while read -d '' over NUL records, " + sn, "n=0; while IFS= read -r -d '' l; do n=$((n+${#l})); done <nul.txt", "", "echo $n", it,
        files=(("nul.txt", "".join("dir/file %d\0" % i for i in range(k))),))
    add("loop_csv_" + sn, "IFS=, read of CSV rows, " + sn, "n=0; while IFS=, read -r id name rest; do n=$((n+id)); done <csv.txt", "", "echo $n $name", it,
        files=(("csv.txt", "@gen:csv:%d" % k),), extra=())
    add("loop_kv_" + sn, "IFS== read of key=value into assoc, " + sn, "declare -A m=(); while IFS== read -r k v; do m[$k]=$v; done <kv.txt", "", "echo ${#m[@]} ${m[key42]}", it,
        files=(("kv.txt", "@gen:kv:%d" % k),))
    add("loop_partial_" + sn, "|| [[ -n $l ]] idiom, no final newline, " + sn, "n=0; while IFS= read -r l || [[ -n $l ]]; do n=$((n+1)); done <part.txt", "", "echo $n", it,
        files=(("part.txt", "\n".join("row %d" % i for i in range(k))),))
    b = 4096 if sn == "10kl" else 256
    add("loop_N_" + sn, "read -N %d chunks, %s" % (b, sn), "n=0; while IFS= read -r -N %d c || [[ -n $c ]]; do n=$((n+${#c})); done <%s" % (b, f), "", "echo $n", it)
add("loop_n1_1kb", "read -n 1 over 1000 characters", "n=0; while IFS= read -r -n 1 c; do n=$((n+1)); done <<<\"$d\"", "printf -v d '%01000d' 7", "echo $n", 30)
add("loop_n1_10kb", "read -n 1 over 10000 characters", "n=0; while IFS= read -r -n 1 c; do n=$((n+1)); done <<<\"$d\"", "printf -v d '%010000d' 7", "echo $n", 5)
add("loop_backslash", "continuation lines without -r", "n=0; while read l; do n=$((n+${#l})); done <bs.txt", "", "echo $n", 100, files=(("bs.txt", "one \\\ntwo\n" * 50),))


def cases() -> list:
    return T.cases()
