"""domain/boardmaster_wake.py (SUP-13, design § 11, § 12): whether the tick wakes the Board Master this pass (one test per row
of the wake table, first match wins), what its digest covers, and the brief it hands it. Pure: rows, incidents and `now` built
here."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.domain.boardmaster_wake import Decision, State, board_digest, decide, state_of  # noqa: E402

NOW = datetime(2026, 11, 5, 14, 30, tzinfo=timezone.utc)   # 15:30 in Paris
HOUR = 3600


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def go(state=State(), digest="D1", inbox=(), active=True, running=False, failures=0, last_failure_at=None, what="1 live") -> Decision:
    return decide(state, digest, list(inbox), active=active, running=running, failures=failures, last_failure_at=last_failure_at,
                  now=NOW, every_s=HOUR, backoff_s=HOUR, what=what)


class Decide(unittest.TestCase):
    def test_a_wake_still_running_skips_even_with_an_inbox(self):
        self.assertEqual(go(running=True, inbox=["1.md"]), Decision())

    def test_two_failures_within_the_backoff_hold_it_then_one_try(self):
        self.assertEqual(go(failures=2, last_failure_at=ago(10), inbox=["1.md"]), Decision(held="failed"))
        self.assertTrue(go(failures=2, last_failure_at=ago(61)).wake)

    def test_a_quiet_board_with_no_inbox_wakes_no_one(self):
        self.assertEqual(go(active=False), Decision())

    def test_an_inbox_wakes_it_at_once_whatever_the_interval_and_the_digest(self):
        d = go(State("D1", ago(5)), inbox=["1.md"], active=False)
        self.assertEqual((d.wake, d.reason, d.digest), (True, "urgent: inbox (1)", "D1"))

    def test_one_failure_and_a_changed_digest_is_retried_inside_the_interval(self):
        d = go(State("D0", ago(5)), failures=1)
        self.assertEqual((d.wake, d.reason), (True, "retry"))

    def test_the_digest_it_last_judged_wakes_no_one(self):
        self.assertEqual(go(State("D1", ago(300))), Decision())
        self.assertEqual(go(State("D1", ago(5)), failures=1), Decision())

    def test_a_change_inside_the_interval_waits_and_saves_nothing(self):
        self.assertEqual(go(State("D0", ago(59))), Decision())

    def test_a_change_past_the_interval_wakes_it_and_says_what(self):
        d = go(State("D0", ago(60)), what="2 live, judgment: d14 blocked")
        self.assertEqual((d.wake, d.reason, d.digest), (True, "changed: 2 live, judgment: d14 blocked", "D1"))
        self.assertTrue(go(State()).wake)   # never woken: no interval to wait


class Digest(unittest.TestCase):
    def test_it_ignores_order_and_keys_and_sees_each_part(self):
        base = board_digest([("d2", "moving"), ("d1", "blocked")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"])
        self.assertEqual(base, board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"]))
        for other in (board_digest([("d1", "blocked"), ("d2", "run-silent")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:2", [("tm-self-1", 2, 0, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 1, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], []),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"],
                                   held=["d2"])):
            self.assertNotEqual(base, other)


class StateOf(unittest.TestCase):
    def test_it_reads_the_committed_digest_and_the_last_opened_wake(self):
        self.assertEqual(state_of({"digest": "D1", "at": "2026-11-05T15:00:00+01:00", "pending": {"digest": "D2"}}),
                         State("D1", datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)))

    def test_anything_malformed_reads_as_nothing_judged(self):
        self.assertEqual(state_of({"digest": 3, "at": "soon"}), State())
        self.assertEqual(state_of(None), State())


if __name__ == "__main__":
    unittest.main()
