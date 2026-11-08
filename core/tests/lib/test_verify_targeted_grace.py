"""The grace after a targeted run (proposal 2026-10-27-d2): a targeted run (Verifier.run_tests, bin/testrun),
once it lets the Postgres lock go and whatever its exit code, touches runtime/verify/targeted.last; the queue's
worker holds a ci-fast while that file is younger than the grace (targeted_grace_s), under the same cap per
request (yield_max_s) and the same return to the queue before a higher priority. The ci-fast requests here are on
an absent worktree: once the hold is over the worker answers them `stale` at once, and `yielded_s` of the answer
says how long they were held. Throwaway runtime and Postgres lock: never the live lock, queue or worker."""
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.support import ROOT
import verify_queue as VQ

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_config import Config, Tuning  # noqa: E402
from guildery.service.pull_requests import PullRequests
from guildery.service.verification import Verifier  # noqa: E402

GRACE, YIELD_MAX = Tuning().targeted_grace_s, Tuning().yield_max_s
BOUND_S = 60   # a hang's guard, never a delay to keep


class Grace(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        self.root, self.rt = root, root / "runtime"
        v = VQ.vdir(self.rt)
        (v / "queue").mkdir(parents=True)
        self.v, self.queue, self.last = v, v / "queue", v / "targeted.last"
        self.said: list[str] = []
        # run_tests sets SIGTERM/SIGHUP/SIGINT to SIG_IGN on its way out: give them back.
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))

    def config(self, **tuning) -> Config:
        t = Tuning(**{"poll_s": 0.05, "pg_lock": str(self.root / "pg.lock"), **tuning})
        cfg = Config(home=self.root, state=self.root, product=self.root, repo="", release_branch="", runtime=self.rt,
                     logs=self.root / "logs", inbox=self.root, outbox=self.root, auto_paths=(), max_app_loc=0, max_total_loc=0,
                     max_files=0, catalogue=self.root, routine_runs=self.root, tuning=t)
        return cfg

    def service(self, **tuning) -> Verifier:
        return Verifier(self.config(**tuning), github=FakeGithub(), git=Git, store=StateStore(self.root), environ=dict(os.environ),
                        say=lambda tag, text: self.said.append(text))

    def runner(self, **tuning) -> PullRequests:
        return PullRequests(self.config(**tuning), github=FakeGithub(), git=Git, store=StateStore(self.root), environ=dict(os.environ),
                            say=lambda tag, text: self.said.append(text))

    def done_ago(self, s: float) -> None:
        """A targeted run let the lock go `s` seconds ago."""
        VQ.mark_targeted_done(self.rt)
        t = time.time() - s
        os.utime(self.last, (t, t))

    def queue_request(self, kind: str | None = None, **extra) -> str:
        """A ci-fast of PR 1, or a make ci of `kind` (release, deps, auto), on an absent worktree."""
        rid = f"{time.time_ns()}-" + (f"{kind}-x-00000000" if kind else "pr1-00000000")
        (self.queue / f"{rid}.json").write_text(json.dumps({
            "id": rid, "pr": None if kind else 1, "branch": "b", "worktree": str(self.root / "absent"), "sha": "0" * 40,
            "mode": "full" if kind else "fast", "requester": "test", "requested_at": VQ.now_iso(), **({kind: "x"} if kind else {}), **extra}))
        return rid

    def answer(self, rid: str) -> dict:
        return json.loads((self.v / "results" / f"{rid}.json").read_text())

    def hold(self, **tuning) -> tuple[dict, float]:
        """A ci-fast taken by the worker: (its answer, seconds it took)."""
        rid = self.queue_request()
        t0 = time.monotonic()
        self.service(**tuning).work("worker")
        return self.answer(rid), time.monotonic() - t0

    # -- run_tests marks -----------------------------------------------------------

    def run_it(self, script: str, take: bool) -> int:
        return self.runner().run_tests(["bash", "-c", ("# pytest\n" if take else "") + script], cwd=self.root)

    def test_a_run_with_the_lock_marks_done_after_letting_it_go_whatever_its_code(self):
        for script, code in (("exit 0", 0), ("exit 3", 3)):
            self.last.unlink(missing_ok=True)
            before = time.time()
            self.assertEqual(self.run_it(script, take=True), code)
            self.assertGreaterEqual(self.last.stat().st_mtime, before - 1)
            self.assertTrue(VQ.targeted_recent(self.rt, GRACE))

    def test_a_run_without_the_lock_marks_nothing(self):
        self.assertEqual(self.run_it("exit 0", take=False), 0)
        self.assertFalse(self.last.exists())
        self.assertFalse(VQ.targeted_recent(self.rt, GRACE))

    # -- the worker holds ----------------------------------------------------------

    def test_nothing_targeted_a_ci_fast_starts_at_once(self):
        res, took = self.hold()
        self.assertEqual((res["status"], res["yielded_s"]), ("stale", 0))
        self.assertLess(took, 1)

    def test_a_ci_fast_waits_out_the_grace_after_a_targeted_run(self):
        self.done_ago(GRACE - 2)
        res, took = self.hold()
        self.assertEqual(res["status"], "stale")
        self.assertGreaterEqual(took, 1.5)
        self.assertLess(took, 4)
        self.assertIn(res["yielded_s"], (2, 3))

    def test_past_the_grace_a_ci_fast_starts_at_once(self):
        self.done_ago(GRACE + 1)
        res, took = self.hold()
        self.assertEqual(res["yielded_s"], 0)
        self.assertLess(took, 1)

    def test_a_higher_priority_goes_first_during_the_grace(self):
        self.done_ago(0)
        a = self.queue_request()
        w = threading.Thread(target=self.service(targeted_grace_s=3).work, args=("worker",))
        w.start()
        end = time.monotonic() + BOUND_S
        while not (self.v / "current.json").exists() and time.monotonic() < end:
            time.sleep(0.02)
        rel = self.queue_request("release")   # queued after the ci-fast was taken, while it is held back
        w.join(BOUND_S)
        self.assertFalse(w.is_alive())
        self.assertTrue(any("back in the queue" in m and "higher priority" in m for m in self.said), self.said)
        # the make ci answered first, then the ci-fast, which started again once the grace was over
        order = sorted((self.v / "results").glob("*.json"), key=lambda p: p.stat().st_mtime_ns)
        self.assertEqual([p.stem for p in order], [rel, a])

    def test_yield_max_bounds_the_hold_summed_per_request(self):
        self.done_ago(0)   # the grace would hold ~60 s more
        rid = self.queue_request(yielded_s=YIELD_MAX - 2)   # held back before, back in the queue since
        t0 = time.monotonic()
        self.service().work("worker")
        self.assertLess(time.monotonic() - t0, 4)
        self.assertEqual(self.answer(rid)["yielded_s"], YIELD_MAX)


if __name__ == "__main__":
    unittest.main()
