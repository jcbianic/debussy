"""PullRequests.chantiers(): the review start (bin/pr-review), the sweep (bin/sweep) and the build (bin/build), on fakes: no
subprocess, no gh, no claude. The sweep's rules read GitHub through FakeGithub and the Guildery's marks as files."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.pull_requests import PullRequests  # noqa: E402

from tests.guildery.test_pull_requests import config  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
READY = "## Guildery review\n**Verdict:** ready for Director\n"
FIXES = "## Guildery review\n**Verdict:** needs fixes\n- a blocker\n"
BLOCKED = "## Guildery review\n**Verdict:** blocked by base @ abcdef1234, attend #9\n"
CONF = 'SWEEP_MIN_INTERVAL_MIN="5"\nDELIVERY_BASE=""\nBUILD_EFFORT="high"\nRELEASE_BRANCH="release/1.5.0"\n'


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.home = Path(t.name)
        (self.home / "core/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "core/prompts/reviewer.md").write_text("REVIEWER PROMPT\n")
        (self.home / "core/prompts/builder.md").write_text("BUILDER PROMPT\n")
        (self.home / "norms").mkdir()
        (self.home / "norms/L5-quality.md").write_text("L5\n")
        (self.home / "inklyne").mkdir()
        self.now = NOW
        self.github = FakeGithub("o/inklyne")
        self.said, self.errs, self.calls, self.runs = [], [], [], []
        self.call_rc, self.run_answers = 0, {}
        self.settings(CONF)

    def settings(self, conf: str):
        (self.home / "guildery.conf").write_text(conf)
        self.s = Settings.load(self.home, {"HOME": str(self.home)}, now=NOW.timestamp())
        self.store = StateStore(self.home, clock=lambda: self.now)
        self.prs = PullRequests(config(self.home), github=self.github, git=Git, store=self.store, clock=lambda: self.now,
                                environ={})
        self.job = self.prs.chantiers(self.s, call=self.call, out=self.said.append, err=self.errs.append, run=self.shell)

    def call(self, argv):
        prompt = argv[argv.index("--prompt-file") + 1] if "--prompt-file" in argv else None
        self.calls.append((argv, Path(prompt).read_text() if prompt else None))
        return self.call_rc

    def shell(self, argv):
        self.runs.append(argv)
        return self.run_answers.get(Path(argv[0]).name, (0, ""))

    def log(self) -> str:
        p = self.home / "runtime/logs/tick.log"
        return p.read_text() if p.exists() else ""

    def mails(self, kind=""):
        return sorted((self.home / "runtime/mailboxes/governor").glob(f"*{kind}.md"))

    def pr(self, number=42, branch="41-fix", base="release/1.5.0", head="a" * 40, labels=(), draft=False, milestone="1.5.0", **kw):
        row = {"number": number, "headRefName": branch, "baseRefName": base, "headRefOid": head, "body": "TL;DR x", "isDraft": draft,
               "labels": [{"name": x} for x in labels], "milestone": {"title": milestone} if milestone else None,
               "commits": [{"committedDate": "2026-11-03T08:00:00Z"}], "comments": [], **kw}
        self.github._prs.append(row)
        (self.home / "inklyne/.claude/worktrees" / branch).mkdir(parents=True, exist_ok=True)
        return row

    def job_git(self, git):
        import guildery.service._work as W
        self.addCleanup(setattr, W, "Git", W.Git)
        W.Git = lambda cwd, **kw: git

    def sweep(self, again=False):
        if again:
            (self.home / "runtime/sweep.last").unlink()
        return self.job.sweep()


class Review(Case):
    def test_a_review_session_is_spawned_in_the_worktree_with_its_scope(self):
        self.pr(12, "7-fix-thing", "release/1.5.0")
        wt = self.home / "inklyne/.claude/worktrees/7-fix-thing"
        self.job_git(_FakeGit({}))
        self.assertEqual(self.job.review("12", ["--force"]), 0)
        [(argv, prompt)] = self.calls
        self.assertEqual(argv[1:], ["spawn", "review-12", "--item", "pr-12", "--release", "release/1.5.0", "--dept", "qa",
                                   "--item", "issue-7", "--cwd", str(wt), "--prompt-file", argv[argv.index("--prompt-file") + 1], "--force"])
        self.assertTrue(prompt.startswith("Review inklyne PR #12 (7-fix-thing)\n\nREVIEWER PROMPT\n\n## This run\n"))
        self.assertIn("- Release branch: release/1.5.0\n", prompt)
        self.assertNotIn("Stack floor", prompt)

    def test_a_stack_floor_is_marked_and_said_and_a_root_clears_the_mark(self):
        self.pr(11, "6-below", "release/1.5.0")
        self.pr(12, "7-fix-thing", "6-below")
        self.job_git(_FakeGit({}))
        self.assertEqual(self.job.review("12", []), 0)
        self.assertEqual((self.home / "runtime/review-floor/pr12").read_text(), "11\n")
        self.assertIn("- Stack floor: base 6-below is the head of open PR #11\n", self.calls[-1][1])
        self.github._prs[1]["baseRefName"] = "auto/2026-11-03"
        self.assertEqual(self.job.review("12", []), 0)
        self.assertFalse((self.home / "runtime/review-floor/pr12").exists())
        self.assertNotIn("Stack floor", self.calls[-1][1])

    def test_a_worktree_that_cannot_follow_origin_is_not_reviewed(self):
        self.pr(12, "7-fix-thing")
        for why, code in (("7-fix-thing: cannot fetch it from origin", 2), ("7-fix-thing: the worktree and origin/7-fix-thing have diverged", 5)):
            git = _FakeGit({})
            git.follow = lambda branch, why=why: why
            self.job_git(git)
            self.assertEqual(self.job.review("12", []), code)
            self.assertEqual(self.errs[-1], why + ": not reviewed")
        self.assertEqual(self.calls, [])

    def test_no_worktree_and_a_pr_gh_cannot_read(self):
        self.pr(12, "7-fix-thing")
        (self.home / "inklyne/.claude/worktrees/7-fix-thing").rmdir()
        self.assertEqual(self.job.review("12", []), 1)
        self.assertIn("no worktree for 7-fix-thing", self.errs[-1])
        self.assertEqual(self.job.review("99", []), 1)
        self.assertEqual(self.calls, [])



class _FakeGit:
    """A Git whose read answers from a table keyed by the subcommand; fetch always works."""

    def __init__(self, answers):
        self.answers = answers

    def read(self, *args, strip=True):
        line = " ".join(args)
        keys = [k for k in self.answers if line.startswith(k)]
        return self.answers[max(keys, key=len)] if keys else ""

    def fetch(self, *refspecs):
        return None

    def follow(self, branch):
        return ""


class Build(Case):
    def build(self, *argv):
        self.git_calls = []
        self.run_answers["git"] = (0, "")
        return self.job.build(list(argv))

    def test_the_arguments_and_the_release_are_checked_before_anything_runs(self):
        self.assertEqual(self.job.build(["7"]), 1)
        self.assertEqual(self.job.build(["7", "7-x", "dev", "--release", "release/1.5.0", "--routine", "r"]), 2)
        self.assertEqual(self.job.build(["7", "7-x", "dev", "--release", "auto/oops"]), 2)
        self.assertEqual(self.job.build(["--deps", "2026-13"]), 2)
        self.assertEqual(self.runs + self.calls, [])

    def test_delivery_mode_refuses_any_other_base(self):
        self.settings(CONF.replace('DELIVERY_BASE=""', 'DELIVERY_BASE="staging"'))
        self.assertEqual(self.job.build(["7", "7-x", "dev", "--release", "1.0.0"]), 2)
        self.assertIn("delivery mode (staging): refusing --release 1.0.0", self.errs[-1])
        self.assertEqual(self.runs, [])

    def test_a_build_cuts_the_branch_fetches_the_release_and_spawns_with_the_effort_of_the_label(self):
        self.github.rest["repos/o/inklyne/issues/7"] = {"labels": [{"name": "effort:large"}]}
        self.assertEqual(self.build("7", "7-x", "frontend-dev", "--budget", "10"), 0)
        git = [r[3:] for r in self.runs if r[0] == "git"]
        self.assertEqual(git, [["fetch", "-q", "origin", "main"], ["fetch", "-q", "origin", "release/1.5.0"],
                               ["worktree", "add", "-q", "-b", "7-x", str(self.home / "inklyne/.claude/worktrees/7-x"), "origin/release/1.5.0"]])
        spawn = self.calls[-1][0]
        self.assertEqual(spawn[1:6], ["spawn", "build-7", "--item", "issue-7", "--release"])
        self.assertEqual(spawn[-4:], ["--budget", "10", "--effort", "xhigh"])
        self.assertIn("effort xhigh (label effort:large, réglage high)", self.errs)
        prompt = self.calls[-1][1]
        self.assertTrue(prompt.startswith("Build inklyne #7 on 7-x (frontend-dev)\n\nBUILDER PROMPT\n\n## This run\n"))

    def test_the_effort_steps_are_bounded_and_an_explicit_one_wins(self):
        self.build("7", "7-x", "dev", "--effort", "low")
        self.assertEqual(self.calls[-1][0].count("--effort"), 1)
        self.github.rest["repos/o/inklyne/issues/8"] = {"labels": [{"name": "effort:small"}]}
        self.build("8", "8-x", "dev")
        self.assertEqual(self.calls[-1][0][-2:], ["--effort", "medium"])
        self.settings(CONF.replace('"high"', '"max"'))
        self.github.rest["repos/o/inklyne/issues/9"] = {"labels": [{"name": "effort:epic"}]}
        self.build("9", "9-x", "dev")
        self.assertEqual(self.calls[-1][0][-2:], ["--effort", "max"])

    def test_an_auto_branch_names_the_files_the_builder_may_touch(self):
        self.settings(CONF + 'AUTO_PATHS="frontend/tests/ backend/tests/"\n')
        (self.home / "operating").mkdir(exist_ok=True); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        (self.home / "core/etc/routines.json").write_text(json.dumps({"routines": [{"id": "r1", "paths": ["docs/", "auth/x.py"]}]}))
        self.assertEqual(self.build("7", "7-x", "dev", "--release", "auto/2026-11-03", "--routine", "r1"), 0)
        prompt = self.calls[-1][1]
        self.assertIn("the PR targets `auto/2026-11-03`, no milestone, label `auto`. Objective `r1` (core/etc/routines.json). "
                      "Touch only files under: frontend/tests/ backend/tests/ (AUTO_PATHS) and docs/ (the objective's file scope", prompt)
        self.assertEqual([c for c in self.calls if c[0][1] == "gate"], [])   # no grill for an auto branch
        self.assertEqual(self.job.build(["7", "7-y", "dev", "--release", "auto/2026-11-03", "--routine", "nope"]), 2)

    def test_deps_takes_the_dependabot_lots_or_says_there_is_none(self):
        self.assertEqual(self.build("--deps", "2026-11"), 3)
        self.assertIn("no open Dependabot frontend/backend PR onto main", self.errs[-1])
        self.pr(60, "dependabot/npm_and_yarn/frontend/x-1", "main", author={"login": "app/dependabot"}, url="u60", title="Bump x")
        self.assertEqual(self.build("--deps", "2026-11", "--force"), 0)
        spawn, prompt = self.calls[-1]
        self.assertEqual((spawn[1:3], spawn[-1]), (["spawn", "deps-2026-11"], "--force"))
        self.assertIn("- #60 `dependabot/npm_and_yarn/frontend/x-1`: Bump x (u60)\n", prompt)
        self.assertIn("gh pr create -R o/inklyne --draft --base main --head deps/2026-11 --label deps", prompt)


if __name__ == "__main__":
    unittest.main()
