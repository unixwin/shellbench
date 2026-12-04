#!/usr/bin/env python3
"""Issue-mapped hotspot report from benchsuite result files.

Usage:
  python3 tools/hotspots.py RESULT.json [RESULT.json ...] --reference gnu
         [--metric auto] [--top 25] [--out report.md] [--json-out x.json]

Result files are grouped by ``meta.shell_name`` (several files per shell
are merged, e.g. a probe pass and a hotloop pass). Every non-reference
shell is reported against the reference, which must come from the same
platform (DESIGN 7.1; mixed platforms are refused).

Sections: acceptance bars of the open issues (generators/probe_gen.py
BARS / MARGINAL_BARS), probe table with marginal costs, issue-family
medians, top hotspots by excess time per op and by ratio, and the
unmeasurable list. ``--metric auto`` uses the slope (marginal per-op
cost) where the run measured one and falls back to the wall per-op
figure (process-kind start-up cases); ``--metric auto-min`` does the
same with the best rep of each arm, the estimator to quote when the
noise column shows the host was saturated.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchsuite.hostinfo import pairing_problems, platform_key_of  # noqa: E402
from generators.probe_gen import BARS, MARGINAL_BARS, MARGINALS  # noqa: E402

# (label, issue, id regex)
FAMILIES = [
    ("exp: x=${...} matrix", "#4324", r"^hotloop\.exp_"),
    ("expw: echo ${...} >/dev/null matrix", "#4325/#4324", r"^hotloop\.expw_"),
    ("redirect forms", "#4325", r"^(hotloop\.redir_|misc2_redir_)"),
    ("test / [ / [[", "#3232", r"^hotloop\.(b_int|dbracket)_"),
    # every t_int row has a literal `i` operand (`test i -eq 5`): they run
    # the integer-expression *error* path, a stderr diagnostic per op
    ("test int, literal operand (error path)", "#3232", r"^hotloop\.t_int_"),
    ("if / && / || / !", "#3232", r"^hotloop\.(if|and|or_short|not_bang)_"),
    ("control flow", "#3232", r"^hotloop\.ctrl_ctl_"),
    ("readonly / shift / getopts", "#3232",
     r"^hotloop\.(readonly|shift|getopts|positional)_"),
    ("declare / typeset / eval / let", "#3232",
     r"^hotloop\.(declare|typeset|eval|let)_"),
    ("mapfile / readarray", "#3232", r"^hotloop\.(mapfile|readarray)_"),
    ("function calls", "#4324", r"^hotloop\.fn_"),
    ("loop drivers", "#3232", r"^(probe\.drv_|hotloop\.script_while_)"),
    ("acceptance probes", "all", r"^probe\."),
    ("start-up (per launch)", "start-up", r"^startup\."),
]

METRIC_KEYS = {
    "slope": "slope_ns_per_op", "slope-min": "slope_min_ns_per_op",
    "wall": "ns_per_op", "wall-min": "min_ns_per_op", "cpu": "cpu_ns_per_op",
}


def finite_pos(x) -> bool:
    return isinstance(x, (int, float)) and x == x and not math.isinf(x) and x > 0


AUTO_KEYS = {
    "auto": ("slope_ns_per_op", "ns_per_op"),
    # best-rep variant for saturated hosts (interference is one-sided)
    "auto-min": ("slope_min_ns_per_op", "min_ns_per_op"),
}


def value(r: dict, metric: str):
    """Per-op figure for one result row, or None when unmeasurable."""
    if r.get("status") != "ok":
        return None
    if metric in AUTO_KEYS:
        for key in AUTO_KEYS[metric]:
            v = r.get(key)
            if finite_pos(v):
                return v
        return None
    v = r.get(METRIC_KEYS[metric])
    return v if finite_pos(v) else None


def spread(r) -> float | None:
    """How far the typical rep sits above the best one, (median - min) /
    min of the timed arm: a noise flag (on a shared machine interference
    only ever adds time, so a large value means the median is inflated)."""
    runs = [x for x in (r or {}).get("runs_ns") or [] if x]
    if len(runs) < 2:
        return None
    return (statistics.median(runs) - min(runs)) / min(runs)


def fmt_noise(x) -> str:
    return "-" if x is None else "%.0f%%" % (100 * x)


def fmt_ns(ns) -> str:
    if ns is None:
        return "-"
    if abs(ns) >= 1e6:
        return "%.2f ms" % (ns / 1e6)
    if abs(ns) >= 1e3:
        return "%.2f us" % (ns / 1e3)
    return "%.0f ns" % ns


def fmt_x(x) -> str:
    return "-" if x is None else "%.2fx" % x


def load_groups(paths):
    groups = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        name = d["meta"].get("shell_name") or os.path.basename(p)
        g = groups.setdefault(name, {"metas": [], "results": {}, "files": []})
        g["metas"].append(d["meta"])
        g["files"].append(p)
        for r in d["results"]:
            g["results"][r["id"]] = r
    return groups


def geomean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None


def analyse(groups, ref_name, metric, top):
    ref = groups[ref_name]
    out = {"reference": ref_name, "metric": metric, "subjects": {}}
    for name, g in groups.items():
        if name == ref_name:
            continue
        rows = []
        for cid in sorted(set(g["results"]) | set(ref["results"])):
            s, r = g["results"].get(cid), ref["results"].get(cid)
            sv = value(s, metric) if s else None
            rv = value(r, metric) if r else None
            sp = [x for x in (spread(s), spread(r)) if x is not None]
            rows.append({
                "id": cid, "category": (s or r)["category"],
                "kind": (s or r)["kind"], "subject": sv, "reference": rv,
                "ratio": (sv / rv) if (sv and rv) else None,
                "excess": (sv - rv) if (sv and rv) else None,
                "noise": max(sp) if sp else None,
                "s_status": s["status"] if s else "missing",
                "r_status": r["status"] if r else "missing"})
        byid = {x["id"]: x for x in rows}
        fams = []
        for label, issue, rx in FAMILIES:
            c = re.compile(rx)
            sel = [x for x in rows if c.search(x["id"])]
            got = [x for x in sel if x["ratio"] is not None]
            if not sel:
                continue
            ratios = [x["ratio"] for x in got]
            fams.append({
                "family": label, "issue": issue, "cases": len(sel),
                "compared": len(got),
                "median_ratio": statistics.median(ratios) if ratios else None,
                "geomean_ratio": geomean(ratios),
                "behind": sum(1 for x in ratios if x > 1.10),
                "leading": sum(1 for x in ratios if x <= 0.98),
                "median_subject": statistics.median(
                    [x["subject"] for x in got]) if got else None,
                "median_reference": statistics.median(
                    [x["reference"] for x in got]) if got else None})
        bars = []
        for pid, (bar, issue) in sorted(BARS.items()):
            x = byid.get(pid)
            v = x["subject"] if x else None
            bars.append({"probe": pid, "issue": issue, "kind": "absolute",
                         "value": v, "bar": bar,
                         "reference": x["reference"] if x else None,
                         "pass": (v is not None and v <= bar)})
        for pid, (base, bar, issue) in sorted(MARGINAL_BARS.items()):
            x, b = byid.get(pid), byid.get(base)
            v = (x["subject"] - b["subject"]) if (
                x and b and x["subject"] and b["subject"]) else None
            rv = (x["reference"] - b["reference"]) if (
                x and b and x["reference"] and b["reference"]) else None
            bars.append({"probe": pid, "issue": issue, "kind": "marginal over "
                         + base, "value": v, "bar": bar, "reference": rv,
                         "pass": (v is not None and v <= bar)})
        margins = []
        for pid, (base, what) in MARGINALS.items():
            x, b = byid.get(pid), byid.get(base)
            if not (x and b):
                continue
            sv = (x["subject"] - b["subject"]) if (
                x["subject"] and b["subject"]) else None
            rv = (x["reference"] - b["reference"]) if (
                x["reference"] and b["reference"]) else None
            margins.append({"probe": pid, "base": base, "what": what,
                            "subject": sv, "reference": rv})
        per_op = [x for x in rows if x["excess"] is not None
                  and x["kind"] != "process"]
        out["subjects"][name] = {
            "rows": rows, "families": fams, "bars": bars, "marginals": margins,
            "top_excess": sorted(per_op, key=lambda x: -x["excess"])[:top],
            "top_ratio": sorted(per_op, key=lambda x: -x["ratio"])[:top],
            "top_lead": sorted(per_op, key=lambda x: x["ratio"])[:min(top, 10)],
            "startup": [x for x in rows if x["kind"] == "process"
                        and x["ratio"] is not None],
            "unmeasurable": [x for x in rows if x["ratio"] is None],
        }
    return out


def meta_line(g):
    m = g["metas"][0]
    build = m.get("shell_build") or (m.get("shell_version_full") or
                                     [m.get("shell_version", "?")])[0]
    return "`%s` -- %s (sha256 %s...)" % (
        m.get("shell"), build, (m.get("shell_sha256") or "?")[:12])


def render(groups, res, warnings) -> str:
    ref = res["reference"]
    L = ["# Issue hotspot report", ""]
    for w in warnings:
        L += ["> **WARNING:** %s" % w, ""]
    m0 = groups[ref]["metas"][0]
    L.append("- platform: %s" % platform_key_of(m0))
    for name, g in groups.items():
        L.append("- %s%s: %s" % (name, " (reference)" if name == ref else "",
                                 meta_line(g)))
    L.append("- metric: %s (per-op; ratio = subject / %s)" % (res["metric"], ref))
    starts = [m.get("quiet_at_start") for g in groups.values()
              for m in g["metas"] if m.get("quiet_at_start")]
    if starts:
        L.append("- machine at run start: %s" % "; ".join(
            json.dumps(s, sort_keys=True) for s in starts[:4]))
    L.append("")
    plat = platform_key_of(m0) or ""
    for name, s in res["subjects"].items():
        L += ["## %s vs %s" % (name, ref), ""]
        L += ["### Acceptance bars (issue probes)", ""]
        if not plat.startswith("linux"):
            L += ["Bars are the issues' Linux slope numbers; on %s read the "
                  "same-platform %s column and the ratio, not pass/fail "
                  "against the absolute bar (DESIGN 7.1)." % (plat, ref), ""]
        L += ["| probe | issue | kind | %s | bar | %s | ratio | bar met |"
              % (name, ref), "|---|---|---|---|---|---|---|---|"]
        for b in s["bars"]:
            ratio = (b["value"] / b["reference"]) if (
                b["value"] and b["reference"] and b["reference"] > 0) else None
            L.append("| %s | %s | %s | %s | <= %s | %s | %s | %s |" % (
                b["probe"], b["issue"], b["kind"], fmt_ns(b["value"]),
                fmt_ns(b["bar"]), fmt_ns(b["reference"]), fmt_x(ratio),
                "yes" if b["pass"] else ("no" if b["value"] is not None
                                         else "n/m")))
        L += ["", "### Marginal costs", "",
              "| probe | over | what | %s | %s |" % (name, ref),
              "|---|---|---|---|---|"]
        for mg in s["marginals"]:
            L.append("| %s | %s | %s | %s | %s |" % (
                mg["probe"], mg["base"], mg["what"], fmt_ns(mg["subject"]),
                fmt_ns(mg["reference"])))
        L += ["", "### Issue families", "",
              "| family | issue | cases | compared | median ratio | geomean "
              "| behind | leading | median %s | median %s |" % (name, ref),
              "|---|---|---|---|---|---|---|---|---|---|"]
        for f in s["families"]:
            L.append("| %s | %s | %d | %d | %s | %s | %d | %d | %s | %s |" % (
                f["family"], f["issue"], f["cases"], f["compared"],
                fmt_x(f["median_ratio"]), fmt_x(f["geomean_ratio"]),
                f["behind"], f["leading"], fmt_ns(f["median_subject"]),
                fmt_ns(f["median_reference"])))
        L += ["", "### Top hotspots by excess time per op (%s - %s)"
              % (name, ref), "",
              "noise = worse side's (median-min)/min of the timed arm's reps; "
              "above ~25% the median-based figure is inflated by "
              "interference -- prefer --metric auto-min there.", "",
              "| # | case | %s | %s | excess | ratio | noise |" % (name, ref),
              "|---|---|---|---|---|---|---|"]
        for i, x in enumerate(s["top_excess"], 1):
            L.append("| %d | %s | %s | %s | %s | %s | %s |" % (
                i, x["id"], fmt_ns(x["subject"]), fmt_ns(x["reference"]),
                fmt_ns(x["excess"]), fmt_x(x["ratio"]), fmt_noise(x["noise"])))
        L += ["", "### Top hotspots by ratio", "",
              "| # | case | %s | %s | ratio | noise |" % (name, ref),
              "|---|---|---|---|---|---|"]
        for i, x in enumerate(s["top_ratio"], 1):
            L.append("| %d | %s | %s | %s | %s | %s |" % (
                i, x["id"], fmt_ns(x["subject"]), fmt_ns(x["reference"]),
                fmt_x(x["ratio"]), fmt_noise(x["noise"])))
        L += ["", "### Where %s leads" % name, "",
              "| case | %s | %s | ratio |" % (name, ref), "|---|---|---|---|"]
        for x in s["top_lead"]:
            L.append("| %s | %s | %s | %s |" % (
                x["id"], fmt_ns(x["subject"]), fmt_ns(x["reference"]),
                fmt_x(x["ratio"])))
        if s["startup"]:
            L += ["", "### Start-up (per launch)", "",
                  "| case | %s | %s | ratio |" % (name, ref),
                  "|---|---|---|---|"]
            for x in sorted(s["startup"], key=lambda x: -x["ratio"]):
                L.append("| %s | %s | %s | %s |" % (
                    x["id"], fmt_ns(x["subject"]), fmt_ns(x["reference"]),
                    fmt_x(x["ratio"])))
        if s["unmeasurable"]:
            counts = {}
            for x in s["unmeasurable"]:
                key = "%s/%s" % (x["s_status"], x["r_status"])
                counts[key] = counts.get(key, 0) + 1
            L += ["", "### Unmeasurable (%d)" % len(s["unmeasurable"]), "",
                  "status %s/%s: %s" % (name, ref, ", ".join(
                      "%s x%d" % kv for kv in sorted(counts.items()))), ""]
            for x in s["unmeasurable"][:60]:
                L.append("- %s (%s / %s)" % (x["id"], x["s_status"],
                                             x["r_status"]))
            if len(s["unmeasurable"]) > 60:
                L.append("- ... %d more" % (len(s["unmeasurable"]) - 60))
        L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("results", nargs="+")
    ap.add_argument("--reference", default="gnu")
    ap.add_argument("--metric", default="auto",
                    choices=sorted(AUTO_KEYS) + sorted(METRIC_KEYS),
                    help="auto: slope, else wall (default); auto-min: "
                         "best-rep slope, else best-rep wall (use on a "
                         "saturated host)")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    groups = load_groups(args.results)
    if args.reference not in groups:
        print("reference %r not among shells %s" % (args.reference,
                                                     sorted(groups)),
              file=sys.stderr)
        return 2
    warnings = []
    rmeta = groups[args.reference]["metas"][0]
    for name, g in groups.items():
        for m in g["metas"]:
            errs, warns = pairing_problems(m, rmeta,
                                           same_shell_expected=(
                                               name == args.reference))
            if errs:
                for e in errs:
                    print("ERROR: %s" % e, file=sys.stderr)
                return 2
            warnings += ["%s: %s" % (name, w) for w in warns]
    res = analyse(groups, args.reference, args.metric, args.top)
    text = render(groups, res, sorted(set(warnings)))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote %s" % args.out)
    else:
        print(text)
    if args.json_out:
        slim = {"reference": res["reference"], "metric": res["metric"],
                "subjects": {k: {kk: vv for kk, vv in v.items() if kk != "rows"}
                             for k, v in res["subjects"].items()}}
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(slim, f, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
