"""domain/watch.py: the rules of the console's background rounds, through its interface only (instants are arguments)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import watch  # noqa: E402
from guildery.domain.watch import Hand  # noqa: E402


class DueTest(unittest.TestCase):
    def test_everything_is_due_when_nothing_ran_yet(self):
        self.assertEqual(watch.due(1000.0, {}), {"remote", "gh", "summaries", "pace", "gates"})   # as when the v1 starts

    def test_each_task_follows_its_period(self):
        last = {"gh": 1000.0, "summaries": 1000.0, "pace": 1000.0, "gates": 1000.0}
        self.assertEqual(watch.due(1002.0, last), {"remote"})   # remote: every turn
        self.assertNotIn("gh", watch.due(1120.0, last))
        self.assertIn("gh", watch.due(1120.5, last))
        self.assertNotIn("pace", watch.due(1300.0, last))
        self.assertIn("pace", watch.due(1301.0, last))
        self.assertNotIn("gates", watch.due(1600.0, last))
        self.assertIn("gates", watch.due(1601.0, last))

    def test_summaries_follow_a_github_read(self):
        last = {"gh": 1000.0, "summaries": 900.0, "pace": 1000.0, "gates": 1000.0}
        self.assertIn("summaries", watch.due(1030.0, last))   # less than 60 s after the read, the last summary over 60 s old
        self.assertNotIn("summaries", watch.due(1061.0, last | {"summaries": 1000.0}))
        self.assertNotIn("summaries", watch.due(1070.0, last))   # over 60 s after the read: waits for the next
        self.assertIn("summaries", watch.due(1200.0, {"gh": 1000.0, "summaries": 0.0, "pace": 1200.0, "gates": 1200.0}))   # gh due in this turn: follows it


class ModeTest(unittest.TestCase):
    def test_auto_only_when_said_so(self):
        for v in ("auto", " AUTO ", "Auto\n"):
            self.assertEqual(watch.mode_of(v), "auto")
        for v in (None, "", "off", "n'importe quoi", "autox"):
            self.assertEqual(watch.mode_of(v), "off")

    def test_svc_codes(self):
        self.assertTrue(watch.v1_up(0))
        self.assertFalse(watch.v1_up(3))
        for doubt in (1, 2, 124, 127):
            self.assertTrue(watch.v1_up(doubt), doubt)   # a doubt is « the v1 runs »


class HandTest(unittest.TestCase):
    def test_the_first_reading_is_due_at_once_and_then_every_ttl(self):
        h = Hand()
        self.assertTrue(watch.reading_due(h, 0.0))
        h = watch.hand_after(h, 100.0, "auto", False)
        self.assertFalse(watch.reading_due(h, 109.9))
        self.assertTrue(watch.reading_due(h, 110.0))

    def test_the_gateway_needs_two_readings_in_a_row(self):
        h = watch.hand_after(Hand(), 0.0, "auto", False)
        self.assertEqual((h.owner, h.quiet, h.checked), ("v1", 1, 0.0))
        h = watch.hand_after(h, 11.0, "auto", False)
        self.assertEqual((h.owner, h.quiet), ("gateway", 2))

    def test_a_running_v1_takes_the_hand_back_and_resets_the_count(self):
        h = Hand("gateway", 5, 0.0)
        h = watch.hand_after(h, 11.0, "auto", True)
        self.assertEqual((h.owner, h.quiet), ("v1", 0))
        h = watch.hand_after(h, 22.0, "auto", False)   # one inactive reading again is not enough
        self.assertEqual(h.owner, "v1")

    def test_no_reading_keeps_the_hand(self):
        for owner in ("v1", "gateway"):
            h = Hand(owner, 2, 5.0)
            self.assertEqual(watch.hand_after(h, 6.0, "auto", None), h)

    def test_off_drops_the_hand_and_auto_starts_on_the_v1(self):
        h = watch.hand_after(Hand("gateway", 2, 5.0), 6.0, "off", None)
        self.assertEqual(h.owner, "off")
        self.assertEqual(watch.hand_after(h, 7.0, "auto", None).owner, "v1")   # until the first reading
        self.assertEqual(watch.hand_after(h, 7.0, "off", True).owner, "off")   # off ignores a reading
