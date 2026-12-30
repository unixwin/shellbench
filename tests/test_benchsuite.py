"""Harness self-tests (standard library only; no shell under test needed).

Run: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchsuite import hostinfo, proctime  # noqa: E402
from benchsuite.cli import _bulk_timeout, _filter, _read_partial, load_cases  # noqa: E402
from benchsuite.model import Case, CaseResult  # noqa: E402
from benchsuite.report import compare, dump_csv, dump_json, gap_tiers  # noqa: E402
from benchsuite.runner import (SLOPE_DIVISOR, Runner, run_interleaved,  # noqa: E402
                               slope_capable)


def res(**kw):
    base = dict(id="x.a", title="t", category="x", kind="loop", iters=7000,
                runs_ns=[])
    base.update(kw)
    return CaseResult(**base)


class MetricsTest(unittest.TestCase):
    def test_slope_cancels_fixed_cost(self):
        # 20 ms start-up + 3 us/op, timed at 7000 and 1000 iterations
        hi = [20e6 + 7000 * 3000 + d for d in (0, 1e5, 2e5)]
        lo = [20e6 + 1000 * 3000 + d for d in (0, 1e5, 2e5)]
        r = res(runs_ns=hi, runs_lo_ns=lo, iters_lo=1000)
        self.assertAlmostEqual(r.slope_ns_per_op, 3000.0, places=6)
        self.assertAlmostEqual(r.slope_min_ns_per_op, 3000.0, places=6)
        # the historical wall/iters figure carries the start-up share
        self.assertGreater(r.ns_per_op, 3000 + 2800)

    def test_slope_missing_arm_is_nan(self):
        r = res(runs_ns=[1.0, 2.0])
        self.assertTrue(math.isnan(r.slope_ns_per_op))
        self.assertTrue(math.isnan(r.cpu_ns_per_op))

    def test_cpu_ignores_unknown_samples(self):
        r = res(iters=10, cpu_ns=[None, 100.0, 300.0])
        self.assertEqual(r.cpu_ns_per_op, 20.0)

    def test_process_kind_is_per_launch(self):
        r = res(kind="process", iters=1, runs_ns=[5.0, 7.0, 6.0])
        self.assertEqual(r.ns_per_op, 6.0)
        self.assertEqual(r.min_ns_per_op, 5.0)

    def test_dict_roundtrip_through_reports(self):
        r = res(runs_ns=[7e6, 8e6], runs_lo_ns=[1e6, 1.2e6], iters_lo=1000,
                cpu_ns=[7e6, 8e6], cpu_lo_ns=[1e6, 1e6])
        d = json.loads(json.dumps(r.to_dict()))
        self.assertIn("slope_ns_per_op", d)
        text = dump_json({"shell_name": "s"}, [r, d])   # objects and dicts
        self.assertEqual(len(json.loads(text)["results"]), 2)
        self.assertIn("slope_min_ns_per_op", dump_csv([r, d]).splitlines()[0])


class CompareTest(unittest.TestCase):
    def run_of(self, **fields):
        row = dict(id="x.a", category="x", status="ok", ns_per_op=10.0,
                   slope_ns_per_op=4.0)
        row.update(fields)
        return {"meta": {}, "results": [row]}

    def test_metric_selection(self):
        rows = compare(self.run_of(), self.run_of(ns_per_op=5.0,
                                                  slope_ns_per_op=8.0))
        self.assertAlmostEqual(rows[0]["ratio"], 2.0)
        rows = compare(self.run_of(), self.run_of(ns_per_op=5.0,
                                                  slope_ns_per_op=8.0),
                       metric="slope")
        self.assertAlmostEqual(rows[0]["ratio"], 0.5)

    def test_nonpositive_or_missing_metric_is_unmeasurable(self):
        for bad in (-1.0, 0.0, float("nan"), None):
            rows = compare(self.run_of(slope_ns_per_op=bad), self.run_of(),
                           metric="slope")
            self.assertIsNone(rows[0]["ratio"], bad)
            self.assertEqual(rows[0]["new_status"], "no-slope")

    def test_gap_table_prints_warnings(self):
        rows = compare(self.run_of(), self.run_of())
        text = gap_tiers(rows, "a", "b", warnings=["same binary"])
        self.assertIn("**WARNING:** same binary", text)


    def test_scripts_are_not_averaged(self):
        new, base = self.run_of(category="macro", iters=10), self.run_of()
        text = gap_tiers(compare(new, base), "a", "b")
        rollup = text.split("## By category")[1].split("## Scripts")[0]
        self.assertNotIn("macro", rollup)
        self.assertIn("| x.a | 100 ns | 100 ns | +0.0 ms | 1.000 |", text)

    def test_timeout_shows_its_limit(self):
        new = self.run_of(status="timeout",
                          error="verify run timeout after 900 s")
        text = gap_tiers(compare(new, self.run_of()), "a", "b")
        self.assertIn("- x.a (a: verify run timeout after 900 s / b: ok)",
                      text)


class HostInfoTest(unittest.TestCase):
    def test_caps_resolution(self):
        self.assertIsNone(hostinfo.resolve_caps("all"))
        self.assertEqual(hostinfo.resolve_caps("windows"),
                         hostinfo.PROFILES["windows"])
        self.assertEqual(hostinfo.resolve_caps("devfs,cap:posix-path"),
                         frozenset({"cap:devfs", "cap:posix-path"}))
        with self.assertRaises(ValueError):
            hostinfo.resolve_caps("no-such-cap")

    def test_missing_caps(self):
        c = Case(id="x.a", title="t", category="x",
                 tags=("v2", "cap:devfs", "cap:posix-signals"))
        self.assertEqual(hostinfo.missing_caps(c, hostinfo.PROFILES["windows"]),
                         ("cap:posix-signals",))
        self.assertEqual(hostinfo.missing_caps(c, None), ())
        self.assertEqual(hostinfo.missing_caps(c, hostinfo.PROFILES["linux"]), ())

    def test_platform_key_of_legacy_meta(self):
        self.assertEqual(hostinfo.platform_key_of(
            {"platform": "Linux-7.0.0-38-generic-x86_64-with-glibc2.43",
             "machine": "x86_64"}), "linux-x86_64")
        self.assertEqual(hostinfo.platform_key_of(
            {"platform": "Windows-10-10.0.19045-SP0", "machine": "AMD64"}),
            "windows-x86_64")
        self.assertEqual(hostinfo.platform_key_of({"platform_key": "k"}), "k")

    def test_pairing_rules(self):
        lin = {"platform_key": "linux-x86_64", "shell_sha256": "a"}
        win = {"platform_key": "windows-x86_64", "shell_sha256": "b"}
        errs, _ = hostinfo.pairing_problems(lin, win)
        self.assertTrue(errs)
        fwd = {"platform_key": "linux-x86_64", "shell_sha256": "c",
               "shell_self_sha256": "a"}            # launcher forwarding to a
        errs, warns = hostinfo.pairing_problems(lin, fwd)
        self.assertFalse(errs)
        self.assertTrue(any("SAME executable" in w for w in warns))
        errs, warns = hostinfo.pairing_problems(lin, dict(lin),
                                                same_shell_expected=True)
        self.assertEqual((errs, warns), ([], []))

    def test_shell_path(self):
        p = hostinfo.shell_path(os.path.join("a", "b"))
        self.assertNotIn("\\", p)

    def test_msys_self_path(self):
        if os.name == "nt":
            self.assertEqual(hostinfo._host_path_from_shell("/d/x/bash.exe"),
                             "d:/x/bash.exe")
        # a POSIX path that is not a drive spelling is left alone everywhere
        self.assertEqual(hostinfo._host_path_from_shell("/usr/bin/bash"),
                         "/usr/bin/bash")


class CorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = load_cases()            # also asserts unique ids

    def test_probe_category_ids_are_stable_names(self):
        probes = [c for c in self.cases if c.category == "probe"]
        self.assertGreaterEqual(len(probes), 30)
        for c in probes:
            self.assertRegex(c.id, r"^probe\.[a-z0-9_]+$")

    def test_bars_reference_existing_probes(self):
        from generators.probe_gen import BARS, MARGINAL_BARS, MARGINALS
        ids = {c.id for c in self.cases}
        for pid in list(BARS) + list(MARGINAL_BARS) + list(MARGINALS):
            self.assertIn(pid, ids)
        for base, _bar, _issue in MARGINAL_BARS.values():
            self.assertIn(base, ids)
        for base, _what in MARGINALS.values():
            self.assertIn(base, ids)
            self.assertNotEqual(base, "probe.colon",
                                "bare ':' is fast-driven in rubash; not a base")

    def test_coverage_cases_stay_out_of_hotloop(self):
        cov = [c for c in self.cases if "cov1" in c.tags]
        self.assertEqual(len(cov), 435)
        self.assertEqual(sum(c.category == "macro" for c in cov), 5)
        for c in cov:
            self.assertRegex(c.id, r"^(cov|macro)\.")
            self.assertNotEqual(c.category, "hotloop")
            self.assertNotIn("hotloop", c.tags)
            self.assertNotIn("v2", c.tags)

    def test_coverage_cases_are_pinned(self):
        from generators.cov_common import PINS
        cov = {c.id: c for c in self.cases if "cov1" in c.tags}
        self.assertEqual(set(cov), set(PINS))
        for cid, c in cov.items():
            self.assertRegex(PINS[cid], c.expect_out)
            self.assertRegex("Terminated\n" + PINS[cid], c.expect_out)
            self.assertNotRegex(PINS[cid] + "#\n", c.expect_out)
            self.assertNotRegex("#" + PINS[cid], c.expect_out)

    def test_bulk_cases_have_the_long_limit(self):
        for c in self.cases:
            if "bulk" in c.tags:
                self.assertEqual(c.timeout, 900.0, c.id)
        bulk = {c.id for c in self.cases if "bulk" in c.tags}
        self.assertTrue({c.id for c in self.cases
                         if re.search(r"^cov\.mapf_.*_10kl$", c.id)} <= bulk)
        some = [c for c in self.cases if c.id == "cov.mapf_file_C1_10kl"
                or c.id == "probe.true"]
        limits = {c.id: c.timeout for c in _bulk_timeout(some, 60.0)}
        self.assertEqual(limits, {"cov.mapf_file_C1_10kl": 60.0,
                                  "probe.true": 180.0})

    def test_cap_tags_cover_v1_cases(self):
        trap = [c for c in self.cases if c.id == "jobs.trap_set_clear"]
        self.assertTrue(trap and "cap:posix-signals" in trap[0].tags)

    def test_slope_capability(self):
        by = {c.id: c for c in self.cases}
        self.assertTrue(slope_capable(by["probe.colon_arg"]))
        self.assertTrue(slope_capable(by["probe.drv_while_test"]))
        self.assertFalse(any(slope_capable(c) for c in self.cases
                             if c.kind == "process"))

    def test_select_file_filter(self):
        class A:
            category = tag = skip_tag = filter = limit = None
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "panel.txt")
            with open(p, "w") as f:
                f.write("# comment\n^probe\\.colon_arg$\n\n^probe\\.true$\n")
            a = A()
            a.select = p
            self.assertEqual(sorted(c.id for c in _filter(self.cases, a)),
                             ["probe.colon_arg", "probe.true"])


class RunnerTest(unittest.TestCase):
    def test_inapplicable_case_is_not_run(self):
        with tempfile.TemporaryDirectory() as d:
            r = Runner(sys.executable, root=d,
                       caps=hostinfo.PROFILES["windows"])
            c = Case(id="x.sig", title="t", category="x", body="kill -USR1 $$",
                     tags=("cap:posix-signals",))
            out = run_interleaved([r], c)[0]
            self.assertEqual(out.status, "inapplicable")
            self.assertEqual(out.runs_ns, [])

    def test_timeout_names_the_limit(self):
        with tempfile.TemporaryDirectory() as d:
            r = Runner("sh", root=d)
            c = Case(id="x.slow", title="t", category="x", kind="script",
                     body="sleep 30", timeout=1.0)
            out = r.run_case(c)
        self.assertEqual((out.status, out.error, out.runs_ns),
                         ("timeout", "verify run timeout after 1 s", []))

    def test_forced_locale_and_path_prepend(self):
        r = Runner("sh", root=tempfile.gettempdir(), extra_env={"K": "V"},
                   path_prepend=("/opt/x",))
        env = r.base_env()
        self.assertEqual(env["LC_ALL"], "C")
        self.assertEqual(env["K"], "V")
        self.assertTrue(env["PATH"].startswith("/opt/x" + os.pathsep))

    def test_slope_divisor(self):
        self.assertEqual(SLOPE_DIVISOR, 7)

    def test_measured_launch(self):
        r = proctime.launch([sys.executable, "-c", "print('ok')"],
                            capture=True, timeout=60)
        self.assertIsNone(r.err)
        self.assertEqual(r.rc, 0)
        self.assertIn(b"ok", r.out)
        self.assertGreater(r.wall_ns, 0)
        if r.user_ns is not None:
            self.assertIn(r.cpu_scope, ("tree", "process"))

    def test_launch_timeout_kills(self):
        r = proctime.launch([sys.executable, "-c",
                             "import time; time.sleep(30)"], timeout=1)
        self.assertEqual(r.err, "timeout")


class CheckpointTest(unittest.TestCase):
    def test_read_partial_last_line_wins(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s-x.partial.jsonl")
            with open(p, "w") as f:
                f.write(json.dumps({"id": "a", "status": "error"}) + "\n")
                f.write(json.dumps({"id": "a", "status": "ok",
                                    "ns_per_op": float("nan")}) + "\n\n")
            got = _read_partial(p)
            self.assertEqual(got["a"]["status"], "ok")
            self.assertEqual(_read_partial(os.path.join(d, "missing")), {})


if __name__ == "__main__":
    unittest.main()
