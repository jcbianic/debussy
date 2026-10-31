"""The queue's limit counts the make alone, from the moment the worker holds the test Postgres
lock (proposal 2026-10-27-d6): bin/verify's _run_one takes it first (VQ.take_pg_lock, at most
LOCK_WAIT_MAX_S), then runs make under RUN_TIMEOUT_S, make inheriting the lock's fd. A
throwaway worktree, a fake `make` first in PATH and a PG_LOCK in a tmp: never the live lock,
queue, worker nor Postgres."""
import contextlib
import fcntl
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_script
import verify_queue as VQ

V = load_script("verify")

# `make -s ci-status …` (ledger_green): never green. `make ci-fast`: notes it started and whether
# the lock was held while it ran (flock -n on a fresh open fails), then runs $FAKE_MAKE_DO.
FAKE_MAKE = """#!/bin/bash
for a; do [ "$a" = ci-status ] && exit 1; done
echo "$*" >> "$FAKE_DIR/started"
if flock -n "$FAKE_PG_LOCK" true; then echo free; else echo held; fi >> "$FAKE_DIR/lock"
eval "$FAKE_MAKE_DO"
"""


def free(path: str) -> bool:
    """The lock at `path` can be taken now (and is let go at once)."""
    with open(path, "a") as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False


class LockWait(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        self.root, self.lock = root, str(root / "pg.lock")
        self.wt = root / "wt"
        self.wt.mkdir()
        for args in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "c"]):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.wt,
                           check=True, capture_output=True)
        self.sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, check=True,
                                  capture_output=True, text=True).stdout.strip()
        rt, bin_ = root / "runtime", root / "bin"
        v = VQ.vdir(rt)
        for d in (v / "queue", v / "results", v / "logs", bin_):
            d.mkdir(parents=True)
        (bin_ / "make").write_text(FAKE_MAKE)
        (bin_ / "make").chmod(0o755)
        self.results = v / "results"
        for name, val in {"RUNTIME": rt, "QUEUE": v / "queue", "RESULTS": self.results, "RUNLOGS": v / "logs",
                          "CURRENT": v / "current.json", "QLOCK": v / "queue.lock", "EVENTS": root / "events",
                          "RUN_TIMEOUT_S": {"fast": 2, "full": 2}, "LOCK_WAIT_MAX_S": 30}.items():
            p = mock.patch.object(V, name, val)
            p.start()
            self.addCleanup(p.stop)
        for name, val in (("PG_LOCK", self.lock), ("KILL_GRACE_S", 1), ("root_free_gib", lambda: 100.0)):
            p = mock.patch.object(VQ, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"PATH": f"{bin_}:{os.environ['PATH']}", "FAKE_DIR": str(root),
                                         "FAKE_PG_LOCK": self.lock, "FAKE_MAKE_DO": "exit 0"})
        p.start()
        self.addCleanup(p.stop)
        err = contextlib.redirect_stderr(io.StringIO())
        err.__enter__()
        self.addCleanup(err.__exit__, None, None, None)

    def hold_for(self, s: float) -> None:
        """Another holder (a testrun, a ci-fast) has the lock now and lets it go in `s` s."""
        fd = open(self.lock, "a")
        fcntl.flock(fd, fcntl.LOCK_EX)
        t = threading.Timer(s, fd.close)
        t.start()
        self.addCleanup(t.join)

    def run_one(self) -> tuple[dict, float]:
        now = VQ.now_iso()
        req = {"id": f"{time.time_ns()}-pr1-{self.sha[:8]}", "pr": 1, "branch": "b", "worktree": str(self.wt),
               "sha": self.sha, "mode": "fast", "requester": "manual", "requested_at": now, "started_at": now}
        t0 = time.monotonic()
        V.run_one(req)
        return json.loads((self.results / f"{req['id']}.json").read_text()), time.monotonic() - t0

    def lines(self, name: str) -> list[str]:
        p = self.root / name
        return p.read_text().split() if p.exists() else []

    def test_a_wait_longer_than_the_limit_no_longer_cuts_the_run(self):
        self.hold_for(3)   # RUN_TIMEOUT_S 2: before, `flock … make` under it was cut, « timed out after 2 s »
        res, _ = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertGreaterEqual(res["lock_wait_s"], 2)
        self.assertGreaterEqual(res["duration_s"], res["lock_wait_s"])   # the place's time, the wait included
        self.assertEqual(self.lines("lock"), ["held"])   # make ran holding the lock

    def test_a_make_longer_than_the_limit_is_cut_at_it_and_lets_the_lock_go(self):
        os.environ["FAKE_MAKE_DO"] = "sleep 30"
        res, took = self.run_one()
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["reason"], "timed out after 2 s")
        self.assertEqual(res["lock_wait_s"], 0)
        self.assertLess(took, 2 + VQ.KILL_GRACE_S + 3)
        self.assertTrue(free(self.lock))

    def test_make_keeps_the_lock_once_the_worker_closed_its_fd(self):
        # make leaves a child behind (it outlives make and the worker's fd): the inherited fd holds the lock.
        os.environ["FAKE_MAKE_DO"] = "sleep 2 </dev/null >/dev/null 2>&1 & exit 0"
        res, _ = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertFalse(free(self.lock))   # the worker's fd is closed: the child alone holds it
        end = time.monotonic() + 10
        while not free(self.lock) and time.monotonic() < end:
            time.sleep(0.1)
        self.assertTrue(free(self.lock))    # let go when the child ends: the worker kept nothing

    def test_the_wait_is_capped_make_never_starts_nothing_is_kept(self):
        handler = signal.getsignal(signal.SIGALRM)
        fds = len(os.listdir("/proc/self/fd"))
        V.LOCK_WAIT_MAX_S = 1
        self.hold_for(4)
        res, took = self.run_one()
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["reason"], "verrou Postgres non pris en 1 s : make n'a pas démarré, redemander")
        self.assertGreaterEqual(res["lock_wait_s"], 1)
        self.assertLess(took, 3)
        self.assertEqual(self.lines("started"), [])   # make never ran
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertIs(signal.getsignal(signal.SIGALRM), handler)
        self.assertEqual(len(os.listdir("/proc/self/fd")), fds + 1)   # only the holder's fd, still open
        time.sleep(3.5)
        self.assertTrue(free(self.lock))

    def test_a_free_lock_is_taken_without_waiting(self):
        res, took = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertEqual(res["lock_wait_s"], 0)
        self.assertLess(took, 2)
        self.assertEqual(self.lines("started"), ["ci-fast"])
        self.assertTrue(free(self.lock))


if __name__ == "__main__":
    unittest.main()
