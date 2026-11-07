"""guildery.domain.verification: the verification queue's rules, from data alone (no file, no clock)."""
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import verification as V  # noqa: E402

SHA = "a" * 40
REVIEW_READY = "Guildery review\nverdict: ready for Director"


class Priority(unittest.TestCase):
    def test_the_queue_order(self):
        reqs = [{"id": "5-pr1-x"}, {"id": "3-pr2-x"}, {"id": "9-auto-2026-11-02-x", "auto": "2026-11-02"},
                {"id": "8-deps-2026-11-x", "deps": "2026-11"}, {"id": "7-release-1.0.0-x", "release": "1.0.0"},
                {"id": "4-pr3-x", "front_at": 100}, {"id": "6-pr4-x", "front_at": 200}]
        order = [r["id"] for r in sorted(reqs, key=V.priority)]
        self.assertEqual(order, ["6-pr4-x", "4-pr3-x",                       # put in front, the latest first
                                 "7-release-1.0.0-x", "8-deps-2026-11-x", "9-auto-2026-11-02-x",   # a make ci: release, deps, auto
                                 "3-pr2-x", "5-pr1-x"])                       # then ci-fast, FIFO

    def test_a_request_without_a_readable_id_or_front_mark_is_the_oldest_of_its_kind(self):
        self.assertEqual(V.priority({}), (1, 0, 3, 0))
        self.assertEqual(V.priority({"id": "abc-pr1", "front_at": -5}), (1, 0, 3, 0))
        self.assertEqual(V.priority({"id": "12-pr1", "front_at": "x"}), (1, 0, 3, 12))


class PausedVersion(unittest.TestCase):
    def test_the_name_a_release_is_paused_under(self):
        self.assertEqual(V.paused_version({"release": "1.2.3"}), "1.2.3")
        self.assertEqual(V.paused_version({"auto": "2026-11-02"}), "auto-2026-11-02")
        self.assertEqual(V.paused_version({"deps": "2026-11"}), "deps-2026-11")
        self.assertEqual(V.paused_version({"base": "release/1.2.3"}), "1.2.3")

    def test_nothing_that_cannot_be_a_file_name_nor_a_branch_that_is_no_release(self):
        self.assertIsNone(V.paused_version({}))
        self.assertIsNone(V.paused_version({"base": "main"}))
        self.assertIsNone(V.paused_version({"base": "release/lot-x"}))
        self.assertIsNone(V.paused_version({"release": "../x"}))
        self.assertIsNone(V.paused_version({"release": "a" * 41}))


class Readings(unittest.TestCase):
    def test_mode_of_a_result_file_name(self):
        self.assertEqual(V.mode_of("full-abc-20261101T000000Z.json"), "full")
        self.assertEqual(V.mode_of("12-release-1.0.0-abcd1234.json"), "full")
        self.assertEqual(V.mode_of("12-targeted-abcd1234.json"), "targeted")
        self.assertEqual(V.mode_of("12-pr7-abcd1234.json"), "fast")

    def test_a_check_slug(self):
        self.assertEqual(V.check_slug("Backend: unit tests (py)"), "backend-unit-tests-py")

    def test_the_last_state_of_each_check_in_the_order_it_first_appeared(self):
        lines = ["[WAITING] lint", "[WAITING] unit tests", "noise", "[RUNNING] lint", "[SUCCESS] lint", "[FAIL] unit tests"]
        self.assertEqual(V.parse_check_states(lines), [{"name": "lint", "check": "lint", "state": "SUCCESS"},
                                                       {"name": "unit tests", "check": "unit-tests", "state": "FAIL"}])
        self.assertEqual(V.parse_check_states([]), [])

    def test_a_ledger(self):
        led = V.parse_ledger("result=red\ncheck_lint=SUCCESS|12\ncheck_unit-tests=FAIL|x\nfact_loc=412\nno equals sign\ncommit=" + SHA)
        self.assertEqual(led["result"], "red")
        self.assertEqual(led["commit"], SHA)
        self.assertEqual(led["checks"], {"lint": {"state": "SUCCESS", "seconds": 12}, "unit-tests": {"state": "FAIL", "seconds": None}})
        self.assertEqual(led["facts"], {"loc": "412"})


class HistoryStats(unittest.TestCase):
    def row(self, status, wait, mode="fast", source="run", failed=()):
        return {"mode": mode, "source": source, "status": status, "wait_s": wait, "failed": [{"check": c} for c in failed]}

    def test_waits_red_rate_and_the_top_failing_check_over_the_ci_fast_runs_only(self):
        rows = [self.row("green", 10), self.row("red", 30, failed=["unit", "lint"]), self.row("red", 20, failed=["unit"]),
                self.row("green", 99, source="ledger"),            # a ledger answer waited for nothing
                self.row("red", 5, mode="full", failed=["e2e"]),   # not a ci-fast
                self.row("error", None)]
        waits, recent = V.history_stats(rows)
        self.assertEqual(waits, {"avg_wait_s": 20, "median_wait_s": 20, "last_wait_s": 10, "max_wait_s": 30, "runs_counted": 3})   # last: the newest row, the first
        self.assertEqual(recent, {"fast": 5, "runs": 3, "red": 2, "red_rate": 0.67, "top_failing": {"check": "unit", "count": 2}})

    def test_nothing_counted_says_none(self):
        waits, recent = V.history_stats([])
        self.assertEqual(waits, {"avg_wait_s": None, "median_wait_s": None, "last_wait_s": None, "max_wait_s": None, "runs_counted": 0})
        self.assertEqual(recent, {"fast": 0, "runs": 0, "red": 0, "red_rate": None, "top_failing": None})


class AutoDue(unittest.TestCase):
    NOW = 1_800_000_000.0

    def pr(self, **kw):
        return {"lot": "2026-11-02", "headRefOid": SHA, "has_main": True, **kw}

    def due(self, pr, results=(), queued=()):
        return V.auto_due(pr, list(results), list(queued), self.NOW)

    def test_a_new_head_is_due(self):
        self.assertEqual(self.due(self.pr()), (True, f"no make ci on {SHA[:8]} yet"))

    def test_what_is_not_asked_and_why(self):
        for pr, why in ((self.pr(isDraft=True), "draft"), (self.pr(mergeable="CONFLICTING"), "conflicts with main"),
                        (self.pr(has_main=False), "behind origin/main: the tick's sync rebases it first")):
            with self.subTest(why=why):
                self.assertEqual(self.due(pr), (False, why))

    def test_a_run_waiting_or_answered_green_or_red_is_never_asked_again(self):
        mine = {"auto": "2026-11-02", "sha": SHA}
        self.assertFalse(self.due(self.pr(), queued=[mine])[0])
        self.assertEqual(self.due(self.pr(), results=[{**mine, "status": "red", "id": "r1"}]), (False, f"red on {SHA[:8]} (r1)"))
        self.assertFalse(self.due(self.pr(), results=[{**mine, "status": "green", "id": "g1"}])[0])

    def test_an_unverified_head_waits_out_the_retry_delay(self):
        done = lambda ago: {"auto": "2026-11-02", "sha": SHA, "status": "refused", "finished_at": _iso(self.NOW - ago)}  # noqa: E731
        self.assertEqual(self.due(self.pr(), results=[done(600)]), (False, f"not verified on {SHA[:8]} 10 min ago: again after 60 min"))
        self.assertEqual(self.due(self.pr(), results=[done(3700)]), (True, f"again on {SHA[:8]} after 60 min"))

    def test_another_head_or_lot_does_not_count(self):
        other = {"auto": "2026-11-03", "sha": SHA, "status": "green", "id": "x"}
        self.assertTrue(self.due(self.pr(), results=[other], queued=[other])[0])


class PrefetchDue(unittest.TestCase):
    def pr(self, **kw):
        return {"number": 7, "baseRefName": "release/1.2.3", "headRefOid": SHA, **kw}

    def test_a_pr_onto_a_release_with_no_ci_fast_is_due(self):
        self.assertEqual(V.prefetch_due(self.pr(), [], []), (True, f"no ci-fast on {SHA[:8]}"))

    def test_what_is_not_asked_and_why(self):
        cases = [({"baseRefName": "main"}, "base main is not release/<v>"), ({"baseRefName": ""}, "base ? is not release/<v>"),
                 ({"isDraft": True}, "draft"), ({"labels": [{"name": "status:blocked"}]}, "status:blocked"),
                 ({"mergeable": "CONFLICTING"}, "conflicts with release/1.2.3"), ({"headRefOid": ""}, "no head")]
        for kw, why in cases:
            with self.subTest(why=why):
                self.assertEqual(V.prefetch_due(self.pr(**kw), [], []), (False, why))

    def test_a_ci_fast_of_this_head_waiting_or_answered_is_enough(self):
        mine = {"pr": 7, "sha": SHA, "mode": "fast", "id": "i1", "status": "green"}
        self.assertEqual(V.prefetch_due(self.pr(), [], [mine]), (False, f"a ci-fast on {SHA[:8]} is queued or running"))
        self.assertEqual(V.prefetch_due(self.pr(), [mine], []), (False, f"ci-fast green on {SHA[:8]} (i1)"))
        self.assertTrue(V.prefetch_due(self.pr(), [{**mine, "mode": "full"}, {**mine, "pr": 8}, {**mine, "sha": "b" * 40}], [])[0])


class ReviewReady(unittest.TestCase):
    def view(self, body=REVIEW_READY, at="2026-11-01T10:00:00Z", committed="2026-11-01T09:00:00Z"):
        return {"comments": [{"body": body, "createdAt": at}], "commits": [{"committedDate": committed}]}

    def test_a_ready_review_newer_than_the_last_commit(self):
        self.assertEqual(V.review_ready(self.view()), (True, "review ready"))

    def test_a_review_carried_over_a_rebase_says_so(self):
        body = "Guildery review (reconduite)\nverdict: ready for Director"
        self.assertEqual(V.review_ready(self.view(body)), (True, "review carried over a rebase"))

    def test_what_is_not_ready_and_why(self):
        self.assertEqual(V.review_ready({"comments": [{"body": "looks good", "createdAt": ""}]}), (False, "no Guildery review"))
        self.assertEqual(V.review_ready(self.view(committed="2026-11-01T11:00:00Z")), (False, "commits since its latest Guildery review"))
        self.assertEqual(V.review_ready(self.view("Guildery review\nverdict: needs fixes")),
                         (False, "latest Guildery review is not « ready for Director »"))

    def test_an_unreadable_time_is_as_old_as_can_be(self):
        self.assertEqual(V.iso_ts("nope"), 0.0)
        self.assertEqual(V.iso_ts(None), 0.0)
        self.assertEqual(V.review_ready(self.view(at="?"))[0], False)


def _iso(epoch: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


if __name__ == "__main__":
    unittest.main()
