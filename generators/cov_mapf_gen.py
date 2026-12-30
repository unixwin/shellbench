"""mapfile/readarray: option x source at 100 and 10000
lines. The digest covers every index and element."""

from __future__ import annotations

from generators.cov_common import N_BULK, N_FILE, N_ONE, Table

T = Table("mapf")
add = T.add
DIG = "echo ${#a[@]} $n; printf '%s\\n' \"${!a[@]}\" \"${a[@]}\" | cksum"
CB = "cb() { n=$((n+1)); }"

OPTS = (
    ("t", "-t", ""),
    ("keep", "", ""),
    ("d", "-t -d ' '", ""),
    ("d_nul", "-t -d ''", ""),
    ("n10", "-t -n 10", ""),
    ("s", "-t -s 50", ""),
    ("O", "-t -O 5", ""),
    ("n_s_O", "-t -n 20 -s 30 -O 7", ""),
    ("C1", "-t -C cb -c 1", CB),
    ("C100", "-t -C cb -c 100", CB),
)
SIZES = (("100l", "l100.txt", 200), ("10kl", "l10k.txt", N_BULK))
for oname, opts, setup in OPTS:
    for sn, f, it in SIZES:
        reset = "n=0; a=(); " if setup or "-O" in opts else ""
        cmd = ("mapfile %s a" % opts).replace("  ", " ")
        add("file_%s_%s" % (oname, sn), "%s <file, %s" % (cmd, sn), "%s%s <%s" % (reset, cmd, f), setup, DIG, N_ONE if oname == "C1" and it <= N_BULK else it)
        add("psub_%s_%s" % (oname, sn), "%s < <(cat), %s" % (cmd, sn), "%s%s < <(cat %s)" % (reset, cmd, f), setup, DIG, 50 if it > N_BULK else it if oname == "n10" else N_ONE)

for sn, f, it in SIZES:
    add("herestring_" + sn, "mapfile -t <<<\"$d\", " + sn, "mapfile -t a <<<\"$d\"", "d=$(<%s)" % f, DIG, it)
    add("lastpipe_" + sn, "cat | mapfile under lastpipe, " + sn, "cat %s | mapfile -t a" % f, "shopt -s lastpipe", DIG, 50 if it > N_BULK else N_ONE)
    add("consume_" + sn, "mapfile then for over the elements, " + sn, "mapfile -t a <%s; n=0; for l in \"${a[@]}\"; do n=$((n+${#l})); done" % f, "", DIG, it if it < 100 else 100)
    add("roundtrip_" + sn, "mapfile then printf back to a file, " + sn, "mapfile -t a <%s; printf '%%s\\n' \"${a[@]}\" >s/out" % f, "", "cksum <s/out", it)

NUL = "".join("p/f %d\0" % i for i in range(100))
add("u", "-u N, fd opened per iteration", "exec 4<l100.txt; mapfile -t -u 4 a; exec 4<&-", "", DIG, 500)
add("batch_u", "-n 25 four times from one fd", "a=(); exec 4<l100.txt; for o in 0 25 50 75; do mapfile -t -n 25 -O $o -u 4 a; done; exec 4<&-", "", DIG, 300)
add("default_name", "default MAPFILE array", "mapfile -t <l100.txt", "", "echo ${#MAPFILE[@]} \"${MAPFILE[99]}\"", 500)
add("readarray", "readarray spelling", "readarray -t a <l100.txt", "", DIG, 500)
add("append_O", "-O ${#a[@]} append", "a=(x y); mapfile -t -O ${#a[@]} a <l100.txt", "", DIG, 500)
add("empty", "empty input", "mapfile -t a </dev/null", "", "echo ${#a[@]}", N_FILE)
add("nul_records", "NUL records, find -print0 style", "mapfile -t -d '' a <nul.txt", "", DIG, 500, files=(("nul.txt", NUL),))
add("blank_lines", "input of 100 empty lines", "mapfile -t a <blank.txt", "", DIG, 500, files=(("blank.txt", "\n" * 100),))
add("no_final_nl", "last line without newline", "mapfile a <part.txt", "", DIG, 500, files=(("part.txt", "one\ntwo\nthree"),))
add("one_long_line", "a single ~1 MB line", "mapfile -t a <long.txt", "", "echo ${#a[@]} ${#a[0]}", N_BULK, files=(("long.txt", "x" * 1000000 + "\n"),))
add("callback_args", "-C callback using index and line", "n=0; a=(); mapfile -t -C cb -c 10 a <l100.txt", "cb() { n=$((n+$1+${#2})); }", DIG, 300)
add("local", "into a local array inside a function", "f <l100.txt", "f() { local -a b; mapfile -t b; n=${#b[@]}; }", "echo $n", 500)


def cases() -> list:
    return T.cases()
