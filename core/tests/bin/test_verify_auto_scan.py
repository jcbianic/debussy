"""Verifier.work("auto-scan")'s decision: an open PR auto/<lot> → main gets its lot's make ci once per head
that contains origin/main; a red stays an issue, a refusal is asked again after the retry delay on the same head.
A due lot is asked for, and said so in the queue's log (`auto-scan: #<pr> auto/<lot>: <why>`); a lot not due is
not mentioned. Its worktree cannot be prepared here (nothing to fetch): the ask ends as a `refused` result."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_config import Config, Tuning  # noqa: E402
from guildery.service.verification import Verifier  # noqa: E402

LOT, HEAD, OLD = "2026-10-05", "a" * 40, "b" * 40
NOW = datetime(2026, 10, 6, 15, 0, tzinfo=timezone.utc)
RETRY_MIN = 60


class NoOrigin:
    """A git with no origin to fetch from and a main that is, or is not, in the PR's history."""

    def __init__(self, has_main: bool):
        self.has_main = has_main

    def fetch(self, *refspecs):
        pass

    def read(self, *args, strip=True):
        if args[:2] == ("merge-base", "--is-ancestor") and not self.has_main:
            raise GitError("not an ancestor", 1)
        if args[0] == "rev-parse":
            raise GitError("no origin here")
        return ""


class AutoDue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.v = self.home / "runtime/verify"
        for d in ("queue", "results"):
            (self.v / d).mkdir(parents=True)

    def result(self, status, sha=HEAD, lot=LOT, minutes_ago=5):
        at = datetime.fromtimestamp(NOW.timestamp() - minutes_ago * 60, timezone.utc).isoformat(timespec="seconds")
        rid = f"1-auto-{lot}-{sha[:8]}"
        (self.v / "results" / f"{rid}-{status}.json").write_text(json.dumps(
            {"id": rid, "auto": lot, "sha": sha, "mode": "full", "status": status, "finished_at": at}))

    def due(self, has_main=True, queued=(), **pr):
        row = {"number": 2208, "baseRefName": "main", "headRefName": f"auto/{LOT}", "headRefOid": HEAD, "isDraft": False,
               "mergeable": "MERGEABLE", "labels": [{"name": "auto"}]} | pr
        h = self.home
        cfg = Config(home=h, state=h, inklyne=h / "inklyne", repo="o/inklyne", release_branch="release/1.0.0",
                     runtime=h / "runtime", logs=h / "runtime/logs", inbox=h / "bridge/inbox", outbox=h / "bridge/outbox",
                     auto_paths=(), max_app_loc=0, max_total_loc=0, max_files=0, catalogue=h / "c.json", routine_runs=h / "r.jsonl",
                     tuning=Tuning(auto_full_retry_min=RETRY_MIN))
        for i, req in enumerate(queued):
            (self.v / "queue" / f"{i + 10}-x.json").write_text(json.dumps({"id": f"{i + 10}-x", **req}))
        said: list[str] = []
        Verifier(cfg, github=FakeGithub("o/inklyne", prs=[row]), git=lambda cwd: NoOrigin(has_main), store=StateStore(h),
                     clock=lambda: NOW, kick=lambda: None, say=lambda tag, text: said.append(text)).work("auto-scan")
        return any(text.startswith("auto-scan: #2208 auto/") for text in said)

    def test_ready_head_without_run_is_due(self):
        self.assertTrue(self.due())

    def test_draft_conflicting_or_behind_main_wait(self):
        self.assertFalse(self.due(isDraft=True))
        self.assertFalse(self.due(mergeable="CONFLICTING"))
        self.assertFalse(self.due(has_main=False))   # the tick's sync rebases it first
        self.assertTrue(self.due(mergeable="UNKNOWN"))   # GitHub still computing: only a conflict holds it

    def test_run_of_this_head_queued_or_running(self):
        self.assertFalse(self.due(queued=[{"auto": LOT, "sha": HEAD, "mode": "full"}]))
        # Another lot's run, or this lot's on its head before the rebase, doesn't count.
        self.assertTrue(self.due(queued=[{"auto": "2026-10-05-2", "sha": HEAD}, {"auto": LOT, "sha": OLD}]))

    def test_green_or_red_on_head_is_final(self):
        for status in ("green", "red"):
            with self.subTest(status=status):
                self.result(status, minutes_ago=600)
                self.assertFalse(self.due())
                for f in (self.v / "results").glob("*"):
                    f.unlink()

    def test_not_verified_on_head_asked_again_after_an_hour(self):
        for status in ("refused", "error", "stale"):
            with self.subTest(status=status):
                self.result(status, minutes_ago=RETRY_MIN - 1)
                self.assertFalse(self.due())
                for f in (self.v / "results").glob("*"):
                    f.unlink()
                self.result(status, minutes_ago=RETRY_MIN + 1)
                self.assertTrue(self.due())
                for f in (self.v / "results").glob("*"):
                    f.unlink()

    def test_latest_refusal_counts(self):
        self.result("refused", minutes_ago=300)
        self.result("error", minutes_ago=10)
        self.assertFalse(self.due())

    def test_new_head_after_rebase_is_due(self):
        # The old head's green and a fresh refusal on it say nothing about the rebased head.
        self.result("green", sha=OLD)
        self.result("refused", sha=OLD, minutes_ago=1)
        self.assertTrue(self.due())

    def test_other_lot_results_ignored(self):
        self.result("green", lot="2026-10-05-2")
        self.assertTrue(self.due())


if __name__ == "__main__":
    unittest.main()
