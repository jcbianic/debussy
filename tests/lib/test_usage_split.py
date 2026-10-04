import unittest

from tests import support  # noqa: F401  (bin/lib on sys.path)
import usage_split as U


class Purpose(unittest.TestCase):
    def test_table(self):
        for role, thread, want in U.TABLE:
            with self.subTest(role=role, thread=thread):
                self.assertEqual(U.purpose(role, thread), want)

    def test_rule_order(self):
        # A department's proposal thread is self-improvement, not its conversation (rule 1 before 4).
        self.assertEqual(U.purpose("dept-product", "proposal-x"), "auto-amélioration")
        self.assertEqual(U.purpose("improve-x", "scope-1.3.11"), "auto-amélioration")
        # The governor's release threads count in the release (rule 3 before 4).
        self.assertEqual(U.purpose("governor", "scope-1.3.11"), "release")
        # An empty thread is no thread: a tick wake.
        self.assertEqual(U.purpose("governor", ""), "auto-guidage")

    def test_family_is_whole_prefix(self):
        self.assertEqual(U.purpose("reviewer", None), "autre")
        self.assertEqual(U.purpose("department", None), "autre")
        self.assertEqual(U.purpose("dept-ops", None), "conversation")
        self.assertEqual(U.purpose(None, None), "autre")


class Split(unittest.TestCase):
    def test_sorted_by_cost_none_counts_zero(self):
        got = U.split([
            {"role": "governor", "cost_usd": 1.0},
            {"role": "build-1", "cost_usd": 3.0},
            {"role": "build-2", "cost_usd": None},
            {"role": "dept-ops", "thread": "dept-ops"},
        ])
        self.assertEqual(list(got), ["release", "auto-guidage", "conversation"])
        self.assertEqual(got, {
            "release": {"n": 2, "cost_usd": 3.0, "pct": 75},
            "auto-guidage": {"n": 1, "cost_usd": 1.0, "pct": 25},
            "conversation": {"n": 1, "cost_usd": 0.0, "pct": 0},
        })

    def test_zero_total(self):
        self.assertEqual(U.split([{"role": "x", "cost_usd": 0}]), {"autre": {"n": 1, "cost_usd": 0.0, "pct": 0}})
        self.assertEqual(U.split([]), {})
