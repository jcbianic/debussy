"""service/watcher: who holds the hand, which tasks start, what failed: instants as arguments, no thread, no sleep."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.service.watcher import Watcher  # noqa: E402

ALL = ("remote", "gh", "summaries", "pace", "gates")


class HandTest(unittest.TestCase):
    def test_auto_takes_the_hand_at_the_first_turn_and_starts_everything(self):
        w = Watcher()
        t = w.turn(1000.0, "auto", ALL)
        self.assertEqual((t.owner, t.was, t.took_over), ("gateway", "off", True))
        self.assertEqual(t.launch, tuple(sorted(ALL)))   # everything is due in the first turn
        self.assertEqual(w.health().owner, "gateway")

    def test_off_starts_nothing(self):
        w = Watcher()
        for i in range(3):
            t = w.turn(1000.0 + i * 200, "off", ALL)
            self.assertEqual((t.owner, t.launch, t.was), ("off", (), None))
        self.assertEqual(w.health().owner, "off")

    def test_the_change_of_owner_is_said_once(self):
        w = Watcher()
        said = [w.turn(1000.0 + i, "auto", ALL).was for i in range(3)]
        self.assertEqual(said, ["off", None, None])

    def test_off_then_auto_again_starts_everything_again(self):
        w = Watcher()
        w.turn(1000.0, "auto", ALL)
        for n in ALL:
            w.finished(n)
        self.assertEqual(w.turn(1002.0, "off", ALL).was, "gateway")
        t = w.turn(1004.0, "auto", ALL)
        self.assertEqual((t.took_over, t.launch), (True, tuple(sorted(ALL))))


class TasksTest(unittest.TestCase):
    def setUp(self):
        self.w = Watcher()
        self.t = 1000.0
        self.w.turn(self.t, "auto", ALL)
        for n in ALL:
            self.w.finished(n)

    def test_only_the_tasks_the_caller_can_run_are_launched(self):
        self.assertEqual(Watcher().turn(1000.0, "auto", ("remote", "gh")).launch, ("gh", "remote"))

    def test_a_task_follows_its_period_and_remote_every_turn(self):
        t = self.t
        self.assertEqual(self.w.turn(t + 2, "auto", ALL).launch, ("remote",))
        self.assertIn("pace", self.w.turn(t + 301, "auto", ALL).launch)
        self.assertEqual(self.w.health().last["pace"], t + 301)

    def test_a_task_still_running_is_not_started_twice(self):
        t = self.t
        self.w.turn(t + 130, "auto", ALL)   # gh started again (due), never finished
        self.assertNotIn("gh", self.w.turn(t + 260, "auto", ALL).launch)
        self.w.finished("gh")
        self.assertIn("gh", self.w.turn(t + 262, "auto", ALL).launch)

    def test_a_task_not_started_keeps_its_last_start(self):
        t = self.t
        self.w.turn(t + 130, "auto", ALL)
        before = self.w.health().last["gh"]
        self.w.turn(t + 260, "auto", ALL)   # gh due but still running: last is not stamped
        self.assertEqual(self.w.health().last["gh"], before)


class HealthTest(unittest.TestCase):
    def test_an_error_is_kept_until_the_next_success(self):
        w = Watcher()
        w.finished("gh", RuntimeError("gh en panne"))
        self.assertEqual(dict(w.health().errors), {"gh": "RuntimeError: gh en panne"})
        w.finished("remote")
        self.assertEqual(dict(w.health().errors), {"gh": "RuntimeError: gh en panne"})   # another task's success does not clear it
        w.finished("gh")
        self.assertEqual(dict(w.health().errors), {})

    def test_an_error_is_cut_at_200_characters(self):
        w = Watcher()
        w.finished("gh", ValueError("x" * 500))
        self.assertEqual(len(w.health().errors["gh"]), 200)

    def test_health_is_a_copy(self):
        w = Watcher()
        w.turn(1000.0, "auto", ALL)
        h = w.health()
        h.last["gh"] = -1
        self.assertNotEqual(w.health().last["gh"], -1)


if __name__ == "__main__":
    unittest.main()
