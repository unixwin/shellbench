"""benchsuite command line.

  bench.py list    [filters]                            -- enumerate cases
  bench.py run     --shell PATH [--shell PATH ...]      -- time shell(s)
  bench.py compare NEW.json --baseline OLD.json         -- regression diff
  bench.py gap     SUBJECT.json REFERENCE.json          -- tiered gap table

``run`` writes <stamp>-<shellname>.{json,csv,md} into the output dir, one
set per shell. With several ``--shell`` options the shells are timed in
one pass with interleaved repetitions (see benchsuite.runner).

Filters (list/run): --category, --tag, --skip-tag, --filter REGEX, --select FILE
(one id regex per line, '#' comment lines; a case matches if any line
matches), --limit N.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import replace

from . import __version__
from .hostinfo import (pairing_problems, quietness, resolve_caps,
                       shell_identity)
from .proctime import PRIORITY_CLASSES, runner_has_console
from .report import (METRICS, compare, dump_csv, dump_json, dump_markdown,
                     flag_rows, gap_tiers, load_json)
from .runner import (SLOPE_DIVISOR, Runner, host_meta, run_interleaved,
                     shell_version)


def load_cases() -> list:
    from cases import CASES  # top-level package next to benchsuite/
    seen, out = set(), []
    for c in CASES:
        if c.id in seen:
            raise SystemExit("duplicate case id: %s" % c.id)
        seen.add(c.id)
        out.append(c)
    return out


def _read_select(path: str) -> list:
    pats = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s and not s.startswith("#"):
                pats.append(re.compile(s))
    return pats


def _filter(cases, args):
    if getattr(args, "category", None):
        cases = [c for c in cases if c.category == args.category]
    if getattr(args, "tag", None):
        cases = [c for c in cases if args.tag in c.tags]
    if getattr(args, "skip_tag", None):
        cases = [c for c in cases if args.skip_tag not in c.tags]
    if getattr(args, "filter", None):
        rx = re.compile(args.filter)
        cases = [c for c in cases if rx.search(c.id)]
    if getattr(args, "select", None):
        pats = _read_select(args.select)
        cases = [c for c in cases if any(p.search(c.id) for p in pats)]
    if getattr(args, "limit", None):
        cases = cases[:args.limit]
    return cases


def cmd_list(args) -> int:
    cases = _filter(load_cases(), args)
    by_cat = {}
    for c in cases:
        by_cat.setdefault(c.category, []).append(c)
    for cat in sorted(by_cat):
        print("%s (%d)" % (cat, len(by_cat[cat])))
        for c in sorted(by_cat[cat], key=lambda x: x.id):
            print("  %-46s %-7s %s" % (c.id, c.kind, c.title))
    print("total: %d cases" % len(cases))
    return 0


def _bulk_timeout(cases, seconds) -> list:
    """Apply ``--bulk-timeout`` to the cases tagged ``bulk``."""
    if seconds is None:
        return cases
    return [replace(c, timeout=seconds) if "bulk" in c.tags else c
            for c in cases]


def _shell_names(shells, names):
    if names and len(names) != len(shells):
        raise SystemExit("give one --name per --shell (%d shells, %d names)"
                         % (len(shells), len(names)))
    out = list(names) if names else [os.path.basename(s) for s in shells]
    seen = {}
    for i, n in enumerate(out):
        if n in seen:
            seen[n] += 1
            out[i] = "%s-%d" % (n, seen[n])
        else:
            seen[n] = 0
    return out


def _parse_env(items) -> dict:
    env = {}
    for item in items or ():
        k, sep, v = item.partition("=")
        if not sep or not k:
            raise SystemExit("--env expects KEY=VALUE, got %r" % item)
        env[k] = v
    return env


def _progress(i, n, cid, names, results):
    if len(names) == 1:
        r = results[0]
        print("[%d/%d] %-46s %-13s %s" % (
            i, n, r.id, r.status,
            ("%.0f ns/op" % r.ns_per_op) if r.status == "ok" else r.error),
            flush=True)
        return
    parts = []
    for name, r in zip(names, results):
        if r.status == "ok":
            v = r.slope_ns_per_op if r.iters_lo else r.ns_per_op
            parts.append("%s=%.0f" % (name, v))
        else:
            parts.append("%s=%s" % (name, r.status))
    print("[%d/%d] %-46s %s" % (i, n, cid, "  ".join(parts)), flush=True)


def cmd_run(args) -> int:
    cases = _bulk_timeout(_filter(load_cases(), args), args.bulk_timeout)
    shells = [os.path.abspath(s) for s in args.shell]
    for s in shells:
        if not os.path.isfile(s):
            print("shell not found: %s" % s, file=sys.stderr)
            return 2
    names = _shell_names(shells, args.name)
    if args.save_baseline and len(shells) > 1:
        print("--save-baseline needs exactly one --shell", file=sys.stderr)
        return 2
    try:
        caps = resolve_caps(args.caps)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    extra_env = _parse_env(args.env)
    path_prepend = [os.path.abspath(p) for p in (args.path_prepend or ())]
    if args.workroot:
        os.makedirs(args.workroot, exist_ok=True)
    root = tempfile.mkdtemp(prefix="benchsuite-", dir=args.workroot or None)
    stamp = args.resume or datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    os.makedirs(args.out, exist_ok=True)
    # Checkpoint: every finished case is appended to <stamp>-<name>.partial
    # .jsonl at once, so a long run that is killed keeps what it measured;
    # `--resume STAMP` skips the cases already recorded for every shell.
    partial = [os.path.join(args.out, "%s-%s.partial.jsonl" % (stamp, n))
               for n in names]
    done = [_read_partial(p) if args.resume else {} for p in partial]
    if not (args.resume or args.verify_only):
        print("run stamp %s (if interrupted: --resume %s)" % (stamp, stamp),
              flush=True)
    runners = []
    for shell, name in zip(shells, names):
        sub = os.path.join(root, re.sub(r"[^\w.-]", "_", name)) \
            if len(shells) > 1 else root
        runners.append(Runner(shell, reps=args.reps, warmup=args.warmup,
                              root=sub, caps=caps, slope=args.slope,
                              target_ns=int(args.target_ms * 1e6),
                              extra_env=extra_env, path_prepend=path_prepend,
                              priority=args.priority, console=args.console,
                              autorange_down=args.autorange_down))
    host = host_meta()
    metas = []
    for shell, name, runner in zip(shells, names, runners):
        meta = {"tool": "benchsuite %s" % __version__, "shell": shell,
                "shell_name": name, "shell_version": shell_version(shell),
                **shell_identity(shell, runner.base_env()),
                "started": datetime.datetime.now().isoformat(timespec="seconds"),
                "reps": args.reps, "warmup": args.warmup,
                "slope": args.slope, "target_run_ms": args.target_ms,
                "autorange_down": args.autorange_down,
                "caps": "all" if caps is None else sorted(caps),
                "priority": args.priority if os.name == "nt" else "normal",
                **host}
        if os.name == "nt":
            meta["console"] = args.console
            meta["console_attached"] = (False if args.console == "detached"
                                        else runner_has_console())
        if args.bulk_timeout is not None:
            meta["bulk_timeout_s"] = args.bulk_timeout
        if args.slope:
            meta["slope_divisor"] = SLOPE_DIVISOR
        if extra_env:
            meta["env_overrides"] = extra_env
        if path_prepend:
            meta["path_prepend"] = path_prepend
        if len(shells) > 1:
            meta["interleaved_with"] = [n for n in names if n != name]
        if args.resume:
            meta["resumed"] = True
        metas.append(meta)
    try:
        if args.verify_only:
            return _verify_only(cases, names, runners)
        results = [[] for _ in shells]
        for i, case in enumerate(cases, 1):
            if all(case.id in d for d in done):
                for acc, d in zip(results, done):
                    acc.append(d[case.id])
                print("[%d/%d] %-46s (resumed)" % (i, len(cases), case.id),
                      flush=True)
                continue
            rs = run_interleaved(runners, case)
            for acc, r, path in zip(results, rs, partial):
                acc.append(r)
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r.to_dict()) + "\n")
            _progress(i, len(cases), case.id, names, rs)
    finally:
        if args.keep_work:
            print("workdir kept: %s" % root)
        else:
            shutil.rmtree(root, ignore_errors=True)
    end_quiet = quietness()
    rc = 0
    for name, meta, res, path in zip(names, metas, results, partial):
        meta["quiet_at_end"] = end_quiet
        base = os.path.join(args.out, "%s-%s" % (stamp, name))
        with open(base + ".json", "w", encoding="utf-8") as f:
            f.write(dump_json(meta, res))
        with open(base + ".csv", "w", encoding="utf-8", newline="") as f:
            f.write(dump_csv(res))
        with open(base + ".md", "w", encoding="utf-8") as f:
            f.write(dump_markdown(meta, res))
        status = [r.status if hasattr(r, "status") else r["status"]
                  for r in res]
        ok = status.count("ok")
        na = status.count("inapplicable")
        print("wrote %s.{json,csv,md}  (%d ok / %d inapplicable / %d total)"
              % (base, ok, na, len(res)))
        if os.path.exists(path):
            os.remove(path)            # the final files supersede it
        if not ok:
            rc = 1
        if args.save_baseline:
            with open(args.save_baseline, "w", encoding="utf-8") as f:
                f.write(dump_json(meta, res))
            print("baseline saved: %s" % args.save_baseline)
    return rc


def _read_partial(path: str) -> dict:
    """Case id -> result dict from a checkpoint file (missing file: {})."""
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    d = json.loads(line)
                    out[d["id"]] = d
    return out


def _verify_only(cases, names, runners) -> int:
    bad_total = 0
    for name, runner in zip(names, runners):
        bad = na = 0
        for i, case in enumerate(cases, 1):
            r = runner.verify_case(case)
            if r.status == "inapplicable":
                na += 1
            elif r.status != "ok":
                bad += 1
                print("[%d/%d] %s %-46s %-13s %s" % (
                    i, len(cases), name, r.id, r.status, r.error), flush=True)
        print("verify-only %s: %d ok / %d failed / %d inapplicable / %d total"
              % (name, len(cases) - bad - na, bad, na, len(cases)))
        bad_total += bad
    return 1 if bad_total else 0


def _load(path):
    with open(path, encoding="utf-8") as f:
        return load_json(f.read())


def _pairing(a, b, args, same_shell_expected):
    errors, warnings = pairing_problems(a["meta"], b["meta"],
                                        same_shell_expected)
    for w in warnings:
        print("WARNING: %s" % w, file=sys.stderr)
    for e in errors:
        print("ERROR: %s" % e, file=sys.stderr)
    if errors and not args.allow_cross_platform:
        print("refusing to pair (pass --allow-cross-platform to override)",
              file=sys.stderr)
        return None
    return warnings + ["%s (overridden)" % e for e in errors]


def cmd_compare(args) -> int:
    new, base = _load(args.new), _load(args.baseline)
    if _pairing(new, base, args, same_shell_expected=True) is None:
        return 2
    rows = flag_rows(compare(new, base, args.metric), args.threshold)
    bad = [r for r in rows if r["flag"] == "REGRESSION"]
    print("| case | baseline | new | delta | flag |")
    print("|---|---|---|---|---|")
    for r in sorted(rows, key=lambda x: -(x["delta_pct"] or 0)):
        print("| %s | %s | %s | %s | %s |" % (
            r["id"],
            "-" if r["base_ns"] is None or r["base_ns"] != r["base_ns"]
            else "%.0f" % r["base_ns"],
            "-" if r["new_ns"] is None or r["new_ns"] != r["new_ns"]
            else "%.0f" % r["new_ns"],
            "-" if r["delta_pct"] is None else "%+.1f%%" % r["delta_pct"],
            r["flag"]))
    print("regressions beyond %.1f%% (%s): %d" % (args.threshold, args.metric,
                                                  len(bad)))
    return 1 if bad else 0


def cmd_gap(args) -> int:
    subj, ref = _load(args.subject), _load(args.reference)
    warnings = _pairing(subj, ref, args, same_shell_expected=False)
    if warnings is None:
        return 2
    rows = compare(subj, ref, args.metric)
    text = gap_tiers(rows, subj["meta"].get("shell_name", "subject"),
                     ref["meta"].get("shell_name", "reference"),
                     metric=args.metric, warnings=warnings)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote %s" % args.out)
    else:
        print(text)
    return 0


def _add_filters(p):
    p.add_argument("--category")
    p.add_argument("--tag")
    p.add_argument("--skip-tag", help="leave out cases with this tag")
    p.add_argument("--filter", help="regex searched in case ids")
    p.add_argument("--select", metavar="FILE",
                   help="file of id regexes, one per line (union)")
    p.add_argument("--limit", type=int)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="benchsuite")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    _add_filters(p)
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("run")
    p.add_argument("--shell", required=True, action="append",
                   help="shell binary; repeat to time several shells "
                        "interleaved in one pass")
    p.add_argument("--name", action="append",
                   help="result name per --shell (default: file name)")
    p.add_argument("--out", default="results")
    p.add_argument("--reps", type=int, default=5)
    p.add_argument("--warmup", type=int, default=1)
    _add_filters(p)
    p.add_argument("--bulk-timeout", type=float, metavar="SEC",
                   help="limit per repetition for cases tagged 'bulk' "
                        "(default: the case's own, 900 s)")
    p.add_argument("--verify-only", action="store_true",
                   help="run each case once, check status/output, no timing")
    p.add_argument("--save-baseline")
    p.add_argument("--caps", default="auto",
                   help="platform capabilities provided: auto (this host's "
                        "profile), all (run everything), a profile name "
                        "(linux, android, darwin, windows) or a comma list; "
                        "cases needing a missing cap:* are reported "
                        "'inapplicable' and not run")
    p.add_argument("--slope", action="store_true",
                   help="also time scalable cases at iters/%d and report the "
                        "marginal per-op cost (start-up/setup cancel)"
                        % SLOPE_DIVISOR)
    p.add_argument("--target-ms", type=float, default=200.0,
                   help="autorange target per repetition (default 200)")
    p.add_argument("--autorange-down", action="store_true",
                   help="also shrink loop cases whose probe run exceeds 4x "
                        "the target (floor 100 iters); pair with --slope")
    p.add_argument("--workroot", metavar="DIR",
                   help="parent dir for case workdirs (default: system temp)")
    p.add_argument("--keep-work", action="store_true",
                   help="keep the case workdirs instead of deleting them")
    p.add_argument("--env", action="append", metavar="KEY=VALUE",
                   help="extra environment for every shell (repeatable)")
    p.add_argument("--path-prepend", action="append", metavar="DIR",
                   help="prepend DIR to PATH for every shell (repeatable); "
                        "use it to give all shells the same external tools")
    p.add_argument("--priority", choices=sorted(PRIORITY_CLASSES),
                   default="normal",
                   help="Windows only: priority class of the measured shell "
                        "(use 'above' on a machine shared with builds)")
    p.add_argument("--console", choices=("inherit", "detached"),
                   default="inherit",
                   help="Windows only: shell inherits the runner's console "
                        "(default; what a terminal user gets) or runs with "
                        "none -- for output-path A/B (console children then "
                        "allocate their own consoles)")
    p.add_argument("--resume", metavar="STAMP",
                   help="continue an interrupted run: reuse its stamp and "
                        "skip cases already in its .partial.jsonl files")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("compare")
    p.add_argument("new")
    p.add_argument("--baseline", required=True)
    p.add_argument("--threshold", type=float, default=5.0)
    p.add_argument("--metric", choices=sorted(METRICS), default="wall")
    p.add_argument("--allow-cross-platform", action="store_true")
    p.set_defaults(fn=cmd_compare)

    p = sub.add_parser("gap")
    p.add_argument("subject")
    p.add_argument("reference")
    p.add_argument("--out")
    p.add_argument("--metric", choices=sorted(METRICS), default="wall")
    p.add_argument("--allow-cross-platform", action="store_true")
    p.set_defaults(fn=cmd_gap)

    args = ap.parse_args(argv)
    return args.fn(args)
