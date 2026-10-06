"""bin/verify auto-scan's decision (auto_due): an open PR auto/<lot> → main gets
its lot's make ci once per head that contains origin/main; a red stays an
issue, a refusal is asked again after AUTO_FULL_RETRY_MIN on the same head."""
import unittest
from datetime import datetime, timezone

from tests.support import load_script

V = load_script("verify")

LOT, HEAD, OLD = "2026-10-05", "a" * 40, "b" * 40
NOW = datetime(2026, 10, 6, 15, 0, tzinfo=timezone.utc).timestamp()


def pr(**kw):
    return {"number": 2208, "lot": LOT, "headRefOid": HEAD, "isDraft": False, "mergeable": "MERGEABLE",
            "has_main": True} | kw


def result(status, sha=HEAD, lot=LOT, minutes_ago=5):
    at = datetime.fromtimestamp(NOW - minutes_ago * 60, timezone.utc).isoformat(timespec="seconds")
    return {"id": f"1-auto-{lot}-{sha[:8]}", "auto": lot, "sha": sha, "mode": "full", "status": status, "finished_at": at}


class AutoDue(unittest.TestCase):
    def due(self, p=None, results=(), queued=()):
        return V.auto_due(p or pr(), list(results), list(queued), NOW)[0]

    def test_ready_head_without_run_is_due(self):
        self.assertTrue(self.due())

    def test_draft_conflicting_or_behind_main_wait(self):
        self.assertFalse(self.due(pr(isDraft=True)))
        self.assertFalse(self.due(pr(mergeable="CONFLICTING")))
        self.assertFalse(self.due(pr(has_main=False)))   # the tick's sync rebases it first
        self.assertTrue(self.due(pr(mergeable="UNKNOWN")))   # GitHub still computing: only a conflict holds it

    def test_run_of_this_head_queued_or_running(self):
        self.assertFalse(self.due(queued=[{"auto": LOT, "sha": HEAD, "mode": "full"}]))
        # Another lot's run, or this lot's on its head before the rebase, doesn't count.
        self.assertTrue(self.due(queued=[{"auto": "2026-10-05-2", "sha": HEAD}, {"auto": LOT, "sha": OLD}]))

    def test_green_or_red_on_head_is_final(self):
        for status in ("green", "red"):
            with self.subTest(status=status):
                self.assertFalse(self.due(results=[result(status, minutes_ago=600)]))

    def test_not_verified_on_head_asked_again_after_an_hour(self):
        for status in ("refused", "error", "stale"):
            with self.subTest(status=status):
                self.assertFalse(self.due(results=[result(status, minutes_ago=V.AUTO_FULL_RETRY_MIN - 1)]))
                self.assertTrue(self.due(results=[result(status, minutes_ago=V.AUTO_FULL_RETRY_MIN + 1)]))

    def test_latest_refusal_counts(self):
        self.assertFalse(self.due(results=[result("refused", minutes_ago=300), result("error", minutes_ago=10)]))

    def test_new_head_after_rebase_is_due(self):
        # The old head's green and a fresh refusal on it say nothing about the rebased head.
        self.assertTrue(self.due(results=[result("green", sha=OLD), result("refused", sha=OLD, minutes_ago=1)]))

    def test_other_lot_results_ignored(self):
        self.assertTrue(self.due(results=[result("green", lot="2026-10-05-2")]))


if __name__ == "__main__":
    unittest.main()
