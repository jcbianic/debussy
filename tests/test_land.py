"""bin/land: main's judge, no approval step, and the tests that never shrink (exit 3).

Each test lands branches in a throwaway repository: this tree's bin/land and
bin/lib/svc, a stub bin/test (one test per line of tests/cases, fails while
tests/fail exists: the real one would run this file again), a systemctl shim
on PATH that only notes its calls. Worktrees sit beside it, in
the test's temp dir; git reads no user or system config.
"""
import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

from tests.support import ROOT, tmp_home

STUB_TEST = """#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")/.."
[ ! -e tests/fail ] || { echo "FAIL: test_fail (tests.fail)"; exit 1; }
echo "Ran $(grep -c . tests/cases) tests in 0.001s"
"""
FILES = {
    "bin/test": STUB_TEST,
    "AGENTS.md": "# Working on it\n",
    "tests/__init__.py": "",
    "tests/support.py": "ROOT = None\n",
    "tests/paths.py": "PATHS = {}\n",
    "tests/test_a.py": "A = 1\n",
    "tests/cases": "one\ntwo\nthree\n",
    "lib.txt": "base\n",
    ".gitignore": "__pycache__/\nruntime/\nmemory/\n",
}


class Land(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One committed template, copied per test: git init and the first commit once.
        cls.template = tempfile.mkdtemp(prefix="guildery-land-")
        cls.addClassCleanup(shutil.rmtree, cls.template, True)
        cls.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_HOME"}
        cls.env.update(HOME=cls.template, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@t", LAND_SETTLE_S="0", LAND_LOCK_WAIT_S="5")
        repo = os.path.join(cls.template, "home")
        files = dict(FILES, **{rel: (ROOT / rel).read_text() for rel in ("bin/land", "bin/lib/svc")})
        for rel, text in files.items():
            p = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
        for rel in ("bin/land", "bin/lib/svc", "bin/test"):
            os.chmod(os.path.join(repo, rel), 0o755)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True, env=cls.env)
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True, env=cls.env)
        subprocess.run(["git", "-C", repo, "commit", "-qm", "base"], check=True, env=cls.env)

    def setUp(self):
        self.tmp = tmp_home(self)
        self.home = self.tmp / "home"
        shutil.copytree(os.path.join(self.template, "home"), self.home, symlinks=True)
        shim = self.tmp / "shim"
        shim.mkdir()
        (shim / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "{self.tmp}/systemctl.log"\n')
        (shim / "systemctl").chmod(0o755)
        self.env = dict(self.env, PATH=f"{shim}:{self.env['PATH']}")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-C", str(cwd or self.home), *args], check=True,
                              capture_output=True, text=True, env=self.env).stdout.strip()

    def commit(self, wt, changes: dict, msg="change"):
        """changes: path → new text, None to delete, ("mv", new path) to rename."""
        for rel, text in changes.items():
            p = wt / rel
            if text is None:
                self.git("rm", "-q", rel, cwd=wt)
            elif isinstance(text, tuple):
                self.git("mv", rel, text[1], cwd=wt)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text)
                self.git("add", rel, cwd=wt)
        self.git("commit", "-qm", msg, cwd=wt)

    def branch(self, slug, changes: dict):
        wt = self.tmp / f"guildery-{slug}"
        self.git("worktree", "add", "-q", str(wt), "-b", slug, "main")
        self.commit(wt, changes)
        return wt

    def land(self, slug, *, from_wt=None, env=None):
        """bin/land <slug>, the home's, or the worktree's copy when from_wt is given."""
        land = (from_wt or self.home) / "bin/land"
        return subprocess.run([str(land), slug], capture_output=True, text=True, env=env or self.env,
                              stdin=subprocess.DEVNULL, timeout=60)

    def events(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(line) for line in f.read_text().splitlines()]
        return out

    def test_an_ordinary_branch_lands_under_mains_judge(self):
        wt = self.branch("plain", {"lib.txt": "changed\n", "tests/paths.py": 'PATHS = {"m": {}}\n'})
        # main's judge moved on after the branch was cut: the worktree's older copy hands over to it.
        mark = (self.home / "bin/land").read_text().replace(
            "set -uo pipefail\n", "set -uo pipefail\necho \"judge: main's\" >&2\n", 1)
        (self.home / "bin/land").write_text(mark)
        self.git("commit", "-qam", "main's judge")
        r = self.land("plain", from_wt=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("judge: main's", r.stderr)
        self.assertEqual((self.home / "lib.txt").read_text(), "changed\n")
        self.assertFalse(wt.exists())
        ok = self.events()[-1]
        self.assertEqual((ok["kind"], ok["landed"]), ("land.ok", True))
        self.assertIn("tests: 3", " ".join(ok["checks"]))
        self.assertFalse((self.tmp / "systemctl.log").exists())

    def test_the_judge_and_the_tests_land_like_any_file(self):
        # No path waits for the Director: bin/land, bin/test and AGENTS.md land at once.
        new_land = (self.home / "bin/land").read_text() + "# reviewed by nobody\n"
        wt = self.branch("judge", {"bin/land": new_land, "bin/test": STUB_TEST + "# weaker\n",
                                   "AGENTS.md": "# Working on it, changed\n"})
        r = self.land("judge", from_wt=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / "bin/land").read_text(), new_land)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")

    def test_a_test_file_deleted_or_renamed_is_refused_before_its_bin_test_runs(self):
        ran = self.tmp / "branch-bin-test-ran"
        weak = f'#!/usr/bin/env bash\ntouch "{ran}"\necho "Ran 9 tests in 0s"\n'
        main = self.git("rev-parse", "main")
        for slug, change in (("gone", None), ("moved", ("mv", "tests/test_b.py"))):
            with self.subTest(slug):
                wt = self.branch(slug, {"tests/test_a.py": change, "bin/test": weak})
                r = self.land(slug)
                self.assertEqual(r.returncode, 3, r.stderr)
                self.assertFalse(ran.exists(), "the branch's bin/test ran")
                self.assertEqual(self.git("rev-parse", "main"), main)
                refused = self.events()[-1]
                self.assertEqual((refused["kind"], refused["reason"], refused["landed"]),
                                 ("land.refused", "tests", False))
                self.assertIn("tests/test_a.py", refused["detail"])
                self.assertTrue(wt.exists())

    def test_a_failing_bin_test_is_still_3(self):
        self.branch("red", {"tests/fail": "1\n"})
        r = self.land("red")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.events()[-1]["kind"], "land.refused")

    def test_no_lock_wait_refuses_at_once_while_held_and_lands_once_free(self):
        # The tick passes LAND_LOCK_WAIT_S=0, which Homebrew's flock refuses as « -w 0 ».
        self.branch("now", {"lib.txt": "now\n"})
        env = dict(self.env, LAND_LOCK_WAIT_S="0")
        (self.home / "runtime").mkdir(exist_ok=True)
        with open(self.home / "runtime/land.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            start = time.monotonic()
            r = self.land("now", env=env)
            elapsed = time.monotonic() - start
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertLess(elapsed, 3, "bin/land waited for the lock")
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"]), ("land.refused", "lock"))
        r = self.land("now", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")
        self.assertEqual((self.home / "lib.txt").read_text(), "now\n")

    def test_fewer_tests_than_the_last_landing_is_refused_until_restored(self):
        self.branch("more", {"tests/cases": "one\ntwo\nthree\nfour\n"})
        self.assertEqual(self.land("more").returncode, 0)
        wt = self.branch("fewer", {"tests/cases": "one\ntwo\nthree\n", "lib.txt": "fewer\n"})
        main = self.git("rev-parse", "main")
        r = self.land("fewer")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.git("rev-parse", "main"), main)
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"]), ("land.refused", "tests"))
        self.assertIn("ran 3 tests, 4 at the last land.ok", refused["detail"])
        self.commit(wt, {"tests/cases": "one\ntwo\nthree\nfour\n"}, "restore")
        r = self.land("fewer")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / "lib.txt").read_text(), "fewer\n")

    def test_a_service_not_running_before_the_merge_lands_unrestarted_and_named(self):
        # macOS: the console started by hand is no launchd agent, svc says it inactive. uname says
        # Linux so svc goes through the shim on any host, never a real service manager.
        shim = self.tmp / "shim"
        (shim / "uname").write_text("#!/bin/sh\necho Linux\n")
        (shim / "uname").chmod(0o755)
        (shim / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "{self.tmp}/systemctl.log"\n'
                                        'case "$*" in *is-active*guildery-console*) exit 3 ;; esac\n')
        self.branch("console", {"bin/console": "#!/usr/bin/env python3\nprint('new')\n",
                                "bin/responder": "#!/usr/bin/env python3\nprint('new')\n"})
        r = self.land("console")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("guildery-console not running before the merge", r.stdout)
        self.assertIn("restarted guildery-responder, active", r.stdout)
        self.assertEqual((self.home / "bin/console").read_text(), "#!/usr/bin/env python3\nprint('new')\n")
        self.assertNotIn("Revert", self.git("log", "-1", "--format=%s"))
        calls = (self.tmp / "systemctl.log").read_text()
        self.assertIn("restart guildery-responder", calls)
        self.assertNotIn("restart guildery-console", calls)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")


if __name__ == "__main__":
    unittest.main()
