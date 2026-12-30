"""CPU accounting regressions for the benchsuite runner and its exports."""

import csv
import io
import json
import math
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchsuite import report
from benchsuite.model import Case
from benchsuite.proctime import Launch
from benchsuite.runner import Runner


def sample(scope, ns):
    return Launch(400_000_000, ns, 0 if ns is not None else None, 0, b"", None, scope)


TREE = sample("tree", 312_500_000)
PROCESS = sample("process", 93_750_000)
MISSING = sample(None, None)


class CpuScopeTest(unittest.TestCase):
    def measure(self, *runs, slope=False):
        with tempfile.TemporaryDirectory() as root:
            case = Case("local.cpu", "cpu", "local", kind="script" if slope else "process",
                        body="echo {iters}", iters=7, autorange=False)
            runner = Runner(sys.executable, root=root, warmup=0, slope=slope,
                            reps=1 if slope else len(runs))
            # The first launch verifies correctness and must not affect accounting.
            with patch.object(runner, "_launch", side_effect=[TREE, *runs]):
                return runner.run_case(case)

    def check_unavailable(self, result, scope):
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.cpu_scope, scope)
        self.assertTrue(math.isfinite(result.ns_per_op))
        self.assertTrue(math.isnan(result.cpu_ns_per_op))
        row = json.loads(report.dump_json({}, [result]))["results"][0]
        self.assertEqual(row["cpu_scope"], scope)
        self.assertIsNone(row["cpu_ns_per_op"])
        self.assertIsNone(row["cpu_slope_ns_per_op"])
        csv_row = next(csv.DictReader(io.StringIO(report.dump_csv([result]))))
        self.assertEqual(csv_row["cpu_ns_per_op"], "")
        self.assertEqual(csv_row["cpu_scope"], scope)
        self.assertIn(scope, report.dump_markdown({}, [result]))

    def test_mixed_never_publishes_a_combined_median(self):
        for runs in [(PROCESS, TREE), (TREE, PROCESS), (TREE, PROCESS, TREE),
                     (TREE, MISSING), (MISSING, TREE)]:
            with self.subTest(runs=runs):
                r = self.measure(*runs)
                self.check_unavailable(r, "mixed")
                self.assertEqual(r.cpu_ns, [x.user_ns for x in runs])
                self.assertEqual(r.cpu_scopes, [x.cpu_scope or "unsupported" for x in runs])

    def test_missing_counters(self):
        self.check_unavailable(self.measure(MISSING, MISSING), "unsupported")

    def test_scope_change_across_slope_arms(self):
        r = self.measure(TREE, PROCESS, slope=True)
        self.check_unavailable(r, "mixed")
        self.assertEqual(r.cpu_lo_scopes, ["process"])
        self.assertTrue(math.isnan(r.cpu_slope_ns_per_op))
        self.assertEqual(r.slope_ns_per_op, 0)

    def test_homogeneous_cpu_including_zero(self):
        for launch in (TREE, PROCESS, sample("tree", 0)):
            r = self.measure(launch, launch)
            self.assertEqual(r.cpu_scope, launch.cpu_scope)
            self.assertEqual(r.cpu_ns_per_op, launch.user_ns)
            self.assertEqual(r.to_dict()["cpu_ns_per_op"], launch.user_ns)

    def test_homogeneous_slope(self):
        r = self.measure(TREE, sample("tree", 12_500_000), slope=True)
        self.assertEqual(r.cpu_scope, "tree")
        self.assertEqual(r.cpu_scopes, ["tree"])
        self.assertEqual(r.cpu_lo_scopes, ["tree"])
        self.assertEqual(r.cpu_slope_ns_per_op, 50_000_000)

    def test_failed_run_clears_sample_metadata(self):
        r = self.measure(TREE, PROCESS._replace(rc=1))
        self.assertEqual(r.status, "verify-failed")
        self.assertEqual((r.cpu_scope, r.cpu_ns, r.cpu_scopes), ("", [], []))
