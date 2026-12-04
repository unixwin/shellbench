#!/usr/bin/env python3
"""A-table runner (rebuilt 2026-12-02; cross-platform since 2026-12-03).

Replicates the Oct-25 harness discipline (PERF-BASELINE-2026-10-25.md):
- fresh process per run, multiple runs, median taken;
- wall clock AND user CPU time both recorded, through
  ``benchsuite.proctime``: the whole process tree on Linux
  (RUSAGE_CHILDREN) and on Windows (Job-object accounting);
- stdout sha256 must match between subject and oracle per case;
- sampling gate checked at every case start: no cargo/rustc running,
  Linux load1 <= 2.0, Windows whole-machine CPU busy <= --max-busy %.
  A case that starts outside the gate after --gate-wait seconds is
  flagged LOAD-FLAGGED in the gate log, never silently mixed in;
- Linux: ``taskset -c <cpu> nice -n 10`` on every run when both tools
  exist (the Oct-25 discipline); Windows: no pinning, optional priority
  class (--priority above on a box shared with builds).

Subject and oracle reps are interleaved with the order alternating every
rep (startup cases included), so slow drift lands on both shells alike.
Ratios are only comparable same-host, same-round (see README.md).
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from benchsuite import hostinfo, proctime  # noqa: E402

CASES_DIR = os.path.join(HERE, "cases")
STARTUP_CASES = {"startup_colon": ":", "startup_echo": "echo startup"}
# Windows charges CPU time in scheduler ticks (~15.6 ms): a user-time
# median below a few ticks is quantisation, not a measurement.
USER_FLOOR_S = 4 * 0.015625 if os.name == "nt" else 0.0


def gate_state(max_busy):
    l1 = hostinfo.load1()
    builders = hostinfo.busy_builders() or {}
    nbuild = builders.get("cargo", 0) + builders.get("rustc", 0)
    busy = hostinfo.cpu_busy_pct(0.5) if os.name == "nt" else None
    ok = ((l1 is None or l1 <= 2.0) and nbuild == 0
          and (busy is None or busy <= max_busy))
    desc = "load1=%s cargo+rustc=%d cpu_busy=%s" % (
        "n/a" if l1 is None else "%.2f" % l1, nbuild,
        "n/a" if busy is None else "%.0f%%" % busy)
    return ok, desc


def wait_gate(log, label, max_wait, max_busy):
    """Wait until the machine is quiet; log the outcome either way."""
    waited = 0
    while True:
        ok, desc = gate_state(max_busy)
        if ok:
            log.append("gate[%s]: ok %s after %ds" % (label, desc, waited))
            return True
        if waited >= max_wait:
            log.append("gate[%s]: LOAD-FLAGGED %s after %ds (proceeding)"
                       % (label, desc, waited))
            return False
        time.sleep(5)
        waited += 5


def pin_prefix(cpu):
    """Oct-25 discipline on Linux; nothing elsewhere (recorded in meta)."""
    if os.name == "nt" or cpu is None:
        return [], "none"
    taskset, nice = shutil.which("taskset"), shutil.which("nice")
    if taskset and nice:
        return ([taskset, "-c", str(cpu), nice, "-n", "10"],
                "taskset -c %d, nice -n 10" % cpu)
    return [], "none (taskset/nice unavailable)"


def run_once(argv, env, prefix, priority):
    """One fresh process: (wall_s, user_s, rc, stdout, cpu_scope)."""
    r = proctime.launch(prefix + argv, env=env, timeout=600,
                        capture="stdout", priority=priority)
    if r.err:
        return None, None, None, b"", None
    user = r.user_ns / 1e9 if r.user_ns is not None else float("nan")
    return r.wall_ns / 1e9, user, r.rc, r.out or b"", r.cpu_scope


def median(xs):
    xs = [x for x in xs if x is not None and x == x]
    return statistics.median(xs) if xs else float("nan")


def measure(name, shells, reps, startup_reps, env, prefix, priority):
    """Interleaved reps for every (label, shell); per-label summary dict."""
    if name in STARTUP_CASES:
        argv_of = lambda sh: [sh, "-c", STARTUP_CASES[name]]  # noqa: E731
        n = startup_reps
    else:
        script = hostinfo.shell_path(os.path.join(CASES_DIR, name + ".sh"))
        argv_of = lambda sh: [sh, script]  # noqa: E731
        n = reps
    acc = {lbl: {"wall": [], "user": [], "sha": None, "rc_ok": True,
                 "sha_stable": True, "timeouts": 0, "cpu_scope": None}
           for lbl, _ in shells}
    for i in range(n):
        order = shells if i % 2 == 0 else list(reversed(shells))
        for lbl, sh in order:
            w, u, rc, out, scope = run_once(argv_of(sh), env, prefix, priority)
            a = acc[lbl]
            if w is None:
                a["timeouts"] += 1
                a["rc_ok"] = False
                continue
            a["wall"].append(w)
            a["user"].append(u)
            a["cpu_scope"] = scope or a["cpu_scope"]
            if rc != 0:
                a["rc_ok"] = False
            h = hashlib.sha256(out).hexdigest()
            if a["sha"] is None:
                a["sha"] = h
            elif h != a["sha"]:
                a["sha_stable"] = False
    out = {}
    for lbl, _ in shells:
        a = acc[lbl]
        out[lbl] = {"wall_med": median(a["wall"]), "user_med": median(a["user"]),
                    "wall_min": min(a["wall"]) if a["wall"] else float("nan"),
                    "sha256": a["sha"], "rc_ok": a["rc_ok"],
                    "sha_stable": a["sha_stable"], "timeouts": a["timeouts"],
                    "runs": len(a["wall"]), "cpu_scope": a["cpu_scope"]}
    return out


def ratio(a, b, floor=0.0):
    if not (a == a and b == b) or b <= 0 or min(a, b) < floor:
        return None
    return a / b


def fmt_x(x):
    return "n/m" if x is None else "%.2fx" % x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", required=True, help="subject shell binary")
    ap.add_argument("--oracle", required=True, help="oracle shell binary")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--startup-reps", type=int, default=30)
    ap.add_argument("--only", default="", help="regex filter on case names")
    ap.add_argument("--out", default="",
                    help="output basename (default: results/run-<ts>)")
    ap.add_argument("--cpu", type=int, default=0,
                    help="Linux: CPU to pin with taskset (default 0)")
    ap.add_argument("--no-pin", action="store_true",
                    help="Linux: skip taskset/nice")
    ap.add_argument("--gate-wait", type=int, default=240,
                    help="max seconds to wait for a quiet machine per case")
    ap.add_argument("--max-busy", type=float, default=25.0,
                    help="Windows gate: max whole-machine CPU busy %%")
    ap.add_argument("--priority", choices=sorted(proctime.PRIORITY_CLASSES),
                    default="normal", help="Windows: shell priority class")
    ap.add_argument("--path-prepend", action="append", default=[],
                    metavar="DIR", help="prepend DIR to PATH for both shells "
                    "(Windows: give both the same external seq/cat/true)")
    args = ap.parse_args()

    names = sorted(fn[:-3] for fn in os.listdir(CASES_DIR) if fn.endswith(".sh"))
    if args.only:
        names = [n for n in names if re.search(args.only, n)]

    env = dict(os.environ)
    env["LC_ALL"] = "C"
    if args.path_prepend:
        env["PATH"] = os.pathsep.join([os.path.abspath(p) for p in
                                       args.path_prepend] + [env.get("PATH", "")])
    prefix, pin_desc = pin_prefix(None if args.no_pin else args.cpu)
    shells = (("subject", args.subject), ("oracle", args.oracle))

    ts = time.strftime("%Y%m%d-%H%M%S")
    out_base = args.out or os.path.join(HERE, "results", "run-%s" % ts)
    gate_log, results = [], []

    for name in names:
        wait_gate(gate_log, name, args.gate_wait, args.max_busy)
        per = measure(name, shells, args.reps, args.startup_reps, env, prefix,
                      args.priority)
        rec = {"case": name, "subject": per["subject"], "oracle": per["oracle"]}
        s, o = per["subject"], per["oracle"]
        rec["ratio_wall"] = ratio(s["wall_med"], o["wall_med"])
        rec["ratio_user"] = ratio(s["user_med"], o["user_med"], USER_FLOOR_S)
        rec["stdout_match"] = s["sha256"] == o["sha256"]
        rec["rc_ok"] = s["rc_ok"] and o["rc_ok"]
        results.append(rec)
        print("%s: wall %.4f/%.4f = %s  user %.4f/%.4f = %s  sha_match=%s rc_ok=%s"
              % (name, s["wall_med"], o["wall_med"], fmt_x(rec["ratio_wall"]),
                 s["user_med"], o["user_med"], fmt_x(rec["ratio_user"]),
                 rec["stdout_match"], rec["rc_ok"]), flush=True)

    meta = {
        "when": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "subject": args.subject, "oracle": args.oracle,
        "subject_identity": hostinfo.shell_identity(args.subject, env),
        "oracle_identity": hostinfo.shell_identity(args.oracle, env),
        "reps": args.reps, "startup_reps": args.startup_reps,
        "pin": pin_desc, "priority": args.priority if os.name == "nt" else "normal",
        "path_prepend": args.path_prepend, "gate_log": gate_log,
        "host": platform.node(), "platform": platform.platform(),
        "platform_key": hostinfo.platform_key(),
        "user_floor_s": USER_FLOOR_S,
        "console_attached": proctime.runner_has_console(),
    }
    with open(out_base + ".json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "results": results}, f, indent=1)
    with open(out_base + ".md", "w", encoding="utf-8") as f:
        f.write("# A-table run %s\n\n" % ts)
        f.write("- subject: `%s` (%s)\n" % (args.subject, meta[
            "subject_identity"].get("shell_build") or "build n/a"))
        f.write("- oracle: `%s` (%s)\n" % (args.oracle, (meta[
            "oracle_identity"].get("shell_version_full") or ["?"])[0]))
        f.write("- platform: %s; pin: %s; priority: %s\n" % (
            meta["platform_key"], pin_desc, meta["priority"]))
        f.write("- reps: %d (startup %d), interleaved, medians, seconds\n\n"
                % (args.reps, args.startup_reps))
        f.write("| case | subj wall | subj user | oracle wall | oracle user "
                "| ratio wall | ratio user | stdout sha | rc |\n")
        f.write("|---|---|---|---|---|---|---|---|---|\n")
        for r in results:
            f.write("| %s | %.4f | %.4f | %.4f | %.4f | %s | %s | %s | %s |\n" % (
                r["case"], r["subject"]["wall_med"], r["subject"]["user_med"],
                r["oracle"]["wall_med"], r["oracle"]["user_med"],
                fmt_x(r["ratio_wall"]), fmt_x(r["ratio_user"]),
                "ok" if r["stdout_match"] else "MISMATCH",
                "ok" if r["rc_ok"] else "FAIL"))
        f.write("\nGate log:\n\n")
        for line in gate_log:
            f.write("- %s\n" % line)
    print("\nwrote %s.json / .md" % out_base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
