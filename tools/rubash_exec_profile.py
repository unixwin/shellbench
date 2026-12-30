#!/usr/bin/env python3
"""Phase attribution for rubash hotspots via RUBASH_EXEC_PROFILE=1.

rubash carries a debug phase profiler (src/executor/exec_profile.rs, gated
by RUBASH_EXEC_PROFILE=1) that sums wall time per execute_command phase
and prints one ``[exec-profile] commands=N total=..ms linecmd=..ms ...``
line on stderr when the outermost execute_ast returns. This tool runs the
probe bodies of generators/probe_gen.py (or any --body) in the standard
``for ((__bs_i=0; ...))`` wrapper under that profiler and tabulates
microseconds per loop iteration for every phase, next to the commands
dispatched per iteration.

Reading the table: ``for_body`` is the per-iteration cost of the probe
body and ``for_test``/``for_update`` the arith-for driver; ``expand``
(expand_command_words), ``matcmd`` (execute_materialized_command: builtin
execution incl. redirect application), ``empty`` (assignment-only
commands), ``chain`` (alias/time/if/pipe matchers) etc. are the body's
inner phases. ``total``/``dispatch`` accumulate per execute_command, so
they also count the enclosing for-command. The timers add their own
overhead: read the table as *where* the time goes, not as an absolute
cost -- absolute numbers come from bench.py runs.

Usage:
  python3 tools/rubash_exec_profile.py --rubash PATH [--iters 20000]
         [--probe NAME ...] [--body 'SHELL CODE' ...] [--out report.md]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from generators.probe_gen import LOOP_ROWS  # noqa: E402

# Loop-relative phases first: for_body is the per-iteration cost of the
# probe body (its commands' phases nest inside it), for_test/for_update
# are the arith-for driver. total/dispatch accumulate per execute_command
# and nest, so they also contain the enclosing for-command -- they are
# listed last and must not be read as per-iteration body cost.
PHASES = ("for_body", "for_test", "for_update", "expand", "matcmd", "empty",
          "chain", "linecmd", "jobs", "scans", "heredoc", "dispatch", "total")
LINE_RX = re.compile(r"\[exec-profile\] commands=(\d+) (.*)")
FIELD_RX = re.compile(r"(\w+)=([\d.]+)ms")


def profile(rubash, setup, body, iters, env, workdir):
    script = os.path.join(workdir, "prof.sh")
    with open(script, "w", encoding="utf-8", newline="\n") as f:
        if setup:
            f.write(setup.rstrip("\n") + "\n")
        f.write("for ((__bs_i=0; __bs_i<%d; __bs_i++)); do\n%s\ndone\n"
                % (iters, body))
    t0 = time.perf_counter_ns()
    p = subprocess.run([rubash, script.replace("\\", "/")], cwd=workdir,
                       env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                       timeout=600)
    wall = time.perf_counter_ns() - t0
    lines = [m for m in (LINE_RX.search(l) for l in
                         p.stderr.decode("utf-8", "replace").splitlines()) if m]
    if not lines:
        return None
    m = lines[-1]                          # the outermost execute_ast
    fields = {k: float(v) for k, v in FIELD_RX.findall(m.group(2))}
    return {"rc": p.returncode, "commands": int(m.group(1)), "wall_ns": wall,
            "phases_ms": fields}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rubash", required=True)
    ap.add_argument("--iters", type=int, default=20000)
    ap.add_argument("--probe", action="append", default=[],
                    help="probe name from generators/probe_gen.py LOOP_ROWS "
                         "(default: all of them)")
    ap.add_argument("--body", action="append", default=[],
                    help="extra loop body to profile (no setup)")
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    rows = [(n, s, b) for n, _t, s, b, _i in LOOP_ROWS
            if not args.probe or n in args.probe]
    rows += [("body:%s" % b, "", b) for b in args.body]
    env = dict(os.environ, RUBASH_EXEC_PROFILE="1", LC_ALL="C")
    work = tempfile.mkdtemp(prefix="rbprof-")
    L = ["# rubash exec-profile attribution", "",
         "- rubash: `%s`" % args.rubash,
         "- iterations per probe: %d; cells are microseconds per loop "
         "iteration, profiler overhead included" % args.iters,
         "- for_body = probe body per iteration; for_test/for_update = "
         "arith-for driver; expand..heredoc = phases inside the body; "
         "dispatch/total also count the enclosing for-command (nested)",
         "", "| probe | body | cmds/iter | wall/iter | " +
         " | ".join(PHASES) + " |",
         "|---|---|---|---|" + "---|" * len(PHASES)]
    try:
        for name, setup, body in rows:
            r = profile(args.rubash, setup, body, args.iters, env, work)
            if r is None:
                L.append("| %s | `%s` | no profile line (not rubash, or "
                         "RUBASH_EXEC_PROFILE unsupported) |" % (name, body))
                continue
            per = lambda ms: "%.2f" % (ms * 1000.0 / args.iters)  # noqa: E731
            L.append("| %s | `%s` | %.2f | %s | %s |" % (
                name, body.replace("|", "\\|"), r["commands"] / args.iters,
                "%.2f" % (r["wall_ns"] / 1000.0 / args.iters),
                " | ".join(per(r["phases_ms"].get(ph, 0.0)) for ph in PHASES)))
            print(L[-1], flush=True)
    finally:
        import shutil
        shutil.rmtree(work, ignore_errors=True)
    text = "\n".join(L) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
