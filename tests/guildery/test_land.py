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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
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
        self.services = FakeServices()
        self.spawned, self.out, self.err = [], io.StringIO(), io.StringIO()
        self.env = {"LAND_SETTLE_S": "0", "LAND_LOCK_WAIT_S": "0", "LAND_FULL_SUITE": "1"}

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

    def test_2_a_rebase_conflict_is_aborted_and_listed(self):
        wt = self.branch("clash", {"lib.txt": "branch\nmiddle\nend\n"})
        (self.home / "lib.txt").write_text("main\nmiddle\nend\n")
        self.git("commit", "-qam", "main moves")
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
        wt = self.branch("r", {"bin/responder": "#!/usr/bin/env python3\nprint(1)\n"})
        self.assertEqual(self.land_obj().land("r"), 5, self.err.getvalue())
        self.assertIn("Revert r landing", self.git("log", "-1", "--format=%s"))
        self.assertFalse((self.home / "bin/responder").exists())
        self.assertEqual(self.services.restarted, ["guildery-responder", "guildery-responder"])
        ev = self.refusal()
        self.assertEqual((ev["reason"], ev["landed"], ev["restarted"]), ("inactive", False, ["guildery-responder"]))
        self.assertIn("guildery-responder inactive after restart", ev["detail"])
        self.assertTrue(wt.exists())   # worktree and branch stay

    def test_units_follow_the_files_and_a_unit_not_running_is_named_not_restarted(self):
        self.services = FakeServices(down=["guildery-gateway"])
        self.branch("u", {"bin/console": "#!/usr/bin/env python3\nprint(1)\n", "bin/responder": "#!/usr/bin/env python3\n"})
        self.assertEqual(self.land_obj().land("u"), 0, self.err.getvalue())
        self.assertEqual(self.services.restarted, ["guildery-console", "guildery-responder", "guildery-console2"])
        self.assertIn("guildery-gateway not running before the merge", self.out.getvalue())
        self.assertEqual(self.events()[-1]["restarted"], ["guildery-console", "guildery-responder", "guildery-console2"])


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
        self.branch("late", {"tests/fail": "1\n"})
        self.env = dict(self.env)
        # the fast run passes (the stub's fail flag is read by the whole suite only through `tests/fail`): land by hand
        (self.home / "bin/test").write_text(STUB_TEST.replace('[ ! -e tests/fail ] ||', '[ "${1:-}" = --fast ] || [ ! -e tests/fail ] ||'))
        self.git("commit", "-qam", "stub")
        self.assertEqual(self.land_obj().land("late"), 0, self.err.getvalue())
        landed = self.git("rev-parse", "main")
        self.land_obj().full_suite("late", landed)
        ev = self.events()[-1]
        self.assertEqual((ev["kind"], ev["reason"], ev["landed"]), ("land.full_failed", "test", True))
        self.assertIn("FAIL: test_fail", ev["detail"])
        self.assertIn("la suite complète a échoué", told.read_text())
        self.assertEqual(self.git("rev-parse", "main"), landed)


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


if __name__ == "__main__":
    unittest.main()
