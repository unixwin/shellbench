"""Issue-acceptance probes: the exact micro-probe shapes the open rubash
performance issues measure, as stable-id cases (category ``probe``).

The hotloop generators cover most of these shapes, but under positional
ids (``hotloop.exp_word_plain_303``), and several of the precise forms the
issues quote (``: >/dev/null``, ``x=hello``, ``: $v``, the while-loop
drivers) are absent there. These rows pin every issue probe to a stable
id so its acceptance bar can be checked run over run, on any platform:

- rubash#4325 (redirect setup): ``: >/dev/null`` <= 8 us/op, and the
  redirect marginal over the same command without a redirect.
- rubash#4324 (word-expansion path): ``x=$v`` <= 4 us/op; every
  ``${...}`` operator's marginal over ``x=$v`` <= 1 us; plus the
  per-command base (``:``, ``x=hello``, ``: $v``) and function call.
- rubash#3232 (micro-op dispatch): test / ``[`` / ``[[`` entry cost,
  readonly/shift/getopts/declare -i, arithmetic command, and the loop
  drivers the issue singles out (``for ((;;))``, ``while ((…))``,
  ``while [ ]``, ``while [[ ]]``, ``while :`` + ``[ ]``, and the
  user-reported printf/((i++)) repro).
- rubash#4350 (#4324 strike C3, child environment): external spawn cost
  at K=0 and K=500 exported variables (the external ``true`` is found on
  PATH via ``type -P``, so no Unix path morphology is assumed).

Bars are slope-method numbers: the issues quote marginal per-op cost from
an N=5000 -> 35000 difference, which is what ``bench.py run --slope``
measures (iters vs iters//7). The bar tables below are data for
``tools/hotspots.py``; they never change how a case runs.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from benchsuite.model import Case  # noqa: E402

N = 10000          # loop kind: autorange scales this toward the target
N_DRIVER = 21000   # script-kind loop drivers: fixed size, slope-capable
N_SPAWN = 100      # external spawn rows (Windows process creation is ms-scale)

# (name, title, setup, body, issues)
LOOP_ROWS = [
    # -- per-command base (rubash#4324 C2, #3232 P0) -------------------------
    # NOTE: a loop body of exactly one bare ':' is special-cased by
    # rubash's arith-for counter fast driver (src/executor/compound_exec/
    # control_flow.rs, for_body_is_bare_colon): the body is not dispatched
    # per iteration, so probe.colon (like hotloop.floor_colon) measures
    # that driver, not a command. colon_arg / colon2 are the dispatched
    # floors -- marginals below are taken over colon_arg.
    ("colon", "bare ':' (fast-driver shape in rubash)", "", ":",
     ("3232", "4324")),
    ("colon_arg", "': x' (dispatched floor)", "", ": x", ("3232", "4324")),
    ("colon2", "':; :' (two dispatched commands)", "", ":; :",
     ("3232", "4324")),
    ("true", "builtin true", "", "true", ("3232",)),
    ("assign_lit", "x=hello (literal assignment)", "", "x=hello", ("4324",)),
    ("assign_var", "x=$v (plain reference)", "v=hello", "x=$v", ("4324",)),
    ("colon_var", ": $v (expansion, no assignment)", "v=hello", ": $v",
     ("4324", "4325")),
    ("echo", "echo x (no redirect)", "", "echo x", ("4325",)),
    # -- redirect setup (rubash#4325) ----------------------------------------
    ("colon_devnull", ": >/dev/null", "", ": >/dev/null", ("4325",)),
    ("echo_devnull", "echo x >/dev/null", "", "echo x >/dev/null", ("4325",)),
    ("colon_devnull_append", ": >>/dev/null", "", ": >>/dev/null", ("4325",)),
    ("colon_stderr_devnull", ": 2>/dev/null", "", ": 2>/dev/null", ("4325",)),
    ("colon_dup", ": 2>&1 (dup only, no open)", "", ": 2>&1", ("4325",)),
    ("colon_file", ": >probe.tmp (real file truncate)", "", ": >probe.tmp",
     ("4325",)),
    ("colon_devnull_var", ": $v >/dev/null (expansion + redirect)", "v=hello",
     ": $v >/dev/null", ("4325", "4324")),
    # -- ${...} operators (rubash#4324 D1) -----------------------------------
    ("op_default", "x=${v:-DEF}", "v=hello", "x=${v:-DEF}", ("4324",)),
    ("op_length", "x=${#v}", "v=hello", "x=${#v}", ("4324",)),
    ("op_trim", "x=${v#h}", "v=hello", "x=${v#h}", ("4324",)),
    ("op_replace", "x=${v/o/0}", "v=hello", "x=${v/o/0}", ("4324",)),
    ("op_substr", "x=${v:1:2}", "v=hello", "x=${v:1:2}", ("4324",)),
    ("op_assign_default", "x=${v:=DEF}", "v=hello", "x=${v:=DEF}", ("4324",)),
    ("op_nested", "x=${u:-${u2:-$v}}", "v=hello", "x=${u:-${u2:-$v}}",
     ("4324",)),
    # -- calls / tests / builtins (rubash#3232, #4324 C4) --------------------
    ("func_call", "f (empty function call)", "f() { :; }", "f", ("4324", "3232")),
    ("test_bracket", "[ $v = hello ]", "v=hello", "[ $v = hello ]", ("3232",)),
    ("test_dbracket", "[[ $v == hello ]]", "v=hello", "[[ $v == hello ]]",
     ("3232",)),
    ("test_builtin", "test $v = hello", "v=hello", "test $v = hello",
     ("3232",)),
    ("arith_cmd", "((n += 1))", "n=0", "((n += 1))", ("3232", "4324")),
    ("readonly_p", "readonly -p NAME", "readonly RO_P=1",
     "readonly -p RO_P >/dev/null", ("3232",)),
    ("shift_reset", "set -- a b c; shift", "", "set -- a b c; shift",
     ("3232",)),
    ("getopts_one", "OPTIND=1; getopts a o", "set -- -a",
     "OPTIND=1; getopts a o", ("3232",)),
    ("declare_i", "declare -i n=1+2", "", "declare -i n=1+2", ("3232", "4324")),
]

# script kind with {iters}: the loop driver itself is the measured op
DRIVER_ROWS = [
    # bare ':' body = rubash's fast-driver shape (see LOOP_ROWS note); the
    # dispatched for((;;)) equivalent is probe.colon_arg (': x' in the
    # harness's own arith-for wrapper)
    ("drv_for_arith", "for ((i=0; i<N; i++)); do :; done (fast-driver shape)",
     "for ((i = 0; i < {iters}; i++)); do :; done\n"),
    ("drv_while_arith", "while ((i < N)); do ((i++)); done",
     "i=0\nwhile ((i < {iters})); do ((i++)); done\n"),
    ("drv_while_test", "while [ $i -lt N ]; do ((i++)); done",
     "i=0\nwhile [ $i -lt {iters} ]; do ((i++)); done\n"),
    ("drv_while_dbracket", "while [[ $i -lt N ]]; do ((i++)); done",
     "i=0\nwhile [[ $i -lt {iters} ]]; do ((i++)); done\n"),
    ("drv_while_colon_test", "while :; do [ $i -ge N ] && break; ((i++)); done",
     "i=0\nwhile :; do [ $i -ge {iters} ] && break; ((i++)); done\n"),
    ("drv_user_repro", "while [ ]; printf %d; ((i++)) (rubash#3232 repro)",
     "i=1\nwhile [ $i -le {iters} ]; do\n    printf '%d\\n' \"$i\"\n"
     "    ((i++))\ndone >/dev/null\n"),
]

SPAWN_SETUP = "T=$(type -P true)"
SPAWN_ROWS = [
    ("spawn_k0", "external true, inherited env only", SPAWN_SETUP),
    ("spawn_k500", "external true, +500 exported vars (rubash#4350)",
     "for ((k = 0; k < 500; k++)); do export BSK$k=v$k; done\n" + SPAWN_SETUP),
]

# Acceptance bars (slope ns/op). Absolute: probe -> (bar_ns, issue).
BARS = {
    "probe.colon_devnull": (8000, "rubash#4325"),
    "probe.assign_var": (4000, "rubash#4324"),
}
# Marginal: probe -> (base probe, bar on probe - base in ns, issue).
MARGINAL_BARS = {
    "probe.op_%s" % op: ("probe.assign_var", 1000, "rubash#4324")
    for op in ("default", "length", "trim", "replace", "substr",
               "assign_default", "nested")
}
# Marginal costs worth tracking without a published bar. Bases are the
# dispatched floor ': x', never the fast-driven bare ':' (see LOOP_ROWS).
MARGINALS = {
    "probe.colon2": ("probe.colon_arg", "one more dispatched ':'"),
    "probe.true": ("probe.colon_arg", "'true' vs ': x'"),
    "probe.colon_devnull": ("probe.colon_arg", "redirect >/dev/null on ':'"),
    "probe.colon_devnull_var": ("probe.colon_var", "redirect on ': $v'"),
    "probe.echo_devnull": ("probe.echo", "redirect >/dev/null on echo"),
    "probe.colon_dup": ("probe.colon_arg", "dup-only redirect 2>&1"),
    "probe.colon_file": ("probe.colon_arg", "real-file truncate redirect"),
    "probe.colon_var": ("probe.colon_arg", "one $v argument vs literal"),
    "probe.assign_lit": ("probe.colon_arg", "assignment word vs ': x'"),
    "probe.assign_var": ("probe.assign_lit", "one $v reference"),
    "probe.func_call": ("probe.colon_arg", "function call"),
    "probe.test_bracket": ("probe.colon_arg", "[ ] test"),
    "probe.test_dbracket": ("probe.colon_arg", "[[ ]] test"),
    "probe.spawn_k500": ("probe.spawn_k0", "+500 exported vars per spawn"),
}


def cases() -> list:
    out = []
    for name, title, setup, body, issues in LOOP_ROWS:
        out.append(Case(
            id="probe.%s" % name, title="probe %s" % title, category="probe",
            tags=("probe", "generated") + tuple("issue:%s" % i for i in issues),
            setup=setup, body=body, iters=N))
    for name, title, body in DRIVER_ROWS:
        out.append(Case(
            id="probe.%s" % name, title="probe driver %s" % title,
            category="probe", kind="script",
            tags=("probe", "generated", "issue:3232"),
            body=body, iters=N_DRIVER))
    for name, title, setup in SPAWN_ROWS:
        out.append(Case(
            id="probe.%s" % name, title="probe %s" % title, category="probe",
            tags=("probe", "generated", "spawn", "issue:4324", "issue:4350"),
            setup=setup, body='"$T"', iters=N_SPAWN))
    return out
