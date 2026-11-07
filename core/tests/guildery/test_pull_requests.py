"""PullRequests: the size box, the merges into a lot or a release, the verification queue and the targeted runs.

Service tier: FakeGithub, a scripted git, a throwaway home; no process, no network, no real clock."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.git import GitError
from guildery.repository.github_fake import FakeGithub
from guildery.repository.state_store import StateStore
from guildery.service._pr_config import Config, Refused, Tuning
from guildery.service.pull_requests import PullRequests
from guildery.service.verification import Verification, Verifier

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
SHA = "0123456789abcdef0123456789abcdef01234567"


def config(home: Path, **kw) -> Config:
    base = Config(
        home=home, state=home, inklyne=home / "inklyne", repo="o/inklyne", release_branch="release/1.3.14",
        runtime=home / "runtime", logs=home / "runtime/logs", inbox=home / "bridge/inbox", outbox=home / "bridge/outbox",
        auto_paths=("frontend/tests/", "backend/tests/"), max_app_loc=200, max_total_loc=400, max_files=15,
        catalogue=home / "core/etc/routines.json", routine_runs=home / "memory/log/routines.jsonl")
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

    Service = PullRequests

    def service(self, **kw):
        cfg = kw.pop("config", None) or config(self.home)
        return self.Service(cfg, github=self.gh, git=lambda cwd: self.git, store=StateStore(self.home, clock=lambda: NOW),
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


class Prep(Case):
    """verify("prep", worktree): bin/ci-prep's steps, the commands run through an injected shell."""

    Service = Verifier

    def setUp(self):
        super().setUp()
        self.wt = self.home / "wt"
        (self.wt / "frontend").mkdir(parents=True)
        (self.wt / "frontend/package.json").write_text("{}")
        (self.wt / "scripts").mkdir()
        (self.wt / "scripts/ci.sh").write_text("")
        self.chromium = self.home / "chromium"
        self.chromium.write_text("")
        self.env = {"PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH": str(self.chromium), "YARN_CACHE_FOLDER": "/cache/yarn"}
        self.cmds: list[list[str]] = []
        self.answers: list[tuple[int, str]] = []   # what the next commands answer; (0, "") when empty
        self.said: list[tuple[str, str]] = []

    def shell(self, cmd, cwd, env, timeout):
        self.cmds.append(cmd)
        return self.answers.pop(0) if self.answers else (0, "")

    def prep(self, **kw):
        cfg = config(self.home, tuning=Tuning(min_free_gib=0))
        svc = Verifier(cfg, github=self.gh, git=lambda cwd: self.git, store=StateStore(self.home), environ=self.env,
                           shell=self.shell, say=lambda tag, text: self.said.append((tag, text)), **kw)
        return svc.verify("prep", str(self.wt))

    def test_every_step_ok_is_exit_0_and_the_summary(self):
        r = self.prep()
        self.assertEqual(r.answers[0], {"prep": {"disque": "ok", "yarn": "ok", "postgres": "ok", "playwright": "ok", "port 3100": "ok"},
                                        "failed": None, "detail": None})
        self.assertEqual(r.exit_code, 0)
        self.assertEqual(self.cmds[0], ["yarn", "install", "--frozen-lockfile", "--ignore-engines", "--mutex", "file:/cache/yarn/.mutex"])
        self.assertIn(("ci-prep", "yarn : ok"), self.said)

    def test_a_corrupt_archive_of_the_cache_is_cleaned_and_retried_once(self):
        self.answers = [(1, "error https://registry.yarnpkg.com/@shikijs/themes/-/themes-4.4.3.tgz: Extracting tar content of undefined failed, the file appears to be corrupt\n"),
                        (0, ""), (0, "")]
        r = self.prep()
        self.assertEqual(r.answers[0]["prep"]["yarn"], "réparé")
        self.assertEqual(self.cmds[1][:5], ["yarn", "cache", "clean", "@shikijs/themes", "--mutex"])
        self.assertEqual(self.cmds[2][:2], ["yarn", "install"])

    def test_the_first_failing_step_stops_the_rest(self):
        self.answers = [(0, ""), (3, "x\nno database\n")]
        r = self.prep()
        self.assertEqual((r.answers[0]["failed"], r.exit_code), ("postgres", 1))
        self.assertEqual(r.answers[0]["detail"], "scripts/ensure-db.sh exited 3: no database")
        self.assertNotIn("playwright", r.answers[0]["prep"])
        self.assertEqual(r.answers[0]["prep"]["postgres"], "échec")

    def test_a_yarn_failure_without_a_corrupt_archive_is_not_retried(self):
        self.answers = [(1, "error something else\n")]
        r = self.prep()
        self.assertEqual((r.answers[0]["failed"], len(self.cmds)), ("yarn", 1))

    def test_a_command_that_runs_too_long_fails_its_step(self):
        def slow(cmd, cwd, env, timeout):
            raise TimeoutError
        self.shell = slow
        r = self.prep()
        self.assertIn("still running after 1800 s", r.answers[0]["detail"])

    def test_a_low_disk_stops_before_any_command(self):
        cfg = config(self.home, tuning=Tuning(min_free_gib=10 ** 9))
        svc = Verifier(cfg, github=self.gh, git=lambda cwd: self.git, store=StateStore(self.home), environ={}, shell=self.shell)
        r = svc.verify("prep", str(self.wt))
        self.assertEqual(r.answers[0]["failed"], "disque")
        self.assertIn("la purge reste ta décision", r.answers[0]["detail"])
        self.assertEqual(self.cmds, [])

    def test_a_folder_that_is_no_worktree_is_refused(self):
        with self.assertRaises(Refused):
            self.service().verify("prep", str(self.home))


class Verify(Case):
    """verify / status: the requests of the single-slot queue, the ledger answer, the refusals; no worker runs."""

    Service = Verifier

    def setUp(self):
        super().setUp()
        self.wt = self.home / "inklyne/.claude/worktrees/feat-x"
        self.wt.mkdir(parents=True)
        self.gh = FakeGithub("o/inklyne", prs=[{"number": 5, "headRefName": "feat-x", "baseRefName": "release/1.3.14", "headRefOid": SHA}])
        self.git = FakeGit({("rev-parse", "HEAD"): SHA})
        self.shell_says = (1, "no ci-status target")   # `make ci-status`: not green
        self.kicks, self.said, self.slept = [], [], []

    def service(self, **kw):
        kw.setdefault("sleep", lambda s: self.slept.append(s))
        return super().service(shell=lambda cmd, cwd, env, timeout: self.shell_says, kick=lambda: self.kicks.append(1),
                               say=lambda tag, text: self.said.append((tag, text)), **kw)

    def queued(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted((self.home / "runtime/verify/queue").glob("*.json"))]

    def test_a_request_is_queued_and_the_worker_kicked(self):
        v = self.service().verify("request", "5")
        self.assertEqual((v.queued["status"], v.queued["depth"], v.queued["sha"], v.answers), ("queued", 1, SHA, ()))
        [req] = self.queued()
        self.assertEqual((req["pr"], req["branch"], req["mode"], req["worktree"]), (5, "feat-x", "fast", str(self.wt)))
        self.assertEqual((v.exit_code, len(self.kicks)), (0, 1))

    def test_the_same_commit_asked_twice_is_one_run(self):
        svc = self.service()
        first, second = svc.verify("request", "5"), svc.verify("request", "5")
        self.assertEqual(first.queued["id"], second.queued["id"])
        self.assertEqual(len(self.queued()), 1)
        self.assertTrue(any("already queued" in text for tag, text in self.said))

    def test_a_commit_green_in_the_ledger_is_answered_without_a_run(self):
        self.shell_says = (0, "green on abc")
        v = self.service().verify("request", "5")
        [res] = v.answers
        self.assertEqual((res["status"], res["source"], res["ledger_note"], v.exit_code), ("green", "ledger", "green on abc", 0))
        self.assertEqual((self.queued(), self.kicks), ([], []))
        self.assertTrue((self.home / "runtime/verify/results" / f"{res['id']}.json").exists())

    def test_a_series_is_n_runs_in_a_row_never_answered_from_the_ledger(self):
        self.shell_says = (0, "green")
        v = self.service().verify("request", "5", repeat=3)
        self.assertEqual((v.queued["repeat"], len(v.queued["ids"])), (3, 3))
        reqs = self.queued()
        self.assertEqual([r["repeat"]["run"] for r in reqs], [1, 2, 3])
        self.assertEqual({r["repeat"]["series"] for r in reqs}, {v.queued["ids"][0]})

    def test_waiting_polls_until_the_worker_answers(self):
        results = self.home / "runtime/verify/results"

        def late(s):    # the worker answers on the third poll
            self.slept.append(s)
            if len(self.slept) == 3:
                rid = self.queued()[0]["id"]
                (results / f"{rid}.json").write_text(json.dumps({"id": rid, "status": "red", "pr": 5}))
        v = self.service(sleep=late).verify("request", "5", wait=True)
        self.assertEqual((v.answers[0]["status"], v.exit_code, len(self.slept)), ("red", 1, 3))

    def test_what_stops_a_request_at_once_is_refused_and_said(self):
        (self.wt / "x").write_text("")
        self.git.answers[("status",)] = " M x"
        cases = {"dirty": (lambda: self.service().verify("request", "5"), "is dirty"),
                 "mode": (lambda: self.service().verify("request", "5", mode="full"), "mode full is refused"),
                 "no pr": (lambda: self.service().verify("request", "99"), "cannot resolve PR #99"),
                 "no wt": (lambda: self.service(config=config(self.home, inklyne=self.home / "elsewhere")).verify("request", "5"), "no worktree for feat-x")}
        for what, (ask, words) in cases.items():
            with self.subTest(what), self.assertRaises(Refused) as cm:
                ask()
            self.assertIn(words, cm.exception.reason)
            self.assertIn(("refused", cm.exception.reason), self.said)
        self.assertEqual(self.queued(), [])

    def test_a_release_deps_or_auto_lot_needs_a_well_formed_name_and_no_open_pr(self):
        for kind, key, words in (("release", "1.3", "a release is x.y.z"), ("deps", "2026-13", "a deps lot is YYYY-MM"),
                                 ("auto", "2026-11", "an auto lot is YYYY-MM-DD"),
                                 ("release", "1.3.14", "PR open onto release/1.3.14: #5")):
            with self.subTest(kind=kind, key=key), self.assertRaises(Refused) as cm:
                self.service().verify(kind, key)
            self.assertIn(words, cm.exception.reason)
        with self.assertRaises(ValueError):
            self.service().verify("nonsense", "x")

    def test_status_counts_the_queue_and_says_when_it_is_stopped(self):
        svc = self.service()
        svc.verify("request", "5")
        s = svc.status()
        self.assertEqual((s["depth"], s["off"], len(s["queued"])), (1, False, 1))
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        (self.home / "operating/NO_VERIFY").write_text("")
        self.assertTrue(svc.status()["off"])

    def test_the_exit_code_of_an_answer(self):
        def ans(*statuses, **kw):
            return Verification("request", kw.get("queued"), tuple({"status": s} for s in statuses))
        self.assertEqual([ans(s).exit_code for s in ("green", "red", "stale", "error", "refused")], [0, 1, 3, 3, 3])
        series = {"repeat": 2}
        self.assertEqual([ans(*s, queued=series).exit_code for s in (("green", "green"), ("green", "red"), ("green", "stale"))], [0, 1, 3])
        self.assertEqual(Verification("prep", answers=({"failed": "yarn"},)).exit_code, 1)


if __name__ == "__main__":
    unittest.main()
