"""The acceptance corpus must not change by accident (docs/CENSUS.md)."""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchsuite import cli  # noqa: E402
from tools.acceptance_corpus import (  # noqa: E402
    PANEL, acceptance_cases, fingerprint)

COUNT = 1771
FINGERPRINT = ("089f59e3ddfd6b859d2df963c820e692"
               "b0fd4b9b70720c45213743a18d6df04c")


def selected_by(*options):
    """The cases `bench.py run` would run with these options."""
    class Selected(Exception):
        pass

    def stop(cases, _bulk_timeout):
        raise Selected(cases)

    with mock.patch.object(cli, "_bulk_timeout", stop):
        try:
            cli.main(["run", "--shell", sys.executable] + list(options))
        except Selected as e:
            return sorted(e.args[0], key=lambda c: c.id)
    raise AssertionError("bench.py run selected nothing")


class AcceptanceCorpusTest(unittest.TestCase):
    def test_corpus_is_unchanged(self):
        cases = acceptance_cases()
        self.assertEqual(len(cases), COUNT)
        self.assertEqual(
            fingerprint(cases), FINGERPRINT,
            "an acceptance case changed: earlier censuses are no longer "
            "comparable. If that is intended, update this value and add a "
            "row to the table in docs/CENSUS.md")

    def test_documented_commands_run_the_corpus(self):
        for options in (["--select", PANEL], ["--filter", r"^hotloop\."]):
            with self.subTest(options=options):
                self.assertEqual(fingerprint(selected_by(*options)),
                                 FINGERPRINT)

    def test_the_category_alone_is_not_the_corpus(self):
        self.assertGreater(len(selected_by("--category", "hotloop")), COUNT)


if __name__ == "__main__":
    unittest.main()
