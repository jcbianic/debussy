"""« Passer en tête » (proposal 2026-10-08-d27): verify_queue.priority() is the queue's one
order (front_at first, the latest put in front first, then release, deps, auto, ci-fast,
FIFO by id in each); front() puts a waiting request, its --repeat series with it, in front
and refuses an id the queue no longer holds; bin/verify's worker takes that order, and a
ci-fast put in front held back for a targeted run no longer steps back for a make ci queued
after it. The worker's polls are waited for as events (a dead pid's marker it removes), never as
a fixed delay a loaded machine may not keep (proposal 2026-11-01-d5)."""
import json
import os
import subprocess
import sys
import time
import unittest
from datetime import datetime

from tests.support import ROOT, tmp_home

import verify_queue as VQ

BOUND_S = 60   # a hang's guard, never a delay to keep: each wait below ends on its event


def until(cond, what: str, s: float = BOUND_S) -> None:
    """Wait for `cond()`, polled; fail naming `what` after `s` s."""
    end = time.monotonic() + s
    while not cond():
        if time.monotonic() > end:
            raise AssertionError(f"{what}: not within {s} s")
        time.sleep(0.05)


class Front(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.rt = self.home / "runtime"
        self.v = self.rt / "verify"
        (self.v / "waiting").mkdir(parents=True, exist_ok=True)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "GUILDERY_SESSION_ID": "test",
                    "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}

    def queue(self, pr=None, kind=None, **extra) -> str:
        """A request on an absent worktree (once taken, it answers `stale` at once): a ci-fast
        of PR `pr`, or a make ci of `kind` (release, deps, auto)."""
        rid = f"{time.time_ns()}-" + (f"{kind}-x-00000000" if kind else f"pr{pr}-00000000")
        (self.v / "queue" / f"{rid}.json").write_text(json.dumps({
            "id": rid, "pr": pr, "branch": "b", "worktree": str(self.home / "absent"), "sha": "0" * 40,
            "mode": "full" if kind else "fast", "requester": "test",
            "requested_at": datetime.now().astimezone().isoformat(), **({kind: "x"} if kind else {}), **extra}))
        return rid

    def order(self) -> list[str]:
        return [r["id"] for r in VQ.queued(self.rt)]

    def test_order_without_front_is_release_deps_auto_then_ci_fast_fifo(self):
        f1, a, f2, d, r = self.queue(1), self.queue(kind="auto"), self.queue(2), self.queue(kind="deps"), self.queue(kind="release")
        self.assertEqual(self.order(), [r, d, a, f1, f2])

    def test_front_goes_first_and_the_latest_put_in_front_leads(self):
        r, f1, f2, f3 = self.queue(kind="release"), self.queue(1), self.queue(2), self.queue(3)
        self.assertEqual([x["id"] for x in VQ.front(self.rt, f3)], [f3])
        self.assertEqual(self.order(), [f3, r, f1, f2])
        VQ.front(self.rt, f2)
        self.assertEqual(self.order(), [f2, f3, r, f1])

    def test_a_series_moves_as_a_block_in_its_order(self):
        f1 = self.queue(1)
        s = [self.queue(7, repeat={"run": i, "of": 3, "series": "S"}) for i in (1, 2, 3)]
        f2 = self.queue(2)
        moved = VQ.front(self.rt, s[1])   # the second run's button
        self.assertEqual([x["id"] for x in moved], [s[1], s[0], s[2]])
        self.assertEqual(self.order(), [*s, f1, f2])

    def test_refuses_an_id_no_longer_queued(self):
        f1 = self.queue(1)
        for rid in (f"{time.time_ns()}-pr9-00000000", "../queue/x", ""):
            with self.assertRaises(VQ.NotQueued):
                VQ.front(self.rt, rid)
        self.assertNotIn("front_at", json.loads((self.v / "queue" / f"{f1}.json").read_text()))

    def held_then_make_ci(self, front: bool) -> tuple[str | None, str, str]:
        """A ci-fast taken while a targeted run « waits » for Postgres (so the worker holds it
        back), a release's make ci queued meanwhile: (the request in the slot after two of the
        worker's polls, the ci-fast's id, the make ci's id). Both answered once the targeted
        run ends; the worker's log is kept in self.out.

        A poll is seen, not timed: each one reads waiting/ (VQ.targeted_waiting) and removes the
        marker of a dead pid, then, the targeted run still waiting, weighs the queue. A dead
        marker gone twice after r was queued = the queue weighed at least once with r in it, and
        the worker back in a's hold (yielded, r answered and a taken again, or never yielded)."""
        a = self.queue(1, **({"front_at": time.time_ns()} if front else {}))
        holder = subprocess.Popen(["sleep", "600"])
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        (self.v / "waiting" / str(holder.pid)).touch()
        w = subprocess.Popen([sys.executable, str(ROOT / "bin/verify"), "worker"], env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(lambda: w.poll() is None and (w.kill(), w.communicate()))
        cur = self.v / "current.json"
        slot = lambda: cur.exists() and json.loads(cur.read_text() or "{}").get("id") or None   # noqa: E731
        until(lambda: slot() == a, f"the worker taking {a}")
        r = self.queue(kind="release")
        for n in (1, 2):
            dead = subprocess.Popen(["true"])
            dead.wait()
            marker = self.v / "waiting" / str(dead.pid)
            marker.touch()
            until(lambda: not marker.exists(), f"the worker's poll {n} after {r} was queued")
        held = slot()
        holder.kill(), holder.wait()
        out, _ = w.communicate(timeout=60)
        self.assertEqual(w.returncode, 0, out)
        self.out = out
        return held, a, r

    def answered_first(self, x: str, y: str) -> bool:
        """x's answer logged before y's: the worker answers one request at a time and logs
        `<id>: <status> (…)` as it writes each result. Not the results' mtimes: two writes in a
        row often share one on ext4 (coarse timestamps), and `<` then fails at random."""
        def at(rid: str) -> int:
            status = json.loads((self.v / "results" / f"{rid}.json").read_text())["status"]
            line = f"] {rid}: {status} ("
            self.assertEqual(self.out.count(line), 1, self.out)
            return self.out.index(line)
        return at(x) < at(y)

    def test_a_ci_fast_put_in_front_does_not_yield_to_a_later_make_ci(self):
        held, a, r = self.held_then_make_ci(front=True)
        self.assertEqual(held, a)   # a stayed in the slot, r waited
        self.assertTrue(self.answered_first(a, r))

    def test_a_plain_ci_fast_still_yields_to_a_make_ci(self):
        held, a, r = self.held_then_make_ci(front=False)
        self.assertEqual(held, a)   # back in the queue, r ran, then a taken again
        self.assertTrue(self.answered_first(r, a))


if __name__ == "__main__":
    unittest.main()
