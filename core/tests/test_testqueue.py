"""bin/lib/testqueue.py: the machine's one slot for bin/test runs (one at a time, `land` before `full` before `normal`)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

LIB = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parent.parent) / "bin/lib"
sys.path.insert(0, str(LIB))
import testqueue  # noqa: E402

CHILD = """
import sys, time
sys.path.insert(0, {lib!r})
import testqueue
slot = testqueue.acquire(testqueue.priority_of(), poll=0.05, say=lambda m: None)
print("got", flush=True)
time.sleep({hold})
"""


class Queue(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = {**os.environ, "GUILDERY_TEST_QUEUE_DIR": self._tmp.name}
        self.env.pop("GUILDERY_TEST_QUEUE", None)
        self.kids = []
        self.addCleanup(self.reap)

    def reap(self):
        for k in self.kids:
            k.kill()
            k.wait()
            k.stdout.close()

    def child(self, prio="normal", hold=0.0):
        env = {**self.env, "GUILDERY_TEST_PRIORITY": prio}
        p = subprocess.Popen([sys.executable, "-c", CHILD.format(lib=str(LIB), hold=hold)], env=env,
                             stdout=subprocess.PIPE, text=True)
        self.kids.append(p)
        return p

    def got(self, p, within):
        """Whether the child printed `got` within `within` seconds."""
        end = time.monotonic() + within
        import select
        while time.monotonic() < end:
            if select.select([p.stdout], [], [], 0.05)[0]:
                return p.stdout.readline().strip() == "got"
        return False

    def waiting(self, n):
        w = Path(self._tmp.name) / "waiting"
        end = time.monotonic() + 5
        while time.monotonic() < end and len(list(w.glob("*-*"))) < n:
            time.sleep(0.02)

    def test_off_takes_no_slot(self):
        os.environ["GUILDERY_TEST_QUEUE"] = "off"
        self.addCleanup(os.environ.pop, "GUILDERY_TEST_QUEUE")
        self.assertIsNone(testqueue.acquire(2))

    def test_a_second_run_waits_for_the_first_to_end(self):
        first = self.child(hold=60)
        self.assertTrue(self.got(first, 5))
        second = self.child()
        self.assertFalse(self.got(second, 0.5), "the second run started while the first held the slot")
        first.kill()
        self.assertTrue(self.got(second, 5), "the slot was not released when the first run died")

    def test_land_goes_before_full_before_normal(self):
        holder = self.child(hold=60)
        self.assertTrue(self.got(holder, 5))
        normal, full, land = self.child("normal", 60), self.child("full", 60), self.child("land", 60)
        self.waiting(3)
        holder.kill()
        self.assertTrue(self.got(land, 5))
        self.assertFalse(self.got(full, 0.4) or self.got(normal, 0.4))
        land.kill()
        self.assertTrue(self.got(full, 5))
        self.assertFalse(self.got(normal, 0.4))
        full.kill()
        self.assertTrue(self.got(normal, 5))

    def test_a_dead_waiters_marker_does_not_block(self):
        w = Path(self._tmp.name) / "waiting"
        w.mkdir(parents=True)
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        (w / f"0-{dead.pid}").touch()
        self.assertTrue(self.got(self.child("normal"), 5))
        self.assertFalse((w / f"0-{dead.pid}").exists())


if __name__ == "__main__":
    unittest.main()
