"""Macro layer: five complete scripts, kind="script".

These are timed end to end, one process per repetition. Report five separate
ratios: never average them, and never fold them into a loop-case median
(DESIGN.md section 5.1). Bodies live in macro/*.sh beside this module."""

from __future__ import annotations

import os

from benchsuite.model import Case
from generators.cov_common import pinned

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "macro")


def _access(n):
    paths = ("/", "/health", "/static/app.js", "/api/items?id=%d", "/api/users?q=%d", "/login")
    out = []
    for i in range(n):
        p = paths[i * 7 % 6]
        p = p % (i % 50) if "%" in p else p
        status = 500 + i % 4 if i % 97 == 0 else 404 if i % 31 == 0 else 200
        out.append("10.0.%d.%d user%d 2026-12-01 %02d:%02d:%02d %s %d %d %d -\n" % (
            i % 7, i % 250, i % 40, i // 3600 % 24, i // 60 % 60, i % 60, p, status, i * 37 % 1000, i * 113 % 9000))
    return "".join(out)


def _ini(n):
    out = ["host = example.test  # comment\n", "\n", "not a setting\n"]
    for s in range(n):
        out.append("[sec%d]\n" % s)
        out += ["  name = ${section} item\n", "enabled=%s\n" % ("yes" if s % 2 else "no"),
                "path = /opt/a b/%d\n" % s, "# note\n", "level=%d\n" % (s * 3)]
    return "".join(out)


# (name, title, ops, fixtures); ops = input lines or files handled.
SCRIPTS = (
    ("log_pipeline", "log-processing pipeline, 5000 requests", 5000, (("access.log", _access(5000)),)),
    ("text_chain", "text-transform chain, 5000 lines", 5000, (("words.txt", "@gen:words:5000"),)),
    ("find_loop", "find-and-process loop, 120 files", 120, ()),
    ("config_parse", "config-parse loop, 200 sections", 1203, (("app.ini", _ini(200)),)),
    ("build_like", "build-script-like sequence, 24 units", 24, ()),
)


def cases() -> list:
    out = []
    for name, title, ops, files in SCRIPTS:
        with open(os.path.join(_DIR, name + ".sh"), encoding="utf-8") as f:
            body = f.read()
        out.append(Case(id="macro." + name, title="macro " + title, category="macro", kind="script",
                        tags=("macro", "cov1"), body=body, iters=ops, files=files,
                        expect_out=pinned("macro." + name)))
    return out
