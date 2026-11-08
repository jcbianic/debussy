"""The queue's limit counts the make alone, from the moment the worker holds the test Postgres
lock (proposal 2026-10-27-d6): the worker (Verifier.work("worker")) takes it first (at most
lock_wait_max_s), then runs make under run_timeout_s, make inheriting the lock's fd. A
throwaway worktree, a fake `make` first in PATH and a PG_LOCK in a tmp: never the live lock,
queue, worker nor Postgres. No bound here is a delay the machine must keep: each test waits for
the event it proves (the lock let go, the wait cut) with a high bound only against a hang, so a
loaded machine (sessions, parallel bin/test) cannot fail them (proposal 2026-11-01-d5)."""
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service import _verify_queue as VQ  # noqa: E402  (the lock's wait is observed where it is taken)
from guildery.service._pr_config import Config, Tuning  # noqa: E402
from guildery.service.verification import Verifier  # noqa: E402

FD_DIR = "/proc/self/fd" if os.path.isdir("/proc/self/fd") else "/dev/fd"   # macOS has no /proc

# `make -s ci-status …` (ledger_green): never green. `make ci-fast`: notes it started and whether
# the lock was held while it ran (flock -n on a fresh open fails), then runs $FAKE_MAKE_DO.
FAKE_MAKE = """#!/bin/bash
for a; do [ "$a" = ci-status ] && exit 1; done
echo "$*" >> "$FAKE_DIR/started"
if flock -n "$FAKE_PG_LOCK" true; then echo free; else echo held; fi >> "$FAKE_DIR/lock"
eval "$FAKE_MAKE_DO"
"""


BOUND_S = 30   # a hang's guard, never a delay to keep: each wait below ends on its event


def free(path: str) -> bool:
    """The lock at `path` can be taken now (and is let go at once)."""
    with open(path, "a") as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False


def free_within(path: str, s: float = BOUND_S) -> bool:
    """The lock at `path` is let go within `s` s (polled): a killed holder lets it go once the
    kernel delivered its signal, not at the instant its killer returns."""
    end = time.monotonic() + s
    while not free(path) and time.monotonic() < end:
        time.sleep(0.1)
    return free(path)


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
        self.results, self.queue = v / "results", v / "queue"
        self.env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "FAKE_DIR": str(root),
                    "FAKE_PG_LOCK": self.lock, "FAKE_MAKE_DO": "exit 0"}

    def service(self, **tuning) -> Verifier:
        t = Tuning(**{"run_timeout_s": {"fast": 2, "full": 2}, "lock_wait_max_s": 30, "kill_grace_s": 1, "pg_lock": self.lock,
                      "root_free_gib": lambda: 100.0, **tuning})
        cfg = Config(home=self.root, state=self.root, product=self.root / "inklyne", repo="o/inklyne", release_branch="release/1.0.0",
                     runtime=self.root / "runtime", logs=self.root / "runtime/logs", inbox=self.root, outbox=self.root, auto_paths=(),
                     max_app_loc=0, max_total_loc=0, max_files=0, catalogue=self.root / "c.json", routine_runs=self.root / "r.jsonl",
                     tuning=t)
        return Verifier(cfg, github=FakeGithub("o/inklyne"), git=Git, store=StateStore(self.root), environ=self.env)

    def hold(self, s: float, from_wait: bool = False):
        """Another holder (a testrun, a ci-fast) has the lock now and lets it go `s` s later,
        counted from the moment the worker starts waiting for it when `from_wait` (its git and
        ledger steps before, slow under load, then never eat the wait). Returns the release,
        for a test that lets go itself before."""
        fd = open(self.lock, "a")
        fcntl.flock(fd, fcntl.LOCK_EX)
        t = threading.Timer(s, fd.close)
        self.addCleanup(fd.close)
        self.addCleanup(lambda: (t.cancel(), t.ident and t.join()))
        if from_wait:
            take = VQ.take_pg_lock

            def waiting(max_wait_s, path=None):
                t.start()
                return take(max_wait_s, path)
            p = mock.patch.object(VQ, "take_pg_lock", waiting)
            p.start()
            self.addCleanup(p.stop)
        else:
            t.start()
        return lambda: (t.cancel(), fd.close())

    def run_one(self, **tuning) -> tuple[dict, float]:
        """A ci-fast request taken by the worker, run, answered: (its result file, seconds)."""
        rid = f"{time.time_ns()}-pr1-{self.sha[:8]}"
        (self.queue / f"{rid}.json").write_text(json.dumps({
            "id": rid, "pr": 1, "branch": "b", "worktree": str(self.wt), "sha": self.sha, "mode": "fast",
            "requester": "manual", "requested_at": VQ.now_iso()}))
        svc = self.service(**tuning)
        t0 = time.monotonic()
        svc.work("worker")
        return json.loads((self.results / f"{rid}.json").read_text()), time.monotonic() - t0

    def lines(self, name: str) -> list[str]:
        p = self.root / name
        return p.read_text().split() if p.exists() else []

    def test_a_wait_longer_than_the_limit_no_longer_cuts_the_run(self):
        self.hold(3, from_wait=True)   # RUN_TIMEOUT_S 2: before, `flock … make` under it was cut, « timed out after 2 s »
        res, _ = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertGreaterEqual(res["lock_wait_s"], 2)
        self.assertGreaterEqual(res["duration_s"], res["lock_wait_s"])   # the place's time, the wait included
        self.assertEqual(self.lines("lock"), ["held"])   # make ran holding the lock

    def test_a_make_longer_than_the_limit_is_cut_at_it_and_lets_the_lock_go(self):
        self.env["FAKE_MAKE_DO"] = "sleep 300"
        res, took = self.run_one()
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["reason"], "timed out after 2 s")   # cut at RUN_TIMEOUT_S
        self.assertEqual(res["lock_wait_s"], 0)
        self.assertLess(took, 4 * BOUND_S)   # far from make's 300 s: it did not run to its end
        self.assertTrue(free_within(self.lock))   # the killed sleep lets it go, long before its 300 s

    def test_make_keeps_the_lock_once_the_worker_closed_its_fd(self):
        # make leaves a child behind (it outlives make and the worker's fd): the inherited fd holds the
        # lock. The child ends when the test says so ($FAKE_DIR/go), BOUND_S at most.
        self.env["FAKE_MAKE_DO"] = ('for i in $(seq 300); do [ -e "$FAKE_DIR/go" ] && break; sleep 0.1; done '
                                      '</dev/null >/dev/null 2>&1 & exit 0')
        res, _ = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertFalse(free(self.lock))   # the worker's fd is closed: the child alone holds it
        (self.root / "go").touch()
        self.assertTrue(free_within(self.lock))   # let go when the child ends: the worker kept nothing

    def test_the_wait_is_capped_make_never_starts_nothing_is_kept(self):
        handler = signal.getsignal(signal.SIGALRM)
        fds = len(os.listdir(FD_DIR))
        release = self.hold(2 * BOUND_S)   # held all through the run: only the cap ends the wait
        res, _ = self.run_one(lock_wait_max_s=1)
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["reason"], "verrou Postgres non pris en 1 s : make n'a pas démarré, redemander")
        self.assertGreaterEqual(res["lock_wait_s"], 1)
        self.assertLess(res["lock_wait_s"], BOUND_S)   # cut by the cap, not by the holder letting go
        self.assertEqual(self.lines("started"), [])   # make never ran
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertIs(signal.getsignal(signal.SIGALRM), handler)
        self.assertEqual(len(os.listdir(FD_DIR)), fds + 1)   # only the holder's fd, still open
        release()
        self.assertTrue(free(self.lock))   # the holder gone, nothing of the worker's holds it

    def test_a_free_lock_is_taken_without_waiting(self):
        res, took = self.run_one()
        self.assertEqual(res["status"], "green", res.get("reason"))
        self.assertEqual(res["lock_wait_s"], 0)   # taken at once: no wait
        self.assertLess(took, BOUND_S)
        self.assertEqual(self.lines("started"), ["ci-fast"])
        self.assertTrue(free(self.lock))


if __name__ == "__main__":
    unittest.main()
