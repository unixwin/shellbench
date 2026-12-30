#!/usr/bin/env python3
"""Identify the acceptance corpus of this checkout (docs/CENSUS.md).

    python3 tools/acceptance_corpus.py          # rev, count, fingerprint
    python3 tools/acceptance_corpus.py --ids    # the case ids, one per line

The fingerprint covers everything that decides what a case runs: script text,
fixtures, environment, iteration count, limits and expected result. Two
checkouts with the same fingerprint measure the same thing.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchsuite.cli import _read_select, load_cases  # noqa: E402
from benchsuite.compile import render_script  # noqa: E402
from benchsuite.fixtures import materialize  # noqa: E402

PANEL = os.path.join(ROOT, "tools", "panels", "acceptance.txt")


def acceptance_cases() -> list:
    pats = _read_select(PANEL)
    return sorted((c for c in load_cases()
                   if any(p.search(c.id) for p in pats)), key=lambda c: c.id)


def fingerprint(cases) -> str:
    rows = [[c.id, c.kind, render_script(c), c.argv, c.env,
             [[name, materialize(text)] for name, text in c.files],
             c.iters, c.autorange, c.timeout, c.expect_rc, c.expect_out]
            for c in cases]
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()


def _git(*args) -> str:
    return subprocess.run(["git", "-C", ROOT] + list(args), check=True,
                          stdout=subprocess.PIPE).stdout.decode().strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", action="store_true")
    cases = acceptance_cases()
    if ap.parse_args().ids:
        print("\n".join(c.id for c in cases))
        return 0
    dirty = " (modified)" if _git("status", "--porcelain") else ""
    print("shellbench_rev: %s%s" % (_git("rev-parse", "HEAD"), dirty))
    print("acceptance_cases: %d" % len(cases))
    print("acceptance_fingerprint: %s" % fingerprint(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
