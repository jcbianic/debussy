import fcntl
import os
import shutil
import signal
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_script
import verify_queue as VQ

T = load_script("testrun")


def alive(pid: int) -> bool:
    """Still running: in /proc and not a zombie."""
    try:
        st = Path(f"/proc/{pid}/stat").read_bytes()
    except OSError:
        return False
    return st[st.rindex(b")") + 2:].split()[0] != b"Z"


class Hold(unittest.TestCase):
    """bin/testrun's run_it: the command of a testrun holding the Postgres lock is cut past
    HOLD_MAX_S (proposal 2026-10-27-d5). PG_LOCK points into a tmp: never the live lock."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="testrun-hold-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name, val in (("PG_LOCK", str(self.tmp / "pg.lock")), ("KILL_GRACE_S", 1)):
            p = mock.patch.object(VQ, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(T, "HOLD_MAX_S", 2)
        p.start()
        self.addCleanup(p.stop)
        # run_it sets SIGTERM/SIGHUP/SIGINT to SIG_IGN on its way out: give them back.
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))

    def run_it(self, script: str, take: bool):
        run = {"status": "error", "reason": None, "exit_code": None, "profile": None, "wait_s": 0, "duration_s": 0, "started_at": None}
        t0 = time.monotonic()
        code = T.run_it(["bash", "-c", script], dict(os.environ), take, None, str(self.tmp / "out.log"), run)
        return code, run, time.monotonic() - t0

    def test_a_locked_command_past_the_cap_is_cut_with_its_tree(self):
        pids = self.tmp / "pids"
        # a child, a grandchild through a subshell, and one that ignores SIGTERM (only SIGKILL ends it)
        code, run, took = self.run_it(
            f"sleep 60 & echo $! >> {pids}; (sleep 60 & echo $! >> {pids}; wait) & "
            f"(trap '' TERM; echo $BASHPID >> {pids}; exec sleep 60) & echo $$ >> {pids}; wait", take=True)
        self.assertEqual(code, 124)
        self.assertEqual((run["status"], run["exit_code"]), ("red", None))
        self.assertIn("plus de 2 s", run["reason"])
        self.assertLess(took, 2 + 1 + 5)   # the cap, the grace, a margin: never the 60 s
        seen = [int(p) for p in pids.read_text().split()]
        self.assertEqual(len(seen), 4)
        end = time.monotonic() + 2   # init reaps the orphans: a zombie or less, soon
        while any(alive(p) for p in seen) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual([p for p in seen if alive(p)], [])
        with open(VQ.PG_LOCK, "a") as fd:   # the lock is free again
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_a_locked_run_under_the_cap_keeps_its_exit_code(self):
        code, run, _ = self.run_it("exit 3", take=True)
        self.assertEqual((code, run["status"], run["exit_code"], run["reason"]), (3, "red", 3, None))

    def test_a_command_without_the_lock_is_not_cut(self):
        code, run, took = self.run_it("sleep 3", take=False)
        self.assertEqual((code, run["status"], run["reason"]), (0, "green", None))
        self.assertGreaterEqual(took, 3)


if __name__ == "__main__":
    unittest.main()
