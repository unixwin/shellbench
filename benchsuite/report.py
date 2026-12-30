"""Result I/O: JSON (canonical), CSV, Markdown; baseline comparison."""

from __future__ import annotations

import csv
import io
import json
import math

# Categories whose cases are complete scripts: reported one ratio per case,
# never as a median.
PER_CASE_CATEGORIES = ("macro",)

# --metric name -> result field. ``wall`` is the historical per-op figure
# (median wall / iters); ``slope`` needs a ``run --slope`` result.
METRICS = {
    "wall": "ns_per_op",
    "wall-min": "min_ns_per_op",
    "cpu": "cpu_ns_per_op",
    "slope": "slope_ns_per_op",
    "slope-min": "slope_min_ns_per_op",
    "cpu-slope": "cpu_slope_ns_per_op",
}


def dump_json(meta: dict, results: list) -> str:
    payload = {"meta": meta,
               "results": [r.to_dict() if hasattr(r, "to_dict") else r
                           for r in results]}
    return json.dumps(payload, indent=1, ensure_ascii=False)


def load_json(text: str) -> dict:
    return json.loads(text)


def dump_csv(results: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    # historical columns first, new ones appended (column-order stable)
    w.writerow(["id", "category", "title", "kind", "iters", "status",
                "min_ns", "median_ns", "p95_ns", "ns_per_op", "ops_per_s",
                "min_ns_per_op", "cpu_ns_per_op", "iters_lo",
                "slope_ns_per_op", "slope_min_ns_per_op",
                "cpu_slope_ns_per_op", "cpu_scope"])
    for r in results:
        d = r.to_dict() if hasattr(r, "to_dict") else r
        w.writerow([d["id"], d["category"], d["title"], d["kind"], d["iters"],
                    d["status"], _n(d["min_ns"]), _n(d["median_ns"]),
                    _n(d["p95_ns"]), _n(d["ns_per_op"]), _n(d["ops_per_s"]),
                    _n(d.get("min_ns_per_op")), _n(d.get("cpu_ns_per_op")),
                    d.get("iters_lo") or "", _n(d.get("slope_ns_per_op")),
                    _n(d.get("slope_min_ns_per_op")),
                    _n(d.get("cpu_slope_ns_per_op")), d.get("cpu_scope", "")])
    return buf.getvalue()


def _n(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    return "%.1f" % x if isinstance(x, float) else str(x)


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and x == x and not math.isinf(x)


def _fmt_ns(ns) -> str:
    if not isinstance(ns, (int, float)) or ns != ns:
        return "-"
    if abs(ns) >= 1e6:
        return "%.2f ms" % (ns / 1e6)
    if abs(ns) >= 1e3:
        return "%.2f us" % (ns / 1e3)
    return "%.0f ns" % ns


def dump_markdown(meta: dict, results: list) -> str:
    lines = ["# benchsuite run", ""]
    for k in ("shell", "shell_name", "shell_version", "shell_build",
              "shell_sha256", "started", "platform", "platform_key", "reps",
              "warmup", "slope", "target_run_ms", "caps", "priority",
              "console", "console_attached", "interleaved_with",
              "path_prepend", "loadavg_at_start", "quiet_at_start",
              "quiet_at_end"):
        if k in meta:
            lines.append("- %s: %s" % (k, meta[k]))
    lines.append("")
    dicts = [r.to_dict() if hasattr(r, "to_dict") else r for r in results]
    na = [d for d in dicts if d["status"] == "inapplicable"]
    if na:
        lines.append("Not applicable on this platform (skipped, not timed): "
                     "%d case(s) -- see status column." % len(na))
        lines.append("")
    by_cat = {}
    for d in dicts:
        by_cat.setdefault(d["category"], []).append(d)
    for cat in sorted(by_cat):
        lines.append("## %s" % cat)
        lines.append("")
        lines.append("| case | kind | iters | median | p95 | per-op | cpu/op "
                     "| slope/op | ops/s | status |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for d in sorted(by_cat[cat], key=lambda x: x["id"]):
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                d["id"], d["kind"], d["iters"], _fmt_ns(d["median_ns"]),
                _fmt_ns(d["p95_ns"]), _fmt_ns(d["ns_per_op"]),
                (d["cpu_scope"] if d.get("cpu_scope") in ("mixed", "unsupported")
                 else _fmt_ns(d.get("cpu_ns_per_op"))),
                _fmt_ns(d.get("slope_ns_per_op")),
                ("%.0f" % d["ops_per_s"]) if d["ops_per_s"] == d["ops_per_s"]
                else "-", d["status"]))
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Baseline comparison / gap analysis
# ---------------------------------------------------------------------------

def compare(new: dict, base: dict, metric: str = "wall") -> list:
    """Row per case present in either run, keyed on the chosen per-op metric.

    A row gets a ratio only when both sides are ``ok`` and both values are
    finite and positive (a slope can come out <= 0 inside noise; such a row
    is unmeasurable, not a 0x win).
    """
    key = METRICS[metric]
    nmap = {r["id"]: r for r in new["results"]}
    bmap = {r["id"]: r for r in base["results"]}
    rows = []
    for cid in sorted(set(nmap) | set(bmap)):
        n, b = nmap.get(cid), bmap.get(cid)
        nv = n.get(key) if n else None
        bv = b.get(key) if b else None
        row = {"id": cid,
               "category": (n or b)["category"],
               "ops": (n or b).get("iters") or 1,
               "new_ns": nv,
               "base_ns": bv,
               "new_status": n["status"] if n else "missing",
               "base_status": b["status"] if b else "missing",
               "new_error": (n or {}).get("error", ""),
               "base_error": (b or {}).get("error", "")}
        if (n and b and n["status"] == "ok" and b["status"] == "ok"
                and _finite(nv) and _finite(bv) and nv > 0 and bv > 0):
            row["ratio"] = nv / bv
            row["delta_pct"] = (row["ratio"] - 1.0) * 100.0
        else:
            row["ratio"] = None
            row["delta_pct"] = None
            if (n and b and n["status"] == "ok" and b["status"] == "ok"):
                # both ran, but this metric is missing/non-positive
                row["new_status"] = row["base_status"] = "no-%s" % metric
        rows.append(row)
    return rows


def flag_rows(rows: list, threshold_pct: float = 5.0) -> list:
    """Annotate compare rows with regression/improvement flags."""
    for r in rows:
        if r["delta_pct"] is None:
            r["flag"] = "n/a"
        elif r["delta_pct"] > threshold_pct:
            r["flag"] = "REGRESSION"
        elif r["delta_pct"] < -threshold_pct:
            r["flag"] = "IMPROVED"
        else:
            r["flag"] = "same"
    return rows


def _status(row: dict, side: str) -> str:
    """Status for the unmeasurable list; a timeout shows the limit it hit."""
    status, error = row[side + "_status"], row.get(side + "_error", "")
    return error if status == "timeout" and error else status


def gap_tiers(rows: list, subject: str, reference: str,
              lead: float = 0.98, close: float = 1.10, metric: str = "wall",
              warnings=()) -> str:
    """Tiered gap table: rows are compare(subject vs reference) rows where
    ratio = subject_time / reference_time (<1 means subject is faster)."""
    buckets = {"lead": [], "close": [], "behind": [], "na": []}
    for r in rows:
        if r["ratio"] is None:
            buckets["na"].append(r)
        elif r["ratio"] <= lead:
            buckets["lead"].append(r)
        elif r["ratio"] <= close:
            buckets["close"].append(r)
        else:
            buckets["behind"].append(r)
    total = sum(1 for r in rows if r["ratio"] is not None)
    lines = ["# Gap table: %s vs %s" % (subject, reference), ""]
    for w in warnings:
        lines.append("> **WARNING:** %s" % w)
        lines.append("")
    lines += ["ratio = %s time / %s time (metric: %s = %s). <1.00 = %s faster."
              % (subject, reference, metric, METRICS[metric], subject), "",
              "- **leading** (ratio <= %.2f): %d" % (lead, len(buckets["lead"])),
              "- **close** (%.2f < ratio <= %.2f): %d" % (lead, close, len(buckets["close"])),
              "- **behind** (ratio > %.2f): %d" % (close, len(buckets["behind"])),
              "- compared cases: %d, unmeasurable: %d" % (total, len(buckets["na"])),
              ""]
    # category rollup: median ratio per category
    from statistics import median
    by_cat = {}
    for r in rows:
        if (r["ratio"] is not None
                and r["category"] not in PER_CASE_CATEGORIES):
            by_cat.setdefault(r["category"], []).append(r["ratio"])
    lines.append("## By category (median ratio)")
    lines.append("")
    lines.append("| category | cases | median ratio | reading |")
    lines.append("|---|---|---|---|")
    for cat in sorted(by_cat):
        m = median(by_cat[cat])
        reading = "leading" if m <= lead else ("close" if m <= close else "behind")
        lines.append("| %s | %d | %.3f | %s |" % (cat, len(by_cat[cat]), m, reading))
    lines.append("")
    single = [r for r in rows if r["ratio"] is not None
              and r["category"] in PER_CASE_CATEGORIES]
    if single:
        lines += ["## Scripts (one ratio each, not averaged)", "",
                  "| script | %s | %s | difference | ratio |"
                  % (subject, reference), "|---|---|---|---|---|"]
        for r in single:
            ops = r["ops"]
            lines.append("| %s | %s | %s | %+.1f ms | %.3f |" % (
                r["id"], _fmt_ns(r["new_ns"] * ops),
                _fmt_ns(r["base_ns"] * ops),
                (r["new_ns"] - r["base_ns"]) * ops / 1e6, r["ratio"]))
        lines.append("")
    for name, title in (("behind", "Behind (worst first)"),
                        ("close", "Close"),
                        ("lead", "Leading (best first)")):
        items = sorted(buckets[name],
                       key=lambda r: -r["ratio"] if name != "lead" else r["ratio"])
        lines.append("## %s" % title)
        lines.append("")
        lines.append("| case | category | %s | %s | ratio |" % (subject, reference))
        lines.append("|---|---|---|---|---|")
        for r in items:
            lines.append("| %s | %s | %s | %s | %.3f |" % (
                r["id"], r["category"], _fmt_ns(r["new_ns"]),
                _fmt_ns(r["base_ns"]), r["ratio"]))
        lines.append("")
    if buckets["na"]:
        lines.append("## Unmeasurable")
        lines.append("")
        for r in buckets["na"]:
            lines.append("- %s (%s: %s / %s: %s)" % (
                r["id"], subject, _status(r, "new"), reference,
                _status(r, "base")))
        lines.append("")
    return "\n".join(lines)
