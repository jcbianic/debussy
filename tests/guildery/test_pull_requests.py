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


if __name__ == "__main__":
    unittest.main()
