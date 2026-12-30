#!/usr/bin/env python3
"""Pin the reference output of the coverage and macro cases.

    python3 tools/pin_expect.py --shell /path/to/gnu-bash-5.3.20 [--check]

Runs every ``cov1`` case at two iteration counts under the reference shell and
writes its stdout to generators/cov_expect.json. A case that exits with the
wrong status, prints nothing, or prints something that depends on the
iteration count is an error, and then nothing is written. ``--check``
compares with the existing pins instead of writing.
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchsuite.cli import load_cases  # noqa: E402
from benchsuite.proctime import launch  # noqa: E402
from benchsuite.runner import Runner  # noqa: E402
from generators.cov_common import EXPECT_PATH, PINS  # noqa: E402


def outputs(shell, case, root):
    """(stdout, problem) for one case."""
    counts = [case.iters]
    if case.kind == "loop":
        counts = [1, 2] if "bulk" in case.tags else [2, 5]
    seen = []
    for n in counts:
        runner = Runner(shell, root=os.path.join(root, str(n)))
        workdir = runner.workdir_for(case)
        argv, env = runner._prepare(case.with_iters(n), workdir)
        r = launch(argv, cwd=workdir, env=env, timeout=case.timeout,
                   capture="stdout")
        shutil.rmtree(workdir, ignore_errors=True)
        if r.err or r.rc != case.expect_rc:
            return None, "%s at %d iterations" % (r.err or "rc=%s" % r.rc, n)
        seen.append(r.out.decode("utf-8"))
    if not seen[0].strip():
        return None, "prints nothing"
    if len(set(seen)) > 1:
        return None, "output depends on the iteration count: %r" % seen
    return seen[0], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shell", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    shell = os.path.abspath(args.shell)
    cases = [c for c in load_cases() if "cov1" in c.tags]
    root = tempfile.mkdtemp(prefix="pin-expect-")
    try:
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as ex:
            got = list(ex.map(lambda c: outputs(shell, c, root), cases))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    bad = ["%s: %s" % (c.id, why) for c, (_, why) in zip(cases, got) if why]
    pins = {c.id: out for c, (out, why) in zip(cases, got) if not why}
    if args.check:
        bad += ["%s: pinned %r, got %r" % (i, PINS.get(i), pins.get(i))
                for i in sorted(set(PINS) | set(pins))
                if PINS.get(i) != pins.get(i)]
    for line in bad:
        print(line)
    print("%d cases, %d problems" % (len(cases), len(bad)))
    if bad:
        return 1
    if not args.check:
        with open(EXPECT_PATH, "w", encoding="utf-8", newline="\n") as f:
            json.dump(pins, f, indent=0, sort_keys=True, ensure_ascii=True)
            f.write("\n")
        print("wrote %s" % EXPECT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
