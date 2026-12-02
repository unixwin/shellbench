#!/usr/bin/env python3
"""A-table runner (rebuilt 2026-12-02).

Replicates the Oct-25 harness discipline (PERF-BASELINE-2026-10-25.md):
- fresh process per run, multiple runs, median taken;
- wall clock AND rusage user time both recorded;
- stdout sha256 must match between subject and oracle per case;
- sampling gate: load1 <= 2.0 and no cargo/rustc running, checked at
  every case segment start; taskset -c 0, nice -n 10 on every run.

Ratios are only comparable same-host, same-round (see README.md).
"""
import argparse
import hashlib
import json
import os
import resource
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CASES_DIR = os.path.join(HERE, "cases")
STARTUP_CASES = {"startup_colon": ":", "startup_echo": "echo startup"}


def load1():
    with open("/proc/loadavg") as f:
        return float(f.read().split()[0])


def builders_running():
    out = subprocess.run(["pgrep", "-x", "cargo"], capture_output=True).returncode
    out2 = subprocess.run(["pgrep", "-x", "rustc"], capture_output=True).returncode
    return out == 0 or out2 == 0


def wait_gate(log, label, max_wait=240):
    """Wait until load1 <= 2.0 and no cargo/rustc. Log the outcome."""
    waited = 0
    while True:
        l = load1()
        busy = builders_running()
        if l <= 2.0 and not busy:
            log.append(f"gate[{label}]: ok load1={l:.2f} after {waited}s")
            return True
        if waited >= max_wait:
            log.append(f"gate[{label}]: LOAD-FLAGGED load1={l:.2f} builders={busy} after {waited}s (proceeding)")
            return False
        time.sleep(5)
        waited += 5


def run_once(argv, env):
    """Run once under taskset/nice; return (wall_s, user_s, sys_s, rc, stdout)."""
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.perf_counter()
    p = subprocess.run(
        ["taskset", "-c", "0", "nice", "-n", "10"] + argv,
        capture_output=True, env=env, timeout=600,
    )
    wall = time.perf_counter() - t0
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    user = after.ru_utime - before.ru_utime
    sys_t = after.ru_stime - before.ru_stime
    return wall, user, sys_t, p.returncode, p.stdout


def median(xs):
    return statistics.median(xs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", required=True, help="subject shell binary")
    ap.add_argument("--oracle", required=True, help="oracle shell binary")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--startup-reps", type=int, default=30)
    ap.add_argument("--only", default="", help="regex filter on case names")
    ap.add_argument("--out", default="", help="output basename (default: results/smoke-<ts>)")
    args = ap.parse_args()

    import re
    names = sorted(fn[:-3] for fn in os.listdir(CASES_DIR) if fn.endswith(".sh"))
    if args.only:
        names = [n for n in names if re.search(args.only, n)]

    env = dict(os.environ)
    env["LC_ALL"] = "C"

    ts = time.strftime("%Y%m%d-%H%M%S")
    out_base = args.out or os.path.join(HERE, "results", f"run-{ts}")
    gate_log = []
    results = []

    for name in names:
        wait_gate(gate_log, name)
        rec = {"case": name}
        per_shell = {}
        for label, shell in (("subject", args.subject), ("oracle", args.oracle)):
            walls, users = [], []
            sha = None
            rc_ok = True
            if name in STARTUP_CASES:
                payload = STARTUP_CASES[name]
                for _ in range(args.startup_reps):
                    w, u, s, rc, out = run_once([shell, "-c", payload], env)
                    walls.append(w)
                    users.append(u)
                    if rc != 0:
                        rc_ok = False
                    h = hashlib.sha256(out).hexdigest()
                    sha = sha or h
                    if h != sha:
                        rc_ok = False
            else:
                script = os.path.join(CASES_DIR, name + ".sh")
                # interleave shells per rep for pairing: handled by caller loop below
                per_shell[label] = (script, shell)
                continue
            per_shell[label] = {
                "wall_med": median(walls), "user_med": median(users),
                "sha256": sha, "rc_ok": rc_ok, "runs": len(walls),
            }
        if name not in STARTUP_CASES:
            # paired interleaved reps
            acc = {lbl: {"wall": [], "user": [], "sha": None, "rc_ok": True}
                   for lbl in ("subject", "oracle")}
            script = os.path.join(CASES_DIR, name + ".sh")
            for _ in range(args.reps):
                for lbl, shell in (("subject", args.subject), ("oracle", args.oracle)):
                    w, u, s, rc, out = run_once([shell, script], env)
                    acc[lbl]["wall"].append(w)
                    acc[lbl]["user"].append(u)
                    if rc != 0:
                        acc[lbl]["rc_ok"] = False
                    h = hashlib.sha256(out).hexdigest()
                    if acc[lbl]["sha"] is None:
                        acc[lbl]["sha"] = h
                    elif h != acc[lbl]["sha"]:
                        acc[lbl]["rc_ok"] = False
            for lbl in ("subject", "oracle"):
                per_shell[lbl] = {
                    "wall_med": median(acc[lbl]["wall"]),
                    "user_med": median(acc[lbl]["user"]),
                    "sha256": acc[lbl]["sha"], "rc_ok": acc[lbl]["rc_ok"],
                    "runs": len(acc[lbl]["wall"]),
                }
        rec["subject"] = per_shell["subject"]
        rec["oracle"] = per_shell["oracle"]
        sw, ow = rec["subject"]["wall_med"], rec["oracle"]["wall_med"]
        su, ou = rec["subject"]["user_med"], rec["oracle"]["user_med"]
        rec["ratio_wall"] = (sw / ow) if ow > 0 else None
        rec["ratio_user"] = (su / ou) if ou > 0 else None
        rec["stdout_match"] = rec["subject"]["sha256"] == rec["oracle"]["sha256"]
        results.append(rec)
        print(f"{name}: wall {sw:.4f}/{ow:.4f} = "
              f"{rec['ratio_wall']:.2f}x  user {su:.4f}/{ou:.4f} = "
              f"{(rec['ratio_user'] or 0):.2f}x  sha_match={rec['stdout_match']}",
              flush=True)

    meta = {
        "when": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "subject": args.subject, "oracle": args.oracle,
        "reps": args.reps, "startup_reps": args.startup_reps,
        "gate_log": gate_log,
        "host": os.uname().nodename,
    }
    with open(out_base + ".json", "w") as f:
        json.dump({"meta": meta, "results": results}, f, indent=1)
    with open(out_base + ".md", "w") as f:
        f.write(f"# A-table run {ts}\n\n")
        f.write(f"- subject: `{args.subject}`\n- oracle: `{args.oracle}`\n")
        f.write(f"- reps: {args.reps} (startup {args.startup_reps}), medians, seconds\n\n")
        f.write("| case | subj wall | subj user | GNU wall | GNU user | ratio wall | ratio user | stdout sha |\n")
        f.write("|---|---|---|---|---|---|---|---|\n")
        for r in results:
            ru = f"{r['ratio_user']:.2f}x" if r['ratio_user'] else "n/m"
            f.write(f"| {r['case']} | {r['subject']['wall_med']:.4f} | {r['subject']['user_med']:.4f} "
                    f"| {r['oracle']['wall_med']:.4f} | {r['oracle']['user_med']:.4f} "
                    f"| {r['ratio_wall']:.2f}x | {ru} "
                    f"| {'ok' if r['stdout_match'] else 'MISMATCH'} |\n")
        f.write("\nGate log:\n\n")
        for line in gate_log:
            f.write(f"- {line}\n")
    print(f"\nwrote {out_base}.json / .md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
