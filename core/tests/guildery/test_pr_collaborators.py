"""The collaborators behind PullRequests, built on their own ports: Sizer, Merger and TargetedRuns take explicit dependencies and
nothing of PullRequests. (Through the facade, the same behaviour is in test_pull_requests, test_auto_merge, test_release_merge
and test_testrun_hold.)"""
import json
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_merge import Merger  # noqa: E402
from guildery.service._pr_size import Sizer  # noqa: E402
from guildery.service._pr_testrun import TargetedRuns  # noqa: E402
from tests.guildery.test_pull_requests import NOW, SHA, FakeGit, classify, comments_of_py, config  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()


class SizerOnItsOwn(Base):
    def sizer(self, git, gh, **kw):
        args = dict(github=gh, git=lambda cwd: git, product=self.home / "inklyne", release_branch="release/1.0.0",
                    max_app_loc=200, max_total_loc=10, max_files=15, loc_tools=(classify, comments_of_py))
        return Sizer(**{**args, **kw})

    def test_the_caps_it_is_given_decide_the_box(self):
        git = FakeGit({("merge-base",): "base0", ("diff", "--numstat"): "11\t0\tdocs/a.md"})
        gh = FakeGithub("o/r", prs=[{"number": 7, "baseRefName": "main", "headRefOid": SHA, "body": ""}])
        report = self.sizer(git, gh).size(7)
        self.assertIn("> [!WARNING]", report.box)
        self.assertIn("total +11 > 10", report.box)
        self.assertEqual(gh.bodies, {})   # no update asked: the body stays

    def test_the_default_base_is_the_release_branch_it_is_given(self):
        git = FakeGit({("merge-base",): "mb", ("diff", "--numstat"): ""})
        self.sizer(git, FakeGithub("o/r")).size(None, repo=self.home)
        self.assertIn(("fetch", "release/1.0.0"), git.calls)

    def test_without_tools_it_loads_inklynes_own_from_its_checkout(self):
        loc = self.home / "inklyne/scripts/loc-history"
        loc.mkdir(parents=True)
        (loc / "collect_loc_history.py").write_text("def classify(path):\n    return 'backend_app'\n")
        (loc / "pr_metrics.py").write_text("def _comment_counter(path):\n    return None\n")
        self.addCleanup(lambda: [sys.modules.pop(m, None) for m in ("collect_loc_history", "pr_metrics")])
        self.addCleanup(lambda: sys.path.remove(str(loc)) if str(loc) in sys.path else None)
        git = FakeGit({("merge-base",): "mb", ("diff", "--numstat"): "2\t0\tapp/x.py", ("diff", "-U0"): "@@ -0,0 +1,2 @@\n",
                       ("show", "HEAD:app/x.py"): "a\nb\n"})
        report = self.sizer(git, FakeGithub("o/r"), loc_tools=None).size(None, repo=self.home)
        self.assertEqual(report.measured["rows"]["backend"], [2, 0])


class MergerOnItsOwn(Base):
    def test_a_merge_is_logged_with_the_clock_it_is_given(self):
        row = {"number": 9, "state": "OPEN", "isDraft": False, "baseRefName": "auto/2026-11-03", "headRefName": "b", "headRefOid": SHA,
               "changedFiles": 1, "commits": [{"committedDate": "2026-11-03T10:00:00Z"}], "body": "",
               "comments": [{"createdAt": "2026-11-03T11:00:00Z", "body": "## Guildery review\nVerdict: ready for Director\n0 blockers"}]}
        gh = FakeGithub("o/inklyne", prs=[row], rest={"repos/o/inklyne/pulls/9/files": [{"filename": "backend/tests/a.py", "additions": 2}]})
        (self.home / "runtime/verify/results").mkdir(parents=True)
        (self.home / "runtime/verify/results" / f"1-pr9-{SHA[:8]}.json").write_text(
            '{"pr": 9, "sha": "%s", "mode": "fast", "status": "green"}' % SHA)
        merger = Merger(config(self.home), github=gh, store=StateStore(self.home), clock=lambda: NOW)
        r = merger.merge("9", into="auto")          # the PR number may come as text
        self.assertEqual((r.status, r.pr, r.sha), ("merged", 9, SHA))
        log = (self.home / "runtime/logs/auto-merge.log").read_text()
        self.assertEqual(log, f"{NOW.astimezone().isoformat(timespec='seconds')} merged #9 → auto/2026-11-03 (01234567)\n")

    def test_an_unknown_target_is_refused_before_anything_is_read(self):
        gh = FakeGithub("o/inklyne")
        with self.assertRaises(ValueError):
            Merger(config(self.home), github=gh, store=StateStore(self.home), clock=lambda: NOW).merge(9, into="main")


class TargetedRunsOnItsOwn(Base):
    def setUp(self):
        super().setUp()
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):   # run() leaves them ignored on its way out
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        self.said: list = []

    def runs(self, **kw) -> TargetedRuns:
        args = dict(github=FakeGithub(""), git=lambda cwd: FakeGit(), environ=dict(os.environ), say=lambda tag, text: self.said.append((tag, text)))
        return TargetedRuns(config(self.home, repo=""), **{**args, **kw})

    def results(self) -> list[dict]:
        return [json.loads(f.read_text()) for f in (self.home / "runtime/verify/results").glob("*-targeted-*.json")]

    def test_a_light_command_runs_unlocked_and_is_recorded(self):
        self.assertEqual(self.runs().run(["bash", "-c", "exit 0"], cwd=self.home), 0)
        [rec] = self.results()
        self.assertEqual((rec["mode"], rec["status"], rec["locked"], rec["pr"], rec["sha"]), ("targeted", "green", False, None, None))

    def test_a_guildery_conf_that_could_not_be_read_runs_the_command_and_says_it_is_not_recorded(self):
        runs = TargetedRuns(config(self.home, repo="", runtime=Path("")), github=FakeGithub(""), git=lambda cwd: FakeGit(),
                            say=lambda tag, text: self.said.append((tag, text)), conf_error="no such file")
        self.assertEqual(runs.run(["bash", "-c", "exit 4"], cwd=self.home), 4)
        self.assertEqual(self.said, [("testrun", "cannot read guildery.conf (no such file): this run is not recorded")])
        self.assertEqual(self.results(), [])


if __name__ == "__main__":
    unittest.main()
