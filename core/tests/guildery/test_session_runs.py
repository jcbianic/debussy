"""SessionRuns, the runner's reports (ADR 0013 D8): started once, ended settled once (a stopped run never again), what waited
delivered at the end; the watcher of a cloud builder (GitHub through ClaudeCloud.watch on a FakeGithub) and of a cloud improve-*
(its report on origin); and one run end to end: a real ClaudeLocal on a stub claude reporting through bin/lib/session-runs."""
import json
import os
import stat
import sys
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from tests.guildery.session_fixture import CONF, ROOT, Case, FakeGit

from guildery.domain.session_ledger import Run, SessionEntry, engine
from guildery.repository.agent_cloud import ClaudeCloud
from guildery.repository.agent_runner import ClaudeLocal, Ref
from guildery.repository.git import GitError
from guildery.repository.session_store import SqliteSessionStore
from guildery.service.agent_ops import Start
from guildery.service.session_runs import SessionRuns
from guildery.service.sessions import Sessions

SESSION = "session_01Abc"
URL = f"https://claude.ai/code/{SESSION}"
PULLS = "repos/o/inklyne/pulls?head=o:build-7&state=open"
SINCE = "since=2026-11-03T12:00:00Z&per_page=100"


class LocalCloud(ClaudeCloud):
    """The cloud adapter with its launch played here: the run's state written as a launch leaves it, no CLI, no watcher process
    (the test runs the watcher's loop itself, through SessionRuns.cloud_watch)."""

    def launch(self, l):
        self._write(l.run, {"session": SESSION, "url": URL, "branch": "build-7", "started": self._clock(), "cwd": l.cwd})
        return Ref(l.run, None, SESSION, None)


class FakeOrigin(FakeGit):
    """The home's repository as the improve-* watcher reads it: the report branch on origin (its sha, its files)."""

    def __init__(self):
        super().__init__("main")
        self.sha, self.files, self.pushes = "", {}, []

    def read(self, *args):
        if args[0] == "ls-remote":
            return f"{self.sha}\trefs/heads/{args[2].removeprefix('refs/heads/')}" if self.sha else ""
        if args[0] == "ls-tree":
            return "\n".join(self.files)
        return super().read(*args)

    def fetch(self, *specs, prune=False):
        pass

    def blob(self, rev, path):
        if path not in self.files:
            raise GitError(f"no {path}")
        return self.files[path]

    def push(self, src, branch, *, expect):
        self.pushes.append((src, branch))
        return None


class RunsCase(Case):
    def setUp(self):
        super().setUp()
        self.cloud = LocalCloud(self.home / "runtime/logs", self.github, "o/inklyne", control=["x"], poll_s=60, timeout_s=600,
                                git=self.git, clock=lambda: self.now.timestamp(), sleep=lambda s: (self.sleep(s), self.on_sleep()))
        self.build()
        self.on_sleep = lambda: None

    def runs(self) -> SessionRuns:
        def sleep(s):
            self.sleep(s)
            self.on_sleep()
        return SessionRuns(self.core, self.db, cloud=self.cloud, git=self.git, home=self.home, poll_s=60, timeout_s=600,
                           clock=lambda: self.now, sleep=sleep, warn=self.warned.append)


class Reports(RunsCase):
    def test_started_makes_a_starting_run_running_with_its_pid_once(self):
        at = self.now.isoformat(timespec="seconds")
        with self.db.transaction():
            self.db.save_session(SessionEntry("s-1", "card-9", "orchestrator", "claude", "starting", at, name="card-9"))
            self.db.save_run(Run("r-1", "s-1", 1, "starting", at, engine("test")))
        self.assertEqual((self.runs().started("r-1", 4242).status, self.svc.get("card-9").run.pid), ("running", 4242))
        self.assertEqual(self.runs().started("r-1", 99).pid, 4242)
        self.assertEqual(len(self.events("run.start")), 1)

    def test_ended_settles_the_run_with_what_the_agent_read_once(self):
        told = self.start("card-1")
        self.agent.finish(told.run, result="all done", cost=1.5, turns=3)
        run = self.runs().ended(told.run, 0, 4001)
        self.assertEqual((run.status, run.result, run.cost_usd, run.turns, run.exit_code), ("done", "all done", 1.5, 3, 0))
        again = self.runs().ended(told.run, 1, 4001)
        self.assertEqual((again.status, again.exit_code), ("done", 0))
        self.assertEqual(len(self.events("run.settle")), 1)

    def test_a_failing_exit_is_failed(self):
        told = self.start("card-1")
        self.agent.finish(told.run, rc=3)
        self.assertEqual(self.runs().ended(told.run, 3, 4001).status, "failed")

    def test_a_stopped_run_is_never_settled_again(self):
        told = self.start("card-2")
        self.svc.stop("card-2")
        self.agent.finish(told.run, result="late", rc=0)
        run = self.runs().ended(told.run, -15, 4001)
        self.assertEqual((run.status, run.result), ("stopped", "stopped"))
        self.assertEqual(self.events("run.settle"), [])

    def test_the_end_delivers_what_waited_and_closes_a_one_shot(self):
        told = self.start("card-3")
        self.svc.tell("card-3", "next")
        self.agent.finish(told.run)
        self.runs().ended(told.run, 0, 4001)
        v = self.svc.get("card-3")
        self.assertEqual((v.run.n, v.running), (2, True))
        one = self.start("review-1")
        self.agent.finish(one.run)
        self.runs().ended(one.run, 0, 4002)
        self.assertEqual(self.entry("review-1").closed_reason, "one-shot")


class CloudBuilder(RunsCase):
    def start_cloud(self):
        self.branches["/wt"] = FakeGit("build-7")
        return self.start("build-7", "Build #7", cwd="/wt", cloud=True, items=("issue-7",))

    def test_a_ready_pr_settles_it_done_with_its_pr_and_branch_on_the_session(self):
        told = self.start_cloud()
        self.github.rest[PULLS] = []
        later = [{"number": 12, "draft": False, "labels": [{"name": "pr:ready-for-review"}]}]
        self.github.rest[f"repos/o/inklyne/issues/7/comments?{SINCE}"] = []
        self.github.rest[f"repos/o/inklyne/issues/12/comments?{SINCE}"] = []
        self.on_sleep = lambda: self.github.rest.__setitem__(PULLS, later)
        run = self.runs().cloud_watch(told.run)
        self.assertEqual((run.status, run.result), ("done", "PR #12 prête (pr:ready-for-review)"))
        e = self.entry("build-7")
        self.assertEqual((e.items, e.branch, e.cloud_url), (("issue-7", "pr-12"), "build-7", URL))
        self.assertEqual(self.mails(pat="*cloud*"), [])

    def test_a_blocked_comment_settles_it_done_with_its_words(self):
        told = self.start_cloud()
        self.github.rest[PULLS] = []
        self.github.rest[f"repos/o/inklyne/issues/7/comments?{SINCE}"] = [{"body": "BLOCKED: no key"}]
        self.assertEqual(self.runs().cloud_watch(told.run).result, "BLOCKED: no key")

    def test_nothing_before_the_timeout_fails_it_and_tells_the_governor_the_url(self):
        told = self.start_cloud()
        run = self.runs().cloud_watch(told.run)
        self.assertEqual(run.status, "failed")
        self.assertIn("Aucune PR prête ni BLOCKED après 10 min", run.result)
        [mail] = self.mails(pat="*cloud*")
        self.assertIn(URL, mail.read_text())
        self.assertFalse(self.entry("build-7").closed)

    def test_a_stopped_run_is_not_watched(self):
        told = self.start_cloud()
        self.svc.stop("build-7")
        self.assertEqual(self.runs().cloud_watch(told.run).status, "stopped")
        self.assertEqual([c for c in self.github.calls if c[0] == "api"], [])


class CloudImprove(RunsCase):
    def start_improve(self):
        self.put("operating/workers.json", {"improve_where": "cloud"})
        self.origin = self.branches[str(self.home)] = FakeOrigin()
        wt = str(self.home / ".worktrees/improve-d1")
        self.wt = self.branches[wt] = FakeGit("improve-d1", why="improve-d1: cannot fetch it from origin")
        told = self.start("improve-d1", "Apply the card.")
        self.wt.why = ""
        return told

    def test_its_report_on_origin_ends_it_done_its_proof_copied_home(self):
        told = self.start_improve()
        self.origin.sha = "old"   # an earlier report: not this run's

        def report():
            self.origin.sha = "new"
            self.origin.files = {"report.md": b"done\nchanged the thing\n", "improve-d1.md": b"proof", "other.txt": b"x"}
        self.on_sleep = report
        run = self.runs().cloud_watch(told.run)
        self.assertEqual((run.status, run.result), ("done", "done\nchanged the thing"))
        self.assertEqual((self.home / "bridge/review/improve-d1.md").read_bytes(), b"proof")
        self.assertFalse((self.home / "bridge/review/other.txt").exists())
        self.assertEqual(self.wt.followed, ["improve-d1", "improve-d1"])   # once at its start, once at its end
        self.assertIn(("", "report/improve-d1"), self.origin.pushes)

    def test_a_blocked_report_fails_it_with_its_words(self):
        told = self.start_improve()
        self.origin.sha, self.origin.files = "", {}

        def report():
            self.origin.sha, self.origin.files = "s1", {"report.md": b"BLOCKED: the tests need a key\n"}
        self.on_sleep = report
        run = self.runs().cloud_watch(told.run)
        self.assertEqual((run.status, run.result), ("failed", "BLOCKED: the tests need a key"))
        self.assertEqual(self.mails(pat="*cloud*"), [])

    def test_no_report_before_the_timeout_fails_it_and_tells_the_governor(self):
        told = self.start_improve()
        run = self.runs().cloud_watch(told.run)
        self.assertEqual(run.status, "failed")
        self.assertIn("Aucun rapport report/improve-d1 après 10 min", run.result)
        self.assertEqual(len(self.mails(pat="*cloud*")), 1)


class EndToEnd(unittest.TestCase):
    """A run through the real runner: ClaudeLocal starts its supervisor on a stub claude, the supervisor reports `started` and
    `ended` through bin/lib/session-runs (a process of its own, the tree's guildery.conf with GUILDERY_HOME the throwaway home),
    and the ledger shows the run settled and the one-shot session closed."""

    def setUp(self):
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.stub = self.home / "claude-stub"
        result = {"type": "result", "subtype": "success", "is_error": False, "result": "stub says hi", "num_turns": 2,
                  "total_cost_usd": 0.25, "modelUsage": {}}
        self.stub.write_text(f"#!/bin/sh\ncat > /dev/null\nprintf '%s\\n' '{json.dumps(result)}'\nexit 0\n")
        self.stub.chmod(self.stub.stat().st_mode | stat.S_IXUSR)

    def test_a_run_reports_its_start_and_end_through_session_runs(self):
        from guildery.repository.settings import Settings
        from guildery.repository.state_store import StateStore
        env = {"GUILDERY_HOME": str(self.home), "PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "/")}
        with mock.patch.dict(os.environ, {"GUILDERY_HOME": str(self.home)}):
            settings = Settings.load(ROOT, env)
            logs = self.home / "runtime/logs"
            local = ClaudeLocal(logs, self.home / "claude", {}, claude=str(self.stub),
                                control=[str(ROOT / "core/bin/lib/session-runs")])
            db = SqliteSessionStore(self.home / "memory/log/sessions.sqlite")
            svc = Sessions(db, StateStore(self.home), settings, local, home=self.home, code=ROOT, environ=env,
                           caller=engine("test"))
            told = svc.tell("review-1", "go", start=Start(role="review-1", cwd=str(self.home), force_unknown=True))
            proc = local._procs[told.run]
            proc.wait(timeout=60)
        reader = SqliteSessionStore(self.home / "memory/log/sessions.sqlite", readonly=True)
        run = reader.runs(id=told.run)[0]
        self.assertEqual((run.status, run.result, run.exit_code, run.cost_usd, run.pid), ("done", "stub says hi", 0, 0.25, proc.pid),
                         (logs / f"{told.run}.err").read_text() if (logs / f"{told.run}.err").exists() else "")
        entry = reader.session(told.session)
        self.assertEqual((entry.status, entry.closed_reason), ("done", "one-shot"))


if __name__ == "__main__":
    unittest.main()
