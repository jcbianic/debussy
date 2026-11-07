"""Land: the landing door at the service tier, one test per exit code (0 to 5). Real git in a throwaway repository (a copy of
one committed template), a stub bin/test, a fake service manager, no process of ours, no wait, no live home."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT))

from guildery.api.cli import land as cli  # noqa: E402
from guildery.repository.checkout import Checkout  # noqa: E402
from guildery.service.land import Land  # noqa: E402
from tests import gitfix  # noqa: E402

GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "gc.auto",
           "GIT_CONFIG_VALUE_0": "0", "GIT_CONFIG_KEY_1": "maintenance.auto", "GIT_CONFIG_VALUE_1": "false"}
STUB_TEST = """#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")/.."
[ ! -e tests/fail ] || { echo "FAIL: test_fail (tests.fail)"; exit 1; }
if [ "${1:-}" = --fast ]; then echo "bin/test: fast run, 1 of 3 units"; echo "Suite $(grep -c . tests/cases) tests"; exit 0; fi
echo "Ran $(grep -c . tests/cases) tests in 0.001s"
"""
FILES = {"bin/test": STUB_TEST, "tests/test_a.py": "A = 1\n", "tests/cases": "one\ntwo\nthree\n", "lib.txt": "base\nmiddle\nend\n",
         "other.txt": "other\n", ".gitignore": "runtime/\nmemory/\n.worktrees/\n"}


def _build(d: Path) -> None:
    for rel, text in FILES.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    (d / "bin/test").chmod(0o755)
    for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(d), *cmd], check=True, capture_output=True)


class FakeServices:
    """The host's units: `down` never run, `broken` crash when restarted."""

    def __init__(self, down=(), broken=()):
        self.down, self.broken, self.restarted, self.crashed = set(down), set(broken), [], set()

    def is_active(self, unit):
        return unit not in self.down and unit not in self.crashed

    def restart(self, unit):
        self.restarted.append(unit)
        if unit in self.broken:
            self.crashed.add(unit)


class LandCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(os.environ, GIT_ENV):
            cls.template = gitfix.template("land-service", _build)

    def setUp(self):
        patcher = mock.patch.dict(os.environ, GIT_ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-land-svc-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = gitfix.clone_tree(self.template, self.tmp / "home")
        gh = gitfix.origin(self.home, self.tmp)   # a bare origin and a gh shim: a landing goes through a PR
        os.environ["PATH"] = f"{gh}{os.pathsep}{os.environ['PATH']}"   # restored by the patcher's stop
        self.services = FakeServices()
        self.spawned, self.out, self.err = [], io.StringIO(), io.StringIO()
        self.env = {"LAND_SETTLE_S": "0", "LAND_LOCK_WAIT_S": "0", "LAND_FULL_SUITE": "1",
                    "LAND_FULL_BATCH": "1"}   # a whole suite per landing; Batched sets its own

    def land_obj(self, **kw):
        return Land(self.home, services=lambda: self.services, sleep=lambda s: None, env=kw.pop("env", self.env),
                    spawn=lambda slug, sha: self.spawned.append((slug, sha)), out=self.out, err=self.err, **kw)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-C", str(cwd or self.home), *args], check=True, capture_output=True, text=True).stdout.strip()

    def branch(self, slug, changes):
        wt = self.tmp / slug
        self.git("worktree", "add", "-q", str(wt), "-b", slug, "main")
        self.commit(wt, changes)
        return wt

    def commit(self, wt, changes, msg="change"):
        for rel, text in changes.items():
            if text is None:
                self.git("rm", "-q", rel, cwd=wt)
            else:
                (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                (wt / rel).write_text(text)
                self.git("add", rel, cwd=wt)
        self.git("commit", "-qm", msg, cwd=wt)

    def events(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(line) for line in f.read_text().splitlines()]
        return out

    def refusal(self):
        last = self.events()[-1]
        self.assertEqual(last["kind"], "land.refused")
        return last


class ExitCodes(LandCase):
    def test_0_landed_the_worktree_and_branch_go_and_the_event_says_what_landed(self):
        wt = self.branch("ok", {"lib.txt": "changed\n", "data.json": '{"a": 1}\n', "run.sh": "#!/bin/bash\ntrue\n"})
        self.assertEqual(self.land_obj().land("ok"), 0, self.err.getvalue())
        self.assertEqual((self.home / "lib.txt").read_text(), "changed\n")
        self.assertFalse(wt.exists())
        self.assertEqual(self.git("branch", "--list", "ok"), "")
        ev = self.events()[-1]
        self.assertEqual((ev["kind"], ev["slug"], ev["landed"]), ("land.ok", "ok", True))
        self.assertEqual(len(ev["commits"]), 1)
        self.assertEqual(sorted(ev["files"]), ["data.json", "lib.txt", "run.sh"])
        self.assertIn("jq empty data.json", ev["checks"])
        self.assertIn("bash -n run.sh", ev["checks"])
        self.assertTrue(any(c.startswith("tests: 3 (") and c.endswith(", fast)") for c in ev["checks"]), ev["checks"])
        self.assertEqual(self.services.restarted, [])
        self.assertEqual(self.spawned, [("ok", self.git("rev-parse", "main"))])   # the fast run: the whole suite follows
        self.assertIn("land ok: landed", self.out.getvalue())
        self.assertEqual(self.git("log", "-1", "--format=%s"), "change")

    def test_0_the_landing_goes_through_a_pull_request_on_origin(self):
        self.branch("pr", {"lib.txt": "changed\n"})
        self.assertEqual(self.land_obj().land("pr"), 0, self.err.getvalue())
        self.assertEqual(self.git("rev-parse", "origin/main"), self.git("rev-parse", "main"))
        self.assertEqual(self.git("-C", str(self.tmp / "origin.git"), "branch", "--list", "land/*"), "")
        calls = (self.tmp / "gh.log").read_text().splitlines()
        self.assertEqual([c.split()[0:2] for c in calls if c.startswith("pr merge") or "/pulls" in c], [["api", "-X"], ["pr", "merge"]])
        self.assertEqual(self.events()[-1]["commits"], [self.git("rev-parse", "--short", "main")])   # GitHub's squash, not the pushed one

    def test_0_a_three_commit_branch_lands_as_one_commit(self):
        wt = self.tmp / "tri"
        self.git("worktree", "add", "-q", str(wt), "-b", "tri", "main")
        self.commit(wt, {"lib.txt": "s1\nmiddle\nend\n"}, "s1")
        self.commit(wt, {"other.txt": "s2\n"}, "s2")
        self.commit(wt, {"data.json": "{}\n"}, "s3")
        old, tree = self.git("rev-parse", "main"), self.git("rev-parse", "tri^{tree}")
        self.assertEqual(self.land_obj().land("tri"), 0, self.err.getvalue())
        self.assertEqual(self.git("rev-list", "--count", f"{old}..main"), "1")
        self.assertEqual(self.git("rev-parse", "main^"), old)
        self.assertEqual(self.git("rev-parse", "main^{tree}"), tree)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "s1 (+2 commits)")
        body = self.git("log", "-1", "--format=%b").splitlines()
        self.assertEqual([x for x in body if x], ["s1", "s2", "s3"])
        self.assertEqual(self.events()[-1]["commits"], [self.git("rev-parse", "--short", "main")])
        self.assertEqual(self.git("branch", "--list", "tri"), "")
        self.assertFalse(wt.exists())
        self.assertNotIn("cleanup left", self.err.getvalue())
        # The progress line counts the branch's commits, not the one squash commit it makes.
        self.assertIn("land tri: rebased on main, 3 commit(s) squashed into one, 3 file(s)", self.out.getvalue())

    def test_a_staged_change_in_the_homes_index_survives_and_stays_out_of_the_commit(self):
        self.branch("st", {"lib.txt": "changed\nmiddle\nend\n"})
        (self.home / "other.txt").write_text("staged by the Director\n")
        self.git("add", "other.txt")
        self.assertEqual(self.land_obj().land("st"), 0, self.err.getvalue())
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "other.txt")
        self.assertEqual(self.git("show", "--name-only", "--format=", "main"), "lib.txt")

    def test_1_refused_before_anything(self):
        self.assertEqual(self.land_obj().land("nobranch"), 1)
        self.assertEqual(self.refusal()["reason"], "usage")
        self.assertEqual(self.land_obj().land("main"), 1)
        wt = self.branch("dirty", {"lib.txt": "x\n"})
        (wt / "scratch.txt").write_text("uncommitted\n")
        main = self.git("rev-parse", "main")
        self.assertEqual(self.land_obj().land("dirty"), 1)
        self.assertEqual(self.refusal()["reason"], "worktree")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertTrue(wt.exists())

    def test_1_the_home_must_be_on_a_clean_main(self):
        self.branch("a", {"lib.txt": "x\n"})
        self.git("checkout", "-q", "-b", "elsewhere")
        self.assertEqual(self.land_obj().land("a"), 1)
        self.assertEqual(self.refusal()["reason"], "home")
        self.git("checkout", "-q", "main")
        self.assertEqual(self.land_obj().land("a"), 0, self.err.getvalue())

    def test_1_a_branch_whose_net_change_is_nothing_is_refused(self):
        wt = self.branch("net0", {"lib.txt": "changed\nmiddle\nend\n"})
        self.git("revert", "--no-edit", "HEAD", cwd=wt)
        main = self.git("rev-parse", "main")
        self.assertEqual(self.land_obj().land("net0"), 1)
        self.assertEqual(self.refusal()["reason"], "nothing")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertTrue(wt.exists())
        self.assertNotEqual(self.git("branch", "--list", "net0"), "")

    def test_0_origin_moved_meanwhile_lands_anyway_when_github_sees_no_conflict(self):
        wt = self.branch("mv", {"lib.txt": "changed\nmiddle\nend\n"})
        test, first = self, True

        def moving():
            nonlocal first
            if first:
                first = False
                (test.home / "other.txt").write_text("main moved\n")
                test.git("commit", "-qam", "main moves")
                test.git("push", "-q", "origin", "main")
            return FakeServices()
        land = Land(self.home, services=moving, sleep=lambda s: None, env=self.env, spawn=lambda slug, sha: None,
                    out=self.out, err=self.err)
        self.assertEqual(land.land("mv"), 0, self.err.getvalue())
        self.assertEqual((self.home / "other.txt").read_text(), "main moved\n")
        self.assertEqual((self.home / "lib.txt").read_text(), "changed\nmiddle\nend\n")
        self.assertEqual(self.git("rev-parse", "origin/main"), self.git("rev-parse", "main"))
        self.assertFalse(wt.exists())

    def other_pushes(self, rel, text):
        """Another instance of the Guildery pushes a commit to origin's main."""
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.tmp / "origin.git"), str(other)], check=True, capture_output=True)
        (other / rel).write_text(text)
        self.git("add", rel, cwd=other)
        self.git("commit", "-qm", "another instance", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)

    def test_0_what_another_instance_pushed_is_pulled_first_and_the_branch_rebases_on_it(self):
        self.branch("ff", {"lib.txt": "changed\nmiddle\nend\n"})
        self.other_pushes("other.txt", "from afar\n")
        self.assertEqual(self.land_obj().land("ff"), 0, self.err.getvalue())
        self.assertEqual((self.home / "other.txt").read_text(), "from afar\n")
        self.assertEqual((self.home / "lib.txt").read_text(), "changed\nmiddle\nend\n")
        self.assertEqual(self.git("rev-parse", "origin/main"), self.git("rev-parse", "main"))

    def refused_by_github(self, slug, switch):
        wt = self.branch(slug, {"lib.txt": "changed\nmiddle\nend\n"})
        (self.tmp / "ghbin" / switch).write_text("")
        main, pushed = self.git("rev-parse", "main"), self.git("rev-parse", "origin/main")
        self.assertEqual(self.land_obj().land(slug), 1)
        self.assertEqual(self.refusal()["reason"], "github")
        self.assertEqual((self.git("rev-parse", "main"), self.git("rev-parse", "origin/main")), (main, pushed))
        self.assertEqual(self.git("rev-parse", "main", cwd=self.tmp / "origin.git"), pushed)
        self.assertTrue(wt.is_dir())
        self.assertEqual(self.git("branch", "--list", slug), f"+ {slug}")

    def test_1_github_unreachable_is_refused_with_no_local_fallback(self):
        self.refused_by_github("off", "gh-offline")

    def test_1_a_merge_github_refuses_closes_the_pr_and_is_refused(self):
        self.refused_by_github("conf", "gh-conflict")
        calls = (self.tmp / "gh.log").read_text().splitlines()
        self.assertTrue(any("pulls/1" in c and "PATCH" in c and "closed" in c for c in calls), calls)
        self.assertEqual(self.git("-C", str(self.tmp / "origin.git"), "branch", "--list", "land/*"), "")

    def test_1_no_origin_is_refused_and_nothing_merged(self):
        wt = self.branch("noorigin", {"lib.txt": "changed\nmiddle\nend\n"})
        self.git("remote", "remove", "origin")
        main = self.git("rev-parse", "main")
        self.assertEqual(self.land_obj().land("noorigin"), 1)
        self.assertEqual(self.refusal()["reason"], "origin")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertTrue(wt.is_dir())

    def test_1_a_main_ahead_of_origin_is_refused_and_nothing_is_pushed(self):
        self.branch("ahead", {"lib.txt": "changed\nmiddle\nend\n"})
        (self.home / "other.txt").write_text("local only\n")
        self.git("add", "other.txt")
        self.git("commit", "-qm", "local lead")
        main, pushed = self.git("rev-parse", "main"), self.git("rev-parse", "origin/main")
        self.assertEqual(self.land_obj().land("ahead"), 1)
        self.assertEqual(self.refusal()["reason"], "origin")
        self.assertIn("bin/sync", self.err.getvalue())
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertEqual(self.git("rev-parse", "main", cwd=self.tmp / "origin.git"), pushed)
        self.assertFalse((self.tmp / "gh.log").exists())

    def test_1_a_main_diverged_from_origin_is_refused(self):
        self.branch("div", {"lib.txt": "changed\nmiddle\nend\n"})
        (self.home / "other.txt").write_text("local only\n")
        self.git("add", "other.txt")
        self.git("commit", "-qm", "local lead")
        self.other_pushes("far.txt", "from afar\n")
        self.assertEqual(self.land_obj().land("div"), 1)
        self.assertEqual(self.refusal()["reason"], "origin")

    def test_4_the_homes_work_clashing_with_what_origin_brought_stops_the_landing(self):
        self.branch("clash", {"lib.txt": "branch\nmiddle\nend\n"})
        self.other_pushes("lib.txt", "far\nmiddle\nend\n")
        (self.home / "lib.txt").write_text("home\nmiddle\nend\n")
        main = self.git("rev-parse", "main")
        self.assertEqual(self.land_obj().land("clash"), 4)
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertEqual((self.home / "lib.txt").read_text(), "home\nmiddle\nend\n")

    def test_1_nothing_to_land_and_a_held_lock(self):
        self.git("branch", "same")
        self.git("worktree", "add", "-q", str(self.tmp / "same"), "same")
        self.assertEqual(self.land_obj().land("same"), 1)
        self.assertEqual(self.refusal()["reason"], "nothing")
        self.branch("b", {"lib.txt": "x\n"})
        import fcntl
        (self.home / "runtime").mkdir(exist_ok=True)
        with open(self.home / "runtime/land.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.land_obj().land("b"), 1)
        self.assertEqual(self.refusal()["reason"], "lock")

    def test_1b_the_build_lock_held_refuses_a_console_landing_only(self):
        import fcntl
        (self.home / "runtime").mkdir(exist_ok=True)
        self.branch("c", {"bin/console2": "#!/bin/sh\n"})
        self.branch("b", {"lib.txt": "x\n"})
        main, origin = self.git("rev-parse", "main"), self.git("rev-parse", "origin/main")
        with open(self.home / "runtime/console2-build.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.land_obj().land("c"), 1, self.err.getvalue())
            self.assertEqual(self.refusal()["reason"], "build-lock")
            self.assertEqual((self.git("rev-parse", "main"), self.git("rev-parse", "origin/main")), (main, origin))
            self.assertEqual(self.land_obj().land("b"), 0, self.err.getvalue())

    def test_2_a_rebase_conflict_is_aborted_and_listed(self):
        wt = self.branch("clash", {"lib.txt": "branch\nmiddle\nend\n"})
        (self.home / "lib.txt").write_text("main\nmiddle\nend\n")
        self.git("commit", "-qam", "main moves")
        self.git("push", "-q", "origin", "main")
        before = self.git("rev-parse", "clash")
        self.assertEqual(self.land_obj().land("clash"), 2)
        ev = self.refusal()
        self.assertEqual(ev["reason"], "conflict")
        self.assertIn("lib.txt", ev["detail"])
        self.assertEqual(self.git("rev-parse", "clash"), before)
        self.assertFalse(Path(self.git("rev-parse", "--path-format=absolute", "--git-path", "rebase-merge", cwd=wt)).exists())

    def test_3_a_bad_file_and_a_failing_suite_are_refused_a_deleted_test_and_fewer_tests_land(self):
        main = self.git("rev-parse", "main")
        self.branch("badjson", {"data.json": "{nope"})
        self.assertEqual(self.land_obj().land("badjson"), 3)
        self.assertEqual(self.refusal()["reason"], "check")
        self.branch("red", {"tests/fail": "1\n"})
        self.assertEqual(self.land_obj().land("red"), 3)
        self.assertEqual(self.refusal()["reason"], "test")
        self.assertEqual(self.git("rev-parse", "main"), main)
        # The tests may evolve (Director, 2026-11-03): a deleted test, a smaller suite are landed, the count is recorded.
        self.branch("gone", {"tests/test_a.py": None})
        self.assertEqual(self.land_obj().land("gone"), 0, self.err.getvalue())
        self.assertFalse((self.home / "tests/test_a.py").exists())
        self.branch("more", {"tests/cases": "one\ntwo\nthree\nfour\n"})
        self.assertEqual(self.land_obj().land("more"), 0, self.err.getvalue())
        self.branch("fewer", {"tests/cases": "one\ntwo\n"})
        self.assertEqual(self.land_obj().land("fewer"), 0, self.err.getvalue())
        ev = self.events()[-1]
        self.assertEqual(ev["kind"], "land.ok")
        self.assertTrue(any(c.startswith("tests: 2 (") for c in ev["checks"]), ev["checks"])

    def test_4_the_homes_work_on_a_touched_file_that_clashes_stops_the_landing(self):
        self.branch("c", {"lib.txt": "branch\nmiddle\nend\n"})
        (self.home / "lib.txt").write_text("home\nmiddle\nend\n")
        main = self.git("rev-parse", "main")
        self.assertEqual(self.land_obj().land("c"), 4)
        self.assertEqual(self.refusal()["reason"], "stash")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertEqual((self.home / "lib.txt").read_text(), "home\nmiddle\nend\n")

    def test_the_homes_other_changes_are_never_touched_and_a_mergeable_one_comes_back(self):
        self.branch("m", {"lib.txt": "base\nmiddle\nend, landed\n"})
        (self.home / "lib.txt").write_text("home first\nmiddle\nend\n")   # touched by the branch, a different hunk
        (self.home / "other.txt").write_text("the Director's work\n")     # not touched by the branch
        (self.home / "new.txt").write_text("untracked\n")
        self.assertEqual(self.land_obj().land("m"), 0, self.err.getvalue())
        self.assertEqual((self.home / "lib.txt").read_text(), "home first\nmiddle\nend, landed\n")
        self.assertEqual((self.home / "other.txt").read_text(), "the Director's work\n")
        self.assertEqual((self.home / "new.txt").read_text(), "untracked\n")
        self.assertEqual(self.git("stash", "list"), "")

    def test_5_a_unit_inactive_after_the_restart_reverts_the_landing_and_restarts_again(self):
        self.services = FakeServices(broken=["guildery-responder"])
        # An old author date: the squash commit must never hash like the branch's own commit (same second, same tree, parent
        # and subject), which would make the branch an ancestor of main once landed.
        with mock.patch.dict(os.environ, {"GIT_AUTHOR_DATE": "2020-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z"}):
            wt = self.branch("r", {"bin/responder": "#!/usr/bin/env python3\nprint(1)\n"})
        self.assertEqual(self.land_obj().land("r"), 5, self.err.getvalue())
        self.assertIn("Revert r landing", self.git("log", "-1", "--format=%s", "origin/main"))   # the revert went through a PR
        self.assertEqual(self.git("rev-parse", "main"), self.git("rev-parse", "origin/main"))   # no local commit
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=wt), "r")   # the worktree is back on its branch
        self.assertFalse((self.home / "bin/responder").exists())
        self.assertEqual(self.services.restarted, ["guildery-responder", "guildery-responder"])
        ev = self.refusal()
        self.assertEqual((ev["reason"], ev["landed"], ev["restarted"]), ("inactive", False, ["guildery-responder"]))
        self.assertIn("guildery-responder inactive after restart", ev["detail"])
        self.assertTrue(wt.exists())   # worktree and branch stay
        self.assertIn("rebase --reapply-cherry-picks main", ev["detail"])
        self.assertNotIn("git revert", ev["detail"])
        # The hint works as written: no manual rebase, the squashed patch is reapplied over its own revert.
        main = self.git("rev-list", "--reverse", "main")
        self.services = FakeServices()
        self.assertEqual(self.land_obj().land("r"), 0, self.err.getvalue())
        self.assertTrue((self.home / "bin/responder").exists())
        subjects = self.git("log", "--reverse", "--format=%s", f"{main.splitlines()[0]}..main").splitlines()
        self.assertEqual(len(subjects), 3, subjects)
        self.assertEqual(subjects[0], "change")
        self.assertIn("Revert r landing", subjects[1])
        self.assertEqual(subjects[2], "change")

    def test_units_follow_the_files_and_a_unit_not_running_is_named_not_restarted(self):
        self.services = FakeServices(down=["guildery-gateway"])
        self.branch("u", {"bin/lib/x.txt": "x\n", "bin/responder": "#!/usr/bin/env python3\n"})
        self.assertEqual(self.land_obj().land("u"), 0, self.err.getvalue())
        self.assertEqual(self.services.restarted, ["guildery-responder", "guildery-console2"])
        self.assertIn("guildery-gateway not running before the merge", self.out.getvalue())
        self.assertEqual(self.events()[-1]["restarted"], ["guildery-responder", "guildery-console2"])


class Restamp(LandCase):
    def run_cli(self, *args):
        return cli.main(list(args), home=self.home, land=self.land_obj())


class FullSuite(LandCase):
    def test_the_whole_suite_runs_in_a_detached_worktree_and_leaves_none_behind(self):
        self.branch("w", {"lib.txt": "w\n"})
        self.assertEqual(self.land_obj().land("w"), 0)
        sha = self.spawned[0][1]
        self.assertEqual(self.land_obj().full_suite("w", sha), 0)
        ev = self.events()[-1]
        self.assertEqual((ev["kind"], ev["slug"]), ("land.full_ok", "w"))
        self.assertIn("tests: 3 (", ev["checks"][0])
        self.assertEqual(list((self.home / ".worktrees").glob("land-full-*")), [])

    def test_a_failing_whole_suite_is_an_event_and_a_notice_never_a_revert(self):
        told = self.tmp / "told"
        (self.home / "bin/notify").write_text(f'#!/bin/sh\necho "$*" >> "{told}"\n')
        (self.home / "bin/notify").chmod(0o755)
        self.git("add", "bin/notify")
        self.git("commit", "-qm", "notify")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        self.branch("late", {"tests/fail": "1\n"})
        self.env = dict(self.env)
        # the fast run passes (the stub's fail flag is read by the whole suite only through `tests/fail`): land by hand
        (self.home / "bin/test").write_text(STUB_TEST.replace('[ ! -e tests/fail ] ||', '[ "${1:-}" = --fast ] || [ ! -e tests/fail ] ||'))
        self.git("commit", "-qam", "stub")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        self.assertEqual(self.land_obj().land("late"), 0, self.err.getvalue())
        landed = self.git("rev-parse", "main")
        self.land_obj().full_suite("late", landed)
        ev = self.events()[-1]
        self.assertEqual((ev["kind"], ev["reason"], ev["landed"]), ("land.full_failed", "test", True))
        self.assertIn("FAIL: test_fail", ev["detail"])
        self.assertIn("la suite complète a échoué", told.read_text())
        self.assertEqual(self.git("rev-parse", "main"), landed)


class Batched(LandCase):
    """The whole suite waits for 5 landings (LAND_FULL_BATCH) or 20 min (LAND_FULL_MAX_WAIT_S), then runs once on main's tip."""

    def setUp(self):
        super().setUp()
        self.env = {k: v for k, v in self.env.items() if k != "LAND_FULL_BATCH"}
        self.now = 1_000_000.0
        (self.home / "bin/test").write_text(STUB_TEST.replace('[ ! -e tests/fail ] ||', '[ "${1:-}" = --fast ] || [ ! -e tests/fail ] ||'))
        self.git("commit", "-qam", "stub")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds

    def land_obj(self, **kw):
        return super().land_obj(clock=lambda: self.now, **kw)

    def land_n(self, *slugs):
        for slug in slugs:
            self.branch(slug, {f"{slug}.txt": slug + "\n"})
            self.assertEqual(self.land_obj().land(slug), 0, self.err.getvalue())

    def waiting(self):
        return [e["slug"] for e in json.loads((self.home / "runtime/land-unverified.json").read_text())]

    def run_spawned(self):
        slug, sha = self.spawned[-1]
        return self.land_obj().full_suite(slug, sha)

    def test_nothing_runs_before_the_fifth_landing_then_one_suite_covers_all_five(self):
        self.land_n("a", "b", "c", "d")
        self.assertEqual(self.spawned, [])
        self.assertEqual(self.waiting(), ["a", "b", "c", "d"])
        self.land_n("e")
        self.assertEqual(self.spawned, [("e", self.git("rev-parse", "main"))])
        self.run_spawned()
        fulls = [e for e in self.events() if e["kind"].startswith("land.full_")]
        self.assertEqual([e["kind"] for e in fulls], ["land.full_ok"])
        self.assertEqual(len(fulls[0]["commits"]), 5)
        self.assertEqual(json.loads((self.home / "runtime/land-unverified.json").read_text()), [])

    def test_the_batch_size_and_the_wait_are_read_from_the_env(self):
        self.env["LAND_FULL_BATCH"] = "2"
        self.land_n("a")
        self.assertEqual(self.spawned, [])
        self.land_n("b")
        self.assertEqual(len(self.spawned), 1)

    def test_the_oldest_landing_waiting_20_minutes_makes_it_due_and_due_is_idempotent_until_then(self):
        self.land_n("a", "b")
        self.assertEqual(self.land_obj().due(), 0)
        self.now += 20 * 60 - 1
        self.land_obj().due()
        self.assertEqual(self.spawned, [])
        self.now += 1
        self.land_obj().due()
        self.assertEqual(self.spawned, [("b", self.git("rev-parse", "main"))])
        self.run_spawned()
        self.assertEqual(self.events()[-1]["kind"], "land.full_ok")
        self.land_obj().due()             # nothing waits any more
        self.assertEqual(len(self.spawned), 1)

    def test_a_duplicate_start_finds_nothing_waiting_and_runs_no_second_suite(self):
        self.land_n("a")
        self.env["LAND_FULL_MAX_WAIT_S"] = "0"
        self.land_obj().due()
        self.run_spawned()
        self.run_spawned()
        self.assertEqual([e["kind"] for e in self.events() if e["kind"].startswith("land.full_")], ["land.full_ok"])

    def test_a_red_suite_names_the_suspects_keeps_them_and_is_not_rerun_by_due(self):
        told = self.tmp / "told"
        (self.home / "bin/notify").write_text(f'#!/bin/sh\necho "$*" >> "{told}"\n')
        (self.home / "bin/notify").chmod(0o755)
        self.git("add", "bin/notify")
        self.git("commit", "-qm", "notify")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        self.env["LAND_FULL_BATCH"] = "3"
        self.land_n("a", "b")
        self.branch("c", {"tests/fail": "1\n"})
        self.assertEqual(self.land_obj().land("c"), 0, self.err.getvalue())
        self.run_spawned()
        ev = self.events()[-1]
        self.assertEqual((ev["kind"], ev["reason"]), ("land.full_failed", "test"))
        for slug in ("a", "b", "c"):
            self.assertIn(f"{slug}@", ev["detail"])
        self.assertEqual(len(ev["commits"]), 3)
        self.assertIn("a@", told.read_text())
        self.assertEqual(self.waiting(), ["a", "b", "c"])
        self.now += 3600
        self.land_obj().due()
        self.assertEqual(len(self.spawned), 1)   # tried: no full at every tick
        # the next landings add to the suspects; the next green empties all of them
        (self.home / "tests/fail").unlink()
        self.git("rm", "-q", "tests/fail")
        self.git("commit", "-qm", "fix")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        self.env["LAND_FULL_BATCH"] = "1"
        self.land_n("d")
        self.assertEqual(self.waiting(), ["a", "b", "c", "d"])
        self.run_spawned()
        self.assertEqual(self.events()[-1]["kind"], "land.full_ok")
        self.assertEqual(self.waiting(), [])

    def test_a_landing_during_a_full_stays_listed_for_the_next_one(self):
        self.env["LAND_FULL_BATCH"] = "1"
        self.land_n("a")
        slug, sha = self.spawned[-1]
        self.branch("b", {"b.txt": "b\n"})

        def suite_runs(argv, cwd, env=None):
            # b lands while the suite runs (runtime/land-full.lock held): no second suite is spawned, b is recorded
            self.assertEqual(self.land_obj().land("b"), 0, self.err.getvalue())
            return 0, "Ran 3 tests in 0.1s\n"
        with mock.patch("guildery.service._land_full.run_merged", suite_runs):
            self.land_obj().full_suite(slug, sha)
        self.assertEqual(len(self.spawned), 1)
        self.assertEqual(self.events()[-1]["kind"], "land.full_ok")
        self.assertEqual(self.waiting(), ["b"])
        self.land_obj().due()                 # b is due (batch 1): the next suite
        self.assertEqual(len(self.spawned), 2)

    def test_the_suite_off_records_and_starts_nothing(self):
        self.env["LAND_FULL_SUITE"] = "0"
        self.land_n("a")
        self.land_obj().due()
        self.assertEqual(self.spawned, [])
        self.assertFalse((self.home / "runtime/land-unverified.json").exists())


class Door(LandCase):
    def test_a_checkout_never_resets_forces_or_pushes(self):
        g = Checkout(self.home)
        for args in (("reset", "--hard"), ("push", "origin"), ("clean", "-fd"), ("branch", "-D", "x", "--force"), ("checkout", "-f", "x")):
            with self.assertRaises(ValueError):
                g.run(*args)

    def test_from_a_worktree_the_cli_hands_over_to_the_homes_judge(self):
        (self.home / "bin/land").write_text("#!/bin/sh\n")
        (self.home / "bin/land").chmod(0o755)
        wt = self.branch("h", {"lib.txt": "x\n"})
        called = []
        code = cli.main(["h"], home=wt, execv=lambda path, argv: called.append((path, argv)))
        self.assertEqual(called, [(str(self.home / "bin/land"), [str(self.home / "bin/land"), "h"])])
        self.assertEqual(code, 1)   # a real execv never returns; the fake does
        self.assertEqual(cli.main([], home=self.home), 1)

    def test_status_names_the_last_events_and_the_lock(self):
        self.branch("s", {"lib.txt": "x\n"})
        self.land_obj().land("s")
        st = self.land_obj().status()
        self.assertFalse(st["lock"])
        self.assertEqual(st["last"]["land.ok"]["slug"], "s")



class SupervisorCaller(LandCase):
    """bin/land is the Director's and the sessions' that build: a supervisor's session (tm-*, boardmaster, dispatch-*) lands
    nothing, refused (1) by the home's judge before anything; --status stays readable."""

    def caller(self, role):
        rec = self.home / "runtime/sessions/S1.json"
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text(json.dumps({"id": "S1", "role": role}))
        return {"GUILDERY_SESSION_ID": "S1"}

    def test_a_supervisor_lands_nothing(self):
        self.branch("h", {"lib.txt": "x\n"})
        err = io.StringIO()
        for args in (["h"], ["--restamp", "h"], ["--due"], ["--full-suite", "h", "abc"]):
            with self.subTest(args=args), mock.patch("sys.stderr", err):
                self.assertEqual(cli.main(args, home=self.home, land=self.land_obj(), environ=self.caller("tm-self-1")), 1)
        self.assertIn("tm-self-1", err.getvalue())
        self.assertEqual([e["kind"] for e in self.events() if e["kind"].startswith("land.")], [])
        self.assertTrue((self.tmp / "h").is_dir())
        with mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(cli.main(["--status"], home=self.home, land=self.land_obj(), environ=self.caller("boardmaster")), 0)

    def test_an_instance_s_supervisor_is_found_under_its_state_dir(self):
        """Review 1, Y5: guildery.conf's SESSIONS (GUILDERY_STATE_DIR on an instance) is where the judge looks."""
        self.branch("h", {"lib.txt": "x\n"})
        (self.home / "guildery.conf").write_text('SESSIONS="$GUILDERY_STATE_DIR/runtime/sessions"\n')
        rec = self.tmp / "state/runtime/sessions/S1.json"
        rec.parent.mkdir(parents=True)
        rec.write_text(json.dumps({"id": "S1", "role": "tm-self-1"}))
        with mock.patch("sys.stderr", io.StringIO()):
            code = cli.main(["h"], home=self.home, land=self.land_obj(),
                            environ={"GUILDERY_SESSION_ID": "S1", "GUILDERY_STATE_DIR": str(self.tmp / "state")})
        self.assertEqual(code, 1)
        self.assertEqual([e["kind"] for e in self.events() if e["kind"].startswith("land.")], [])

    def test_a_card_session_lands_as_before(self):
        self.branch("h", {"lib.txt": "x\n"})
        self.assertEqual(cli.main(["h"], home=self.home, land=self.land_obj(), environ=self.caller("card-x")), 0)

if __name__ == "__main__":
    unittest.main()
