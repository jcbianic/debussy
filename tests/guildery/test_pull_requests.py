"""PullRequests: the size box, the merges into a lot or a release, the verification queue and the targeted runs.

Service tier: FakeGithub, a scripted git, a throwaway home; no process, no network, no real clock."""
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.git import GitError
from guildery.repository.github_fake import FakeGithub
from guildery.repository.state_store import StateStore
from guildery.service.pull_requests import Config, PullRequests

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
SHA = "0123456789abcdef0123456789abcdef01234567"


def config(home: Path, **kw) -> Config:
    base = Config(
        home=home, state=home, inklyne=home / "inklyne", repo="o/inklyne", release_branch="release/1.3.14",
        runtime=home / "runtime", logs=home / "runtime/logs", inbox=home / "bridge/inbox", outbox=home / "bridge/outbox",
        auto_paths=("frontend/tests/", "backend/tests/"), max_app_loc=200, max_total_loc=400, max_files=15,
        catalogue=home / "operating/routines.json", routine_runs=home / "memory/log/routines.jsonl")
    from dataclasses import replace
    return replace(base, **kw)


class FakeGit:
    """A `Git` that answers `read` from a table keyed by the subcommand and its first words."""

    def __init__(self, answers: dict[tuple, str] | None = None):
        self.answers, self.calls = answers or {}, []

    def read(self, *args, strip=True):
        self.calls.append(("read", *args))
        for n in range(len(args), 0, -1):
            if args[:n] in self.answers:
                out = self.answers[args[:n]]
                if isinstance(out, Exception):
                    raise out
                return out.strip() if strip else out
        return ""

    def fetch(self, *refspecs):
        self.calls.append(("fetch", *refspecs))


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.git = FakeGit()
        self.gh = FakeGithub("o/inklyne")

    def service(self, **kw) -> PullRequests:
        cfg = kw.pop("config", None) or config(self.home)
        return PullRequests(cfg, github=self.gh, git=lambda cwd: self.git, store=StateStore(self.home, clock=lambda: NOW),
                            clock=lambda: NOW, **kw)

    def events(self) -> list[dict]:
        import json
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl")) for line in f.read_text().splitlines()]


def classify(path: str) -> str:
    return {"backend/app": "backend_app", "backend/tests": "backend_test", "docs/": "docs", "yarn.lock": "lockfiles"}.get(
        next((p for p in ("backend/app", "backend/tests", "docs/", "yarn.lock") if path.startswith(p)), ""), "tooling")


def comments_of_py(path: str):
    return lambda text: (0, {i for i, line in enumerate(text.splitlines(), 1) if line.lstrip().startswith("#")})


class Size(Case):
    TOOLS = (classify, comments_of_py)

    def diff(self, numstat: str, hunks: dict[str, str] | None = None, shows: dict | None = None):
        self.git.answers = {
            ("merge-base",): "base0", ("diff", "--numstat"): numstat,
            **{("diff", "-U0", "--no-renames", "base0", SHA, "--", p): h for p, h in (hunks or {}).items()},
            **{("show", f"{rev}:{p}"): text for (rev, p), text in (shows or {}).items()}}

    def test_only_code_lines_of_app_files_count_towards_the_app(self):
        self.diff("3\t1\tbackend/app/x.py\n10\t0\tbackend/tests/test_x.py\n2\t2\tdocs/a.md\n9\t9\tyarn.lock\n-\t-\tbackend/app/logo.png",
                  hunks={"backend/app/x.py": "@@ -1 +1,3 @@\n"},
                  shows={(SHA, "backend/app/x.py"): "code\n# a comment\n\n", ("base0", "backend/app/x.py"): "old\n"})
        self.gh = FakeGithub("o/inklyne", prs=[{"number": 7, "baseRefName": "release/1.3.14", "headRefOid": SHA, "body": "TL;DR it.\n\nMore."}])
        report = self.service(loc_tools=self.TOOLS).size(7)
        m = report.measured
        self.assertEqual(m["app"], [1, 1])                  # 3 added lines: one code, a comment, a blank
        self.assertEqual(m["rows"]["app_other"], [2, 0])
        self.assertEqual(m["rows"]["tests"], [10, 0])
        self.assertEqual((m["total"], m["files"]), ([15, 3], 4))   # lockfiles out of the count; the binary is counted, not measured
        self.assertIn("> [!NOTE]", report.box)
        self.assertIn("App code: +1 / −1 lines", report.box)
        self.assertIn(("fetch", "release/1.3.14", "pull/7/head"), self.git.calls)

    def test_a_box_over_the_caps_warns_and_names_them(self):
        self.diff("500\t0\tdocs/big.md")
        self.gh = FakeGithub("o/inklyne", prs=[{"number": 7, "baseRefName": "main", "headRefOid": SHA, "body": ""}])
        box = self.service(loc_tools=self.TOOLS).size(7).box
        self.assertIn("> [!WARNING]", box)
        self.assertIn("total +500 > 400", box)

    def test_update_puts_the_box_under_the_tldr_once(self):
        self.diff("1\t0\tdocs/a.md")
        self.gh = FakeGithub("o/inklyne", prs=[{"number": 7, "baseRefName": "main", "headRefOid": SHA, "body": "intro\n\nTL;DR : it works.\n\nDetails."}])
        svc = self.service(loc_tools=self.TOOLS)
        first = svc.size(7, update=True)
        self.assertTrue(first.updated)
        body = self.gh.bodies[7]
        self.assertTrue(body.startswith("TL;DR : it works.\n\n<!-- guildery:size -->"))
        self.assertEqual(body.count("<!-- guildery:size -->"), 1)
        again = svc.size(7, update=True)    # the body already says it: no write
        self.assertFalse(again.updated)
        self.assertEqual(len(self.gh.bodies), 1)

    def test_without_a_tldr_the_box_comes_first(self):
        self.diff("1\t0\tdocs/a.md")
        self.gh = FakeGithub("o/inklyne", prs=[{"number": 7, "baseRefName": "main", "headRefOid": SHA, "body": "plain"}])
        self.service(loc_tools=self.TOOLS).size(7, update=True)
        self.assertTrue(self.gh.bodies[7].startswith("<!-- guildery:size -->"))
        self.assertTrue(self.gh.bodies[7].endswith("\n\nplain"))

    def test_local_measures_head_against_the_merge_base_of_origins_base(self):
        self.git.answers = {("merge-base",): "mb", ("diff", "--numstat"): "4\t0\tdocs/a.md"}
        report = self.service(loc_tools=self.TOOLS).size(None, base="release/9.9.9")
        self.assertEqual(report.measured["total"], [4, 0])
        self.assertIn(("fetch", "release/9.9.9"), self.git.calls)
        self.assertIn(("read", "merge-base", "origin/release/9.9.9", "HEAD"), self.git.calls)
        self.service(loc_tools=self.TOOLS).size(None)
        self.assertIn(("fetch", "release/1.3.14"), self.git.calls)    # RELEASE_BRANCH by default

    def test_a_git_failure_comes_out_as_a_git_error(self):
        self.git.answers = {("merge-base",): GitError("git merge-base: no merge base")}
        with self.assertRaises(GitError):
            self.service(loc_tools=self.TOOLS).size(None)


class Merge(Case):
    """merge: the PR is read from FakeGithub, the queue's answer from runtime/verify/results, his verdicts from the inbox."""

    def setUp(self):
        super().setUp()
        self.row = {"number": 9, "state": "OPEN", "isDraft": False, "mergeable": "MERGEABLE", "baseRefName": "release/1.3.14",
                    "headRefName": "b", "headRefOid": SHA, "changedFiles": 1, "commits": [{"committedDate": "2026-11-03T10:00:00Z"}],
                    "comments": [{"createdAt": "2026-11-03T11:00:00Z", "body": "## Guildery review\nVerdict: ready for Director\n0 blockers"}],
                    "body": "", "mergeCommit": {"oid": "9" * 40}}
        self.gh = FakeGithub("o/inklyne", prs=[self.row], rest={"repos/o/inklyne/pulls/9/files": [{"filename": "backend/tests/a.py", "additions": 2}]})
        (self.home / "runtime/verify/results").mkdir(parents=True)
        (self.home / "runtime/verify/results" / f"1-pr9-{SHA[:8]}.json").write_text(
            '{"pr": 9, "sha": "%s", "mode": "fast", "status": "green"}' % SHA)
        inbox = self.home / "bridge/inbox"
        inbox.mkdir(parents=True)
        (inbox / "a.md").write_text("---\nat: 2026-11-03T12:00:00Z\npr: 9\nverdict: approve\n---\nok\n")

    def test_release_merges_the_checked_head_and_says_so_in_its_log_and_events(self):
        r = self.service().merge(9, into="release")
        self.assertEqual((r.status, r.sha, r.head), ("merged", "9" * 40, SHA))
        self.assertEqual(self.gh.merged, [(9, SHA)])
        self.assertEqual([e["kind"] for e in self.events()], ["release.merge.ok"])
        self.assertIn("merged #9 → release/1.3.14 (99999999, head 01234567)", (self.home / "runtime/logs/release-merge.log").read_text())

    def test_release_check_writes_nothing_and_a_refusal_lists_every_reason(self):
        self.row.update(isDraft=True, baseRefName="main")
        r = self.service().merge(9, into="release", check=True)
        self.assertEqual(r.status, "refused")
        self.assertEqual(len(r.reasons), 2)
        self.assertEqual((self.gh.merged, self.events()), ([], []))
        self.assertFalse((self.home / "runtime/logs").exists())

    def test_release_stops_on_the_directors_later_hold(self):
        (self.home / "bridge/inbox/b.md").write_text("---\nat: 2026-11-03T13:00:00Z\npr: 9\nverdict: hold\n---\n")
        r = self.service().merge(9, into="release", check=True)
        self.assertTrue(any("his hold" in why for why in r.reasons), r.reasons)

    def test_a_failed_read_or_merge_is_an_error_not_a_refusal(self):
        r = self.service().merge(77, into="release")
        self.assertEqual(r.status, "error")
        self.assertIn("no pull request found", r.error)
        self.assertEqual([e["reasons"][0][:6] for e in self.events()], ["error:"])

    def test_auto_merges_into_a_lot_when_the_rules_hold(self):
        self.row["baseRefName"] = "auto/2026-11-03"
        r = self.service().merge(9, into="auto")
        self.assertEqual((r.status, r.sha), ("merged", SHA))
        self.assertIn("merged #9 → auto/2026-11-03 (01234567)", (self.home / "runtime/logs/auto-merge.log").read_text())
        self.assertEqual(self.events(), [])       # the auto lot has no event, only its log

    def test_auto_refuses_a_release_base_and_a_path_outside_the_scope(self):
        self.gh.rest["repos/o/inklyne/pulls/9/files"] = [{"filename": "backend/app/core.py", "additions": 2}]
        r = self.service().merge(9, into="auto", check=True)
        self.assertEqual(r.status, "refused")
        self.assertTrue(any("is not auto/<YYYY-MM-DD>" in why for why in r.reasons))
        self.assertTrue(any("outside AUTO_PATHS" in why for why in r.reasons))

    def test_an_unknown_target_is_a_programming_error(self):
        with self.assertRaises(ValueError):
            self.service().merge(9, into="main")


if __name__ == "__main__":
    unittest.main()
