"""service/watcher: who holds the hand, which tasks start, what failed: fake probe, instants as arguments, no thread, no sleep."""
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.service.watcher import Watcher  # noqa: E402

ALL = ("remote", "gh", "summaries", "pace", "gates")


class Probe:
    """`bin/lib/svc is-active guildery-console`: `up` = the v1 runs."""

    def __init__(self, up=True):
        self.up, self.calls = up, 0

    def __call__(self):
        self.calls += 1
        if isinstance(self.up, Exception):
            raise self.up
        return self.up


def takeover(w, probe, t=1000.0):
    """The gateway takes the hand: two readings 11 s apart. Returns the instant of the second."""
    probe.up = False
    w.turn(t, "auto", ALL)
    return t + 11


class HandTest(unittest.TestCase):
    def test_a_running_v1_changes_nothing(self):
        p = Probe(up=True)
        w = Watcher(p)
        for i in range(10):
            t = w.turn(1000.0 + i * 11, "auto", ALL)
            self.assertEqual((t.owner, t.launch, t.took_over), ("v1", (), False))
        self.assertEqual(w.health().owner, "v1")

    def test_takeover_needs_two_readings_and_the_reading_is_kept_ten_seconds(self):
        p = Probe(up=False)
        w = Watcher(p)
        t = w.turn(1000.0, "auto", ALL)
        self.assertEqual((t.owner, t.launch, t.was), ("v1", (), None))   # one reading: not yet
        w.turn(1003.0, "auto", ALL)
        self.assertEqual(p.calls, 1)                                      # kept 10 s: no second question
        t = w.turn(1011.0, "auto", ALL)
        self.assertEqual((t.owner, t.was, t.took_over), ("gateway", "v1", True))
        self.assertEqual(t.launch, tuple(sorted(ALL)))                    # everything is due in the first turn
        self.assertEqual(p.calls, 2)

    def test_handback_is_prompt_and_a_later_takeover_starts_over(self):
        p = Probe(up=False)
        w = Watcher(p)
        t0 = takeover(w, p)
        self.assertEqual(w.turn(t0, "auto", ALL).owner, "gateway")
        p.up = True                                                       # the v1 restarts
        self.assertEqual(w.turn(t0 + 2, "auto", ALL).owner, "gateway")    # the reading is still kept: one last turn (the documented 10 s window)
        t = w.turn(t0 + 11, "auto", ALL)
        self.assertEqual((t.owner, t.was, t.launch, t.took_over), ("v1", "gateway", (), False))
        for n in ALL:
            w.finished(n)
        p.up = False
        self.assertEqual(w.turn(t0 + 22, "auto", ALL).owner, "v1")        # one inactive reading again: not enough
        t = w.turn(t0 + 33, "auto", ALL)
        self.assertEqual((t.owner, t.took_over), ("gateway", True))
        self.assertEqual(t.launch, tuple(sorted(ALL)))                    # a second takeover starts everything again

    def test_a_probe_that_fails_means_the_v1_runs(self):
        w = Watcher(Probe(up=OSError("svc introuvable")))
        for i in range(5):
            self.assertEqual(w.turn(1000.0 + i * 11, "auto", ALL).owner, "v1")

    def test_off_asks_nothing_and_starts_nothing(self):
        p = Probe(up=False)
        w = Watcher(p)
        for i in range(3):
            t = w.turn(1000.0 + i * 200, "off", ALL)
            self.assertEqual((t.owner, t.launch), ("off", ()))
        self.assertEqual(p.calls, 0)
        self.assertEqual(w.health().owner, "off")

    def test_the_change_of_owner_is_said_once(self):
        p = Probe(up=False)
        w = Watcher(p)
        w.turn(1000.0, "auto", ALL)
        said = [w.turn(1011.0, "auto", ALL).was, w.turn(1013.0, "auto", ALL).was, w.turn(1015.0, "auto", ALL).was]
        self.assertEqual(said, ["v1", None, None])

    def test_the_reading_ttl_is_a_parameter(self):
        p = Probe(up=False)
        w = Watcher(p, reading_ttl_s=0.2)
        w.turn(1000.0, "auto", ALL)
        self.assertEqual(w.turn(1000.3, "auto", ALL).owner, "gateway")


    def test_a_slow_probe_does_not_hold_up_health(self):
        seen = []

        def probe():
            t = threading.Thread(target=w.health)   # the console's /api/health asks while the probe is under way
            t.start()
            t.join(1.0)
            seen.append(t.is_alive())
            return False
        w = Watcher(probe)
        w.turn(1000.0, "auto", ALL)
        self.assertEqual(seen, [False])


class TasksTest(unittest.TestCase):
    def setUp(self):
        self.p = Probe(up=False)
        self.w = Watcher(self.p)
        self.t = takeover(self.w, self.p)
        self.w.turn(self.t, "auto", ALL)
        for n in ALL:
            self.w.finished(n)

    def test_only_the_tasks_the_caller_can_run_are_launched(self):
        p = Probe(up=False)
        w = Watcher(p)
        t0 = takeover(w, p)
        self.assertEqual(w.turn(t0, "auto", ("remote", "gh")).launch, ("gh", "remote"))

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
        w = Watcher(Probe())
        w.finished("gh", RuntimeError("gh en panne"))
        self.assertEqual(dict(w.health().errors), {"gh": "RuntimeError: gh en panne"})
        w.finished("remote")
        self.assertEqual(dict(w.health().errors), {"gh": "RuntimeError: gh en panne"})   # another task's success does not clear it
        w.finished("gh")
        self.assertEqual(dict(w.health().errors), {})

    def test_an_error_is_cut_at_200_characters(self):
        w = Watcher(Probe())
        w.finished("gh", ValueError("x" * 500))
        self.assertEqual(len(w.health().errors["gh"]), 200)

    def test_health_is_a_copy(self):
        w = Watcher(Probe(up=False))
        t = takeover(w, w._probe)
        w.turn(t, "auto", ALL)
        h = w.health()
        h.last["gh"] = -1
        self.assertNotEqual(w.health().last["gh"], -1)


if __name__ == "__main__":
    unittest.main()
