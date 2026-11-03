"""The grace after a targeted run (proposal 2026-10-27-d2): bin/testrun, once it lets the
Postgres lock go and whatever its exit code, touches runtime/verify/targeted.last; bin/verify's
yield_to_targeted holds a ci-fast while that file is younger than TARGETED_GRACE_S, under the
same YIELD_MAX_S per request and the same return to the queue before a higher priority.
Throwaway runtime and PG_LOCK: never the live lock, queue or worker."""
import contextlib
import io
import json
import os
import shutil
import signal
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import sys

from tests.support import ROOT, load_script
import verify_queue as VQ

sys.path.insert(0, str(ROOT / "src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.pull_requests import Config, PullRequests, Tuning  # noqa: E402

V = load_script("verify")


class Grace(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        self.root, self.rt = root, root / "runtime"
        v = VQ.vdir(self.rt)
        (v / "queue").mkdir(parents=True)
        self.queue, self.last = v / "queue", v / "targeted.last"
        for name, val in {"RUNTIME": self.rt, "QUEUE": self.queue, "RESULTS": v / "results",
                          "CURRENT": v / "current.json", "QLOCK": v / "queue.lock",
                          "EVENTS": root / "events", "kick_worker": mock.Mock(), "POLL_S": 0.05}.items():
            p = mock.patch.object(V, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(VQ, "PG_LOCK", str(root / "pg.lock"))
        p.start()
        self.addCleanup(p.stop)
        # run_it sets SIGTERM/SIGHUP/SIGINT to SIG_IGN on its way out: give them back.
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        err = contextlib.redirect_stderr(io.StringIO())
        err.__enter__()
        self.addCleanup(err.__exit__, None, None, None)

    def done_ago(self, s: float) -> None:
        """A targeted run let the lock go `s` seconds ago."""
        VQ.mark_targeted_done(self.rt)
        t = time.time() - s
        os.utime(self.last, (t, t))

    def ci_fast(self, **extra) -> dict:
        return {"id": f"{time.time_ns()}-fast-1", "mode": "fast", "pr": 1, **extra}

    def hold(self, req: dict) -> tuple[bool, float]:
        t0 = time.monotonic()
        return V.yield_to_targeted(req), time.monotonic() - t0

    # -- bin/testrun marks ---------------------------------------------------------

    def run_it(self, script: str, take: bool) -> int:
        cfg = Config(home=self.root, state=self.root, inklyne=self.root, repo="", release_branch="", runtime=self.rt,
                     logs=self.root / "logs", inbox=self.root, outbox=self.root, auto_paths=(), max_app_loc=0, max_total_loc=0,
                     max_files=0, catalogue=self.root, routine_runs=self.root, tuning=Tuning(pg_lock=str(self.root / "pg.lock")))
        svc = PullRequests(cfg, github=FakeGithub(), git=Git, store=StateStore(self.root), environ=dict(os.environ))
        return svc.run_tests(["bash", "-c", ("# pytest\n" if take else "") + script], cwd=self.root)

    def test_a_run_with_the_lock_marks_done_after_letting_it_go_whatever_its_code(self):
        for script, code in (("exit 0", 0), ("exit 3", 3)):
            self.last.unlink(missing_ok=True)
            before = time.time()
            self.assertEqual(self.run_it(script, take=True), code)
            self.assertGreaterEqual(self.last.stat().st_mtime, before - 1)
            self.assertTrue(VQ.targeted_recent(self.rt, V.TARGETED_GRACE_S))

    def test_a_run_without_the_lock_marks_nothing(self):
        self.assertEqual(self.run_it("exit 0", take=False), 0)
        self.assertFalse(self.last.exists())
        self.assertFalse(VQ.targeted_recent(self.rt, V.TARGETED_GRACE_S))

    # -- bin/verify holds ----------------------------------------------------------

    def test_nothing_targeted_a_ci_fast_starts_at_once(self):
        req = self.ci_fast()
        ok, took = self.hold(req)
        self.assertEqual((ok, req["yielded_s"]), (True, 0))
        self.assertLess(took, 1)

    def test_a_ci_fast_waits_out_the_grace_after_a_targeted_run(self):
        self.done_ago(V.TARGETED_GRACE_S - 2)
        req = self.ci_fast()
        ok, took = self.hold(req)
        self.assertTrue(ok)
        self.assertGreaterEqual(took, 1.5)
        self.assertLess(took, 4)
        self.assertIn(req["yielded_s"], (2, 3))

    def test_past_the_grace_a_ci_fast_starts_at_once(self):
        self.done_ago(V.TARGETED_GRACE_S + 1)
        req = self.ci_fast()
        ok, took = self.hold(req)
        self.assertEqual((ok, req["yielded_s"]), (True, 0))
        self.assertLess(took, 1)

    def test_a_higher_priority_goes_first_during_the_grace(self):
        self.done_ago(0)
        rel = {"id": f"{time.time_ns()}-release-1.6.0-abcdef12", "mode": "full", "release": "1.6.0"}
        VQ.write_json(self.queue / f"{rel['id']}.json", rel)
        req = self.ci_fast(started_at=VQ.now_iso())
        ok, took = self.hold(req)
        self.assertFalse(ok)
        self.assertLess(took, 1)
        back = json.loads((self.queue / f"{req['id']}.json").read_text())
        self.assertNotIn("started_at", back)
        self.assertEqual([r["id"] for r in VQ.queued(self.rt)], [rel["id"], req["id"]])

    def test_yield_max_bounds_the_hold_summed_per_request(self):
        self.done_ago(0)   # the grace would hold ~60 s more
        req = self.ci_fast(yielded_s=V.YIELD_MAX_S - 2)   # held back before, back in the queue since
        ok, took = self.hold(req)
        self.assertTrue(ok)
        self.assertLess(took, 4)
        self.assertEqual(req["yielded_s"], V.YIELD_MAX_S)


if __name__ == "__main__":
    unittest.main()
