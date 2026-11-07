"""repository.git on throwaway repositories: the model (an origin with main and a release branch, and a
clone) is built once per process and copied per test (tests/gitfix.py); git's own config is isolated."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT))
from guildery.repository.git import Conflict, Git, GitError  # noqa: E402
from tests import gitfix  # noqa: E402

ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def sh(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env={**os.environ, **ENV}).stdout.strip()


def commit(cwd, name, text="x\n", msg=None):
    Path(cwd, name).write_text(text)
    sh(cwd, "add", name)
    sh(cwd, "commit", "-qm", msg or name)
    return sh(cwd, "rev-parse", "HEAD")


def build(root: Path) -> None:
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(root / "origin.git")], check=True, env={**os.environ, **ENV})
    subprocess.run(["git", *gitfix.NO_HOOKS, "clone", "-q", str(root / "origin.git"), str(root / "co")], check=True,
                   capture_output=True, env={**os.environ, **ENV})
    co = root / "co"
    commit(co, "a.txt", "one\n")
    sh(co, "push", "-q", "origin", "main")
    sh(co, "checkout", "-q", "-b", "release/1.0.0")
    commit(co, "r.txt")
    sh(co, "push", "-q", "origin", "release/1.0.0")
    sh(co, "checkout", "-q", "main")
    commit(co, "m.txt")   # main moves on after the release was cut
    sh(co, "push", "-q", "origin", "main")
    sh(co, "fetch", "-q", "origin")


class GitCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._env = {k: os.environ.get(k) for k in ENV}
        os.environ.update(ENV)
        cls.tpl = gitfix.template("test_git", build)

    @classmethod
    def tearDownClass(cls):
        for k, v in cls._env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-git-")).resolve()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        gitfix.clone_tree(self.tpl, self.tmp)
        self.co = self.tmp / "co"
        self.g = Git(self.co)

    def test_read_runs_read_only_commands_and_refuses_the_rest(self):
        self.assertEqual(self.g.read("rev-parse", "--abbrev-ref", "HEAD"), "main")
        for bad in (("reset", "--hard", "HEAD"), ("push", "--force"), ("checkout", "main"), ("branch", "-D", "x")):
            with self.assertRaises(GitError):
                self.g.read(*bad)
        self.assertIn(str(self.co), self.g.read("worktree", "list", "--porcelain"))

    def test_patch_id_is_the_stable_id_of_a_branch_change_and_empty_without_one(self):
        sh(self.co, "checkout", "-q", "-b", "feat")
        commit(self.co, "f.txt", "feat\n")
        want = subprocess.run(f"git -C {self.co} diff main...feat | git patch-id --stable", shell=True, capture_output=True,
                              text=True, env={**os.environ, **ENV}).stdout.split()[0]
        self.assertEqual(self.g.read("patch-id", "main...feat"), want)
        self.assertEqual(self.g.read("patch-id", "main...main"), "")
        self.assertEqual(self.g.read("patch-id", "main...nope"), "")

    def test_read_failure_is_a_typed_error_with_the_return_code(self):
        with self.assertRaises(GitError) as cm:
            self.g.read("rev-parse", "--verify", "-q", "nope")
        self.assertEqual(cm.exception.returncode, 1)
        with self.assertRaises(GitError):
            Git(self.tmp / "missing").read("status")

    def test_worktree_creates_moves_and_prunes(self):
        rel = self.g.read("rev-parse", "origin/release/1.0.0")
        wt = self.g.worktree(self.tmp / "wt", "origin/release/1.0.0")
        self.assertEqual(Git(wt).read("rev-parse", "HEAD"), rel)
        main = self.g.read("rev-parse", "origin/main")
        self.g.worktree(wt, main)   # exists: moved
        self.assertEqual(Git(wt).read("rev-parse", "HEAD"), main)
        import shutil
        shutil.rmtree(wt)   # deleted behind git's back: the stale registration is pruned
        self.g.worktree(wt, rel)
        self.assertEqual(Git(wt).read("rev-parse", "HEAD"), rel)

    def test_rebase_goes_through_or_aborts_on_conflict(self):
        wt = Git(self.g.worktree(self.tmp / "wt", "origin/release/1.0.0"))
        self.assertIsNone(wt.rebase("origin/main"))
        self.assertEqual(wt.read("rev-parse", "HEAD~1"), self.g.read("rev-parse", "origin/main"))
        commit(self.co, "r.txt", "main's\n")   # main now touches what the release touched
        sh(self.co, "push", "-q", "origin", "main")
        wt2 = Git(self.g.worktree(self.tmp / "wt2", "origin/release/1.0.0"))
        wt2.fetch("main")
        stop = wt2.rebase("origin/main")
        self.assertIsInstance(stop, Conflict)
        self.assertEqual(stop.files, ["r.txt"])
        self.assertEqual(wt2.read("status", "--porcelain", "--untracked-files=no"), "")   # aborted, clean
        self.assertEqual(wt2.read("rev-parse", "HEAD"), self.g.read("rev-parse", "origin/release/1.0.0"))

    def test_push_is_a_lease_never_a_bare_force(self):
        wt = Git(self.g.worktree(self.tmp / "wt", "origin/release/1.0.0"))
        old = wt.read("rev-parse", "HEAD")
        self.assertIsNone(wt.rebase("origin/main"))
        self.assertIsNone(wt.push("HEAD", "release/1.0.0", expect=old))
        self.assertEqual(self.g.read("ls-remote", "origin", "refs/heads/release/1.0.0").split()[0], wt.read("rev-parse", "HEAD"))
        commit(wt.cwd, "more.txt")
        stale = wt.push("HEAD", "release/1.0.0", expect=old)   # the branch moved since `old`: refused
        self.assertTrue(stale)
        with self.assertRaises(GitError):
            wt.push("HEAD", "release/1.0.0", expect="")

    def test_fetch_and_detach(self):
        commit(self.co, "n.txt")
        sh(self.co, "push", "-q", "origin", "main")
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.tmp / "origin.git"), str(other)], check=True, capture_output=True)
        Git(other).fetch("main")
        Git(other).fetch("release/1.0.0")
        Git(other).worktree(other, "origin/release/1.0.0")
        self.assertEqual(Git(other).read("rev-parse", "HEAD"), Git(other).read("rev-parse", "origin/release/1.0.0"))
        self.assertEqual(Git(other).read("rev-parse", "--abbrev-ref", "HEAD"), "HEAD")

    def test_branch_is_the_checked_out_one_and_empty_when_detached(self):
        self.assertEqual(self.g.read("branch", "--show-current"), "main")
        self.g.worktree(self.co, "HEAD")
        self.assertEqual(self.g.read("branch", "--show-current"), "")
        self.assertEqual(Git(self.tmp / "nowhere").read("branch", "--show-current"), "")

    def test_worktree_without_a_rev_removes_it(self):
        wt = self.g.worktree(self.tmp / "gone", "origin/release/1.0.0")
        self.assertTrue(wt.is_dir())
        self.assertEqual(self.g.worktree(wt, None), wt)
        self.assertFalse(wt.exists())

    def test_branch_is_readable_only_in_its_show_current_form(self):
        with self.assertRaises(GitError):
            self.g.read("branch", "-D", "main")

    def test_follow_fast_forwards_only_and_says_why_not(self):
        """A cloud session commits on origin only: the worktree follows it, fast-forward; ahead it is left, diverged refused."""
        sh(self.co, "checkout", "-q", "-b", "feat")
        mine = commit(self.co, "f.txt", "feat\n")
        sh(self.co, "push", "-q", "origin", "feat")
        self.assertEqual(self.g.follow("feat"), "")                      # at origin/feat
        theirs = self.tmp / "theirs"
        subprocess.run(["git", "clone", "-q", "-b", "feat", str(self.tmp / "origin.git"), str(theirs)], check=True, capture_output=True)
        head = commit(theirs, "cloud.txt", "cloud\n")
        sh(theirs, "push", "-q", "origin", "feat")
        self.assertEqual(self.g.follow("feat"), "")
        self.assertEqual(sh(self.co, "rev-parse", "HEAD"), head)           # fast-forwarded
        ahead = commit(self.co, "local.txt", "local\n")
        self.assertEqual((self.g.follow("feat"), sh(self.co, "rev-parse", "HEAD")), ("", ahead))   # ahead: left as is
        sh(self.co, "reset", "-q", "--hard", mine)
        commit(self.co, "other.txt", "other\n")
        why = self.g.follow("feat")
        self.assertEqual(why, "feat: the worktree and origin/feat have diverged")
        self.assertEqual(self.g.follow("nope"), "nope: cannot fetch it from origin")


if __name__ == "__main__":
    unittest.main()
