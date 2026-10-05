"""bin/land: main's judge and the protected paths (exit 6, bin/land --approve).

Each test lands branches in a throwaway repository: this tree's bin/land and
operating/protected-paths, a stub bin/test (one test per line of tests/cases,
fails while tests/fail exists: the real one would run this file again), a
systemctl shim on PATH that only notes its calls. Worktrees sit beside it, in
the test's temp dir; git reads no user or system config.
"""
import json
import os
import pty
import select
import shutil
import subprocess
import tempfile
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
        files = dict(FILES, **{"bin/land": (ROOT / "bin/land").read_text(),
                               "operating/protected-paths": (ROOT / "operating/protected-paths").read_text()})
        for rel, text in files.items():
            p = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
        for rel in ("bin/land", "bin/test"):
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

    def land(self, slug, *, from_wt=None):
        """bin/land <slug>, the home's, or the worktree's copy when from_wt is given."""
        land = (from_wt or self.home) / "bin/land"
        return subprocess.run([str(land), slug], capture_output=True, text=True, env=self.env,
                              stdin=subprocess.DEVNULL, timeout=60)

    def events(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(line) for line in f.read_text().splitlines()]
        return out

    def approve(self, slug, answer=b"y\n"):
        """bin/land --approve <slug> on a terminal; while it asks, the landing lock is free."""
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        p = subprocess.Popen([str(self.home / "bin/land"), "--approve", slug], stdin=slave,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)
        os.close(slave)
        out = b""
        while b"[y/N]" not in out:
            ready, _, _ = select.select([p.stdout], [], [], 20)
            chunk = os.read(p.stdout.fileno(), 65536) if ready else b""
            if not chunk:
                p.kill()
                self.fail(f"--approve never asked: {out.decode()}")
            out += chunk
        (self.home / "runtime").mkdir(exist_ok=True)
        lock = subprocess.run(["flock", "-n", str(self.home / "runtime/land.lock"), "true"], env=self.env)
        self.assertEqual(lock.returncode, 0, "--approve holds runtime/land.lock while it asks")
        os.write(master, answer)
        out += p.stdout.read()
        p.stdout.close()
        return p.wait(timeout=20), out.decode()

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

    def test_a_protected_path_is_held_and_its_bin_test_never_runs(self):
        ran = self.tmp / "branch-bin-test-ran"
        wt = self.branch("weak", {"bin/test": f'#!/usr/bin/env bash\ntouch "{ran}"\necho "Ran 9 tests in 0s"\n'})
        main = self.git("rev-parse", "main")
        r = self.land("weak", from_wt=wt)
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(ran.exists(), "the branch's bin/test ran")
        self.assertEqual(self.git("rev-parse", "main"), main)
        held = self.events()[-1]
        self.assertEqual((held["kind"], held["reason"], held["landed"]), ("land.held", "protected", False))
        self.assertIn("bin/test", held["detail"])
        self.assertTrue(wt.exists())

    def test_the_list_that_counts_is_mains(self):
        listed = (self.home / "operating/protected-paths").read_text().replace("bin/test\n", "")
        self.branch("unlist", {"operating/protected-paths": listed, "bin/test": STUB_TEST + "# weaker\n"})
        r = self.land("unlist")
        self.assertEqual(r.returncode, 6, r.stderr)
        detail = self.events()[-1]["detail"]
        self.assertIn("bin/test", detail)
        self.assertIn("operating/protected-paths", detail)

    def test_a_test_file_deleted_or_renamed_is_held(self):
        for slug, change in (("gone", None), ("moved", ("mv", "tests/test_b.py"))):
            with self.subTest(slug):
                self.branch(slug, {"tests/test_a.py": change})
                r = self.land(slug)
                self.assertEqual(r.returncode, 6, r.stderr)
                held = self.events()[-1]
                self.assertEqual(held["kind"], "land.held")
                self.assertIn("tests/test_a.py", held["detail"])

    def test_a_failing_bin_test_is_still_3(self):
        self.branch("red", {"tests/fail": "1\n"})
        r = self.land("red")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.events()[-1]["kind"], "land.refused")

    def test_fewer_tests_than_the_last_landing_is_held_until_approved(self):
        self.branch("more", {"tests/cases": "one\ntwo\nthree\nfour\n"})
        self.assertEqual(self.land("more").returncode, 0)
        self.branch("fewer", {"tests/cases": "one\ntwo\nthree\n"})
        r = self.land("fewer")
        self.assertEqual(r.returncode, 6, r.stderr)
        held = self.events()[-1]
        self.assertEqual((held["kind"], held["reason"]), ("land.held", "tests"))
        self.assertIn("ran 3 tests, 4 at the last land.ok", held["detail"])
        code, out = self.approve("fewer")
        self.assertEqual(code, 0, out)
        r = self.land("fewer")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([e["kind"] for e in self.events()[-2:]], ["land.approved", "land.ok"])

    def test_approve_lifts_the_hold_for_that_diff_only(self):
        self.branch("doc", {"AGENTS.md": "# Working on it, reviewed\n"})
        self.assertEqual(self.land("doc").returncode, 6)
        (self.home / "runtime/land").mkdir(parents=True)
        (self.home / "runtime/land/doc").write_text("6 abc\n")   # the tick's « leave this head alone »
        self.assertEqual(self.approve("doc", b"n\n")[0], 1)
        self.assertFalse((self.home / "runtime/land.approve/doc").exists())
        code, out = self.approve("doc")
        self.assertEqual(code, 0, out)
        self.assertIn("AGENTS.md", out)   # the diff was shown
        self.assertFalse((self.home / "runtime/land/doc").exists())
        r = self.land("doc")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([e["kind"] for e in self.events()[-2:]], ["land.approved", "land.ok"])
        self.assertFalse((self.home / "runtime/land.approve/doc").exists())

        wt = self.branch("doc2", {"AGENTS.md": "# Working on it, again\n"})
        self.assertEqual(self.approve("doc2")[0], 0)
        self.commit(wt, {"bin/test": STUB_TEST + "# after the review\n"})
        r = self.land("doc2")
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertIn("approves another diff", self.events()[-1]["detail"])

    def test_approve_needs_a_terminal(self):
        self.branch("doc", {"AGENTS.md": "x\n"})
        r = subprocess.run([str(self.home / "bin/land"), "--approve", "doc"], capture_output=True,
                           text=True, env=self.env, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.home / "runtime/land.approve/doc").exists())


if __name__ == "__main__":
    unittest.main()
