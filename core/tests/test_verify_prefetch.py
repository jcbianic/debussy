"""Verifier.work("auto-scan")'s prefetch (improve-2026-10-29-p1-1): the lane idle (no request
waiting or running, no worker alive, no operating/NO_VERIFY), the ci-fast of one open PR
onto release/<v> whose latest Guildery review (or the one bin/sweep carried over a rebase)
says ready for Director, newer than its last commit, and whose head has no ci-fast yet: queued
without waiting, one per pass, an event verify.prefetch each; a stage (a PR stacked on another)
never. Throwaway worktrees, queue and events; gh and the worker kick are stand-ins."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.gh_listed import Listed
from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_config import Config  # noqa: E402
from guildery.service.verification import Verifier  # noqa: E402

REL = "release/1.6.0"
REVIEWED, COMMITTED = "2026-10-28T22:00:00Z", "2026-10-28T21:00:00Z"
READY = "## Guildery review\n- **Verdict:** `ready for Director`\n- 0 blockers\n"


def git(*args, cwd) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Prefetch(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        self.root, runtime = root, root / "runtime"
        v = runtime / "verify"
        for d in ("queue", "results", "logs"):
            (v / d).mkdir(parents=True)
        self.queue, self.results, self.events = v / "queue", v / "results", root / "memory/log/events"
        self.kick = mock.Mock()
        self.gh_calls: list[tuple] = []
        self.prs: list[dict] = []
        self.views: dict[int, dict] = {}
        cfg = Config(home=root, state=root, product=root / "inklyne", repo="o/inklyne", release_branch=REL,
                     runtime=runtime, logs=runtime / "logs", inbox=root / "bridge/inbox", outbox=root / "bridge/outbox",
                     auto_paths=(), max_app_loc=0, max_total_loc=0, max_files=0, catalogue=root / "c.json", routine_runs=root / "r.jsonl")
        self.service = Verifier(cfg, github=Listed(self), git=Git, store=StateStore(root), environ=dict(os.environ), kick=self.kick)

    def worktree(self, branch: str, ledger_green: bool = False) -> str:
        """The PR's worktree in inklyne/.claude/worktrees, one commit; `make ci-status` says green
        when `ledger_green` (inklyne's ledger has the commit), else make finds no such target."""
        wt = self.root / "inklyne/.claude/worktrees" / branch
        wt.mkdir(parents=True)
        git("init", "-q", cwd=wt)
        if ledger_green:
            (wt / "Makefile").write_text("ci-status:\n\t@echo green\n")
        (wt / "app.txt").write_text(branch + "\n")
        git("add", "-A", cwd=wt)
        git("commit", "-q", "-m", branch, cwd=wt)
        return git("rev-parse", "HEAD", cwd=wt)

    def add_pr(self, n: int, base: str = REL, review: str | None = READY, reviewed: str = REVIEWED,
               ledger_green: bool = False, **kw) -> str:
        branch = f"pr-{n}"
        head = self.worktree(branch, ledger_green)
        self.prs.append({"number": n, "baseRefName": base, "headRefName": branch, "headRefOid": head,
                         "isDraft": False, "mergeable": "MERGEABLE", "labels": []} | kw)
        self.views[n] = {"commits": [{"committedDate": COMMITTED}],
                         "comments": [{"body": "a comment of his", "createdAt": REVIEWED}]
                         + ([{"body": review, "createdAt": reviewed}] if review else [])}
        return head

    def scan(self) -> int:
        return self.service.work("auto-scan")

    def calls(self) -> list[tuple]:
        """The GitHub calls the prefetch made: the auto lots' listing, which every pass starts with, apart."""
        return [c for c in self.gh_calls if c[:2] != ("prs", "main")]

    def requests(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted(self.queue.glob("*.json"))]

    def prefetch_events(self) -> list[dict]:
        return [e for f in sorted(self.events.glob("*.jsonl")) for line in f.read_text().splitlines()
                if (e := json.loads(line))["kind"] == "verify.prefetch"]

    def test_idle_lane_queues_one_ready_release_pr_then_nothing_while_it_waits(self):
        head = self.add_pr(2464)
        self.add_pr(2478)
        self.assertEqual(self.scan(), 0)
        [req] = self.requests()
        self.assertEqual((req["pr"], req["sha"], req["mode"], req["requester"]), (2464, head, "fast", "prefetch"))
        [ev] = self.prefetch_events()
        self.assertEqual((ev["pr"], ev["sha"], ev["id"], ev["answer"]), (2464, head, req["id"], "queued"))
        self.kick.assert_called_once_with()
        # The queue no longer empty: the next pass asks for nothing, not even the other ready PR.
        self.gh_calls.clear()
        self.assertEqual(self.scan(), 0)
        self.assertEqual(len(self.requests()), 1)
        self.assertEqual(self.calls(), [])

    def test_busy_lane_asks_nothing(self):
        self.add_pr(2464)
        current = self.queue.parent / "current.json"
        slot = self.queue.parent / "slot.lock"
        busy = {
            "operating/NO_VERIFY": lambda: (self.root / "operating").mkdir() or (self.root / "operating/NO_VERIFY").touch(),
            "a request running": lambda: current.write_text(json.dumps({"id": "1-pr9-00000000", "sha": "0" * 40, "mode": "fast"})),
            "a worker alive": lambda: slot.write_text(str(os.getpid())),
        }
        for what, make_busy in busy.items():
            with self.subTest(what):
                make_busy()
                self.assertEqual(self.scan(), 0)
                self.assertEqual(self.requests(), [])
                self.assertEqual(self.calls(), [])
                self.kick.assert_not_called()
                for p in (current, slot, self.root / "operating/NO_VERIFY"):
                    p.unlink(missing_ok=True)

    def test_stage_draft_blocked_or_conflicting_pr_asks_nothing(self):
        cases = {"stage": {"base": "pr-2464"}, "main": {"base": "main"}, "draft": {"isDraft": True},
                 "status:blocked": {"labels": [{"name": "status:blocked"}]}, "conflicting": {"mergeable": "CONFLICTING"}}
        for n, (what, kw) in enumerate(cases.items(), 2600):
            with self.subTest(what):
                self.prs.clear()
                self.add_pr(n, **kw)
                self.scan()
                self.assertEqual(self.requests(), [])
                self.assertEqual(self.prefetch_events(), [])

    def test_review_must_be_ready_and_newer_than_the_last_commit(self):
        not_ready = {
            "no review": {"review": None},
            "needs fixes": {"review": "## Guildery review\n- **Verdict:** `needs fixes`\n- 1 blocker: x\n"},
            "blocked by base": {"review": "## Guildery review\n- **Verdict:** `blocked by base — release/1.6.0 @ 2400e5d1, attend #1962`\n"},
            "commits since": {"reviewed": "2026-10-28T20:00:00Z"},
        }
        for n, (what, kw) in enumerate(not_ready.items(), 2700):
            with self.subTest(what):
                self.prs.clear()
                self.add_pr(n, **kw)
                self.scan()
                self.assertEqual(self.requests(), [])
        # bin/sweep's review carried over a rebase counts as the latest review.
        self.prs.clear()
        head = self.add_pr(2800, review="## Guildery review (reconduite)\n- **Verdict:** `ready for Director`\n\n"
                                        "ci-fast ne se reconduit pas : la tête a besoin de son propre run vert.\n")
        self.scan()
        self.assertEqual([(r["pr"], r["sha"]) for r in self.requests()], [(2800, head)])
        self.assertEqual(self.prefetch_events()[-1]["review"], "review carried over a rebase")

    def test_head_with_a_result_or_a_worktree_elsewhere_asks_nothing(self):
        head = self.add_pr(2464)
        (self.results / f"1-pr2464-{head[:8]}.json").write_text(json.dumps(
            {"id": f"1-pr2464-{head[:8]}", "pr": 2464, "sha": head, "mode": "fast", "status": "red"}))
        self.scan()
        self.assertEqual(self.requests(), [])
        # The worktree not at the PR's head (a push from elsewhere): `request` would run another commit.
        self.prs[0]["number"], self.prs[0]["headRefOid"] = 2465, "f" * 40
        self.views[2465] = self.views[2464]
        self.scan()
        self.assertEqual(self.requests(), [])

    def test_head_green_in_the_ledger_is_answered_and_release_merge_sees_it(self):
        head = self.add_pr(2464, ledger_green=True)
        self.scan()
        self.assertEqual(self.requests(), [])
        self.kick.assert_not_called()
        self.assertEqual(self.prefetch_events()[0]["answer"], "ledger")
        [answer] = [json.loads(p.read_text()) for p in self.results.glob(f"*-pr2464-{head[:8]}.json")]
        self.assertEqual((answer["status"], answer["source"], answer["sha"]), ("green", "ledger", head))   # what release-merge reads


if __name__ == "__main__":
    unittest.main()
