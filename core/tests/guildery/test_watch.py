"""domain/watch.py: the rules of the console's background rounds, through its interface only (instants are arguments)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import watch  # noqa: E402


class DueTest(unittest.TestCase):
    def test_everything_is_due_when_nothing_ran_yet(self):
        self.assertEqual(watch.due(1000.0, {}), {"remote", "gh", "summaries", "pace", "gates"})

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
