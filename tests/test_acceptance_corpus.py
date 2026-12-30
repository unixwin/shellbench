"""The acceptance corpus must not change by accident (docs/CENSUS.md)."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.acceptance_corpus import acceptance_cases, fingerprint  # noqa: E402

COUNT = 1771
FINGERPRINT = ("089f59e3ddfd6b859d2df963c820e692"
               "b0fd4b9b70720c45213743a18d6df04c")


class AcceptanceCorpusTest(unittest.TestCase):
    def test_corpus_is_unchanged(self):
        cases = acceptance_cases()
        self.assertEqual(len(cases), COUNT)
        self.assertEqual(
            fingerprint(cases), FINGERPRINT,
            "an acceptance case changed: earlier censuses are no longer "
            "comparable. If that is intended, update this value and add a "
            "row to the table in docs/CENSUS.md")


if __name__ == "__main__":
    unittest.main()
