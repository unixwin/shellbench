"""Shared plumbing for the coverage families (generators/cov_*_gen.py).

Rows follow the hotloop generators (suffix, title, setup, body, iters,
extra tags, files) plus an ``epilogue`` that prints a digest of what the
last iteration produced. ``cov_expect.json`` pins that digest as printed by
GNU bash 5.3.20, so a shell that does the wrong work fails the verify run
and is never timed. ``tools/pin_expect.py`` rewrites the pins.

These cases are not part of the acceptance corpus. They have their own ids
(``cov.*``), categories (``cov-<family>``) and tag (``cov1``), and carry no
``hotloop`` tag, so no hotloop selection picks them up.

Contract for every row:
- output does not depend on the iteration count;
- temp files live in ``s/`` (made by setup, removed by the epilogue);
- every child is waited for, and every fd closed, in the same iteration
  (rows tagged ``persistent`` hold one fd or coproc for the whole loop).
"""

from __future__ import annotations

import json
import os
import re

from benchsuite.model import Case

# Starting counts. autorange only ever raises them, so they are kept low.
N = 2000            # in-process
N_FILE = 500        # in-process with file open/close
N_SLOW = 200        # fork without exec
N_SPAWN = 60        # external spawn
N_BULK = 3          # 10k lines or ~1 MB per iteration
N_ONE = 1           # 10k lines through a pipe: bash reads those a byte at a time

# A row that starts at this many iterations or fewer does bulk work in each
# one. It is tagged ``bulk`` and gets the longer limit (DESIGN.md section 5.1).
BULK_ITERS = 10
BULK_TIMEOUT = 900.0

# Fixtures: 100 lines (~3.9 KB), 10k lines (~408 KB), 25k lines (~1 MB).
L100 = ("l100.txt", "@gen:lines:100")
L10K = ("l10k.txt", "@gen:lines:10000")
M1 = ("m1.txt", "@gen:lines:25000")
_BY_NAME = {f[0]: f for f in (L100, L10K, M1)}

SUM = "cksum < s/out"

EXPECT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "cov_expect.json")
try:
    with open(EXPECT_PATH, encoding="utf-8") as _f:
        PINS = json.load(_f)
except FileNotFoundError:        # first run of tools/pin_expect.py
    PINS = {}


def pinned(case_id: str) -> str:
    """``expect_out`` regex for a case: its output must end with the pin.

    The verify run merges stderr into the output, and a shell may print
    diagnostics ("Terminated ...") once per iteration before the digest.
    """
    out = PINS.get(case_id)
    return "" if out is None else r"(?:\A|\n)" + re.escape(out) + r"\Z"


class Table:
    def __init__(self, family):
        self.family = family
        self.rows = []

    def add(self, suffix, title, body, setup="", epilogue="", iters=N_SPAWN,
            extra=(), files=()):
        text = "\n".join((setup, body, epilogue))
        fx = tuple(files) + tuple(f for n, f in _BY_NAME.items() if n in text)
        if "s/" in text:
            setup = "mkdir -p s" + ("\n" + setup if setup else "")
            epilogue = (epilogue + "\n" if epilogue else "") + "rm -rf s"
        self.rows.append((suffix, title, setup, body, epilogue, iters,
                          tuple(extra), fx))

    def cases(self) -> list:
        out = []
        for suffix, title, setup, body, epi, iters, extra, files in self.rows:
            cid = "cov.%s_%s" % (self.family, suffix)
            bulk = iters <= BULK_ITERS
            tags = ("generated", "cov1", "cov:" + self.family) + tuple(extra)
            out.append(Case(
                id=cid, title="cov %s" % title,
                category="cov-" + self.family,
                tags=tags + (("bulk",) if bulk else ()),
                setup=setup, body=body, epilogue=epi, iters=iters,
                files=files, expect_out=pinned(cid),
                **({"timeout": BULK_TIMEOUT} if bulk else {})))
        return out
