import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import tmp_home
import release_steps as RS
import release_sync

V, BR, PR, HEAD = "1.4.0", "release/1.4.0", 2001, "2001-feature"
A = "".join(f"line {i}\n" for i in range(1, 8))
VERS = "backend/app/migrations/versions/"


def mig(rev: str, down) -> str:
    """An Alembic migration's header, as inklyne writes them."""
    return f'revision: str = "{rev}"\ndown_revision: Union[str, Sequence[str], None] = {down!r}\n'


def git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(cwd, name: str, text: str) -> str:
    (Path(cwd) / name).parent.mkdir(parents=True, exist_ok=True)
    (Path(cwd) / name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", f"{name}: {text.splitlines()[0]}")
    return git(cwd, "rev-parse", "HEAD")


class Sync(unittest.TestCase):
    """release_sync.sync on a local bare origin: main moved, release/1.4.0 and
    one PR onto it (2001-feature) follow it, or stop where judgement is needed."""

    def setUp(self):
        self.home = tmp_home(self)
        tmp = Path(tempfile.mkdtemp(prefix="guildery-sync-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost"}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        self.origin, self.seed, self.checkout = tmp / "origin.git", tmp / "seed", tmp / "checkout"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.seed)], check=True, capture_output=True)
        git(self.seed, "checkout", "-q", "-b", "main")
        commit(self.seed, "a.txt", A)
        self.verified = []
        p = mock.patch.object(release_sync, "verify", lambda n: self.verified.append(n) or f"vid-{n}")
        p.start()
        self.addCleanup(p.stop)

    def branches(self, release: dict, pr: dict, main: dict):
        """main, then release/1.4.0 on it, the PR on the release, then main moves."""
        git(self.seed, "checkout", "-q", "-b", BR, "main")
        for name, text in release.items():
            commit(self.seed, name, text)
        git(self.seed, "checkout", "-q", "-b", HEAD, BR)
        for name, text in pr.items():
            commit(self.seed, name, text)
        git(self.seed, "push", "-q", "origin", "main", BR, HEAD)
        git(self.seed, "checkout", "-q", "main")
        for name, text in main.items():
            commit(self.seed, name, text)
        git(self.seed, "push", "-q", "origin", "main")
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.checkout)], check=True, capture_output=True)

    def remote(self, ref: str) -> str:
        return git(self.origin, "rev-parse", ref)

    def run_sync(self, body: str = ""):
        prs = [{"number": PR, "headRefName": HEAD, "body": body, "closingIssuesReferences": [], "reviewDecision": ""}]
        wt, old = RS.worktree(str(self.checkout), V, f"straighten-{V}")
        with mock.patch.object(release_sync, "open_prs", return_value=prs):
            res = release_sync.sync(V, old, wt=wt, checkout=str(self.checkout), repo="o/r")
        return res, old, wt

    def report(self) -> dict:
        return json.loads((RS.STRAIGHTEN / f"{V}.sync.json").read_text())

    def test_clean_rebase_pushed_and_pr_rebased_onto(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        pr_before = self.remote(HEAD)
        (self.home / "runtime/verify/results").mkdir(parents=True, exist_ok=True)
        (self.home / f"runtime/verify/results/1-pr{PR}-{pr_before[:8]}.json").write_text(
            json.dumps({"pr": PR, "mode": "fast", "status": "red", "sha": pr_before}))
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        new, main = self.remote(BR), self.remote("main")
        self.assertNotEqual(new, old)
        self.assertEqual(git(self.origin, "rev-parse", f"{new}^"), main)   # its one commit, on main
        pr = self.remote(HEAD)
        self.assertNotEqual(pr, pr_before)
        self.assertEqual(git(self.origin, "rev-parse", f"{pr}^"), new)    # --onto the new branch
        doc = self.report()
        self.assertEqual((doc["by"], doc["head"], doc["left"]), ("script", new, []))
        self.assertTrue(any("revue tient" in d["what"] for d in doc["done"]))
        self.assertEqual(self.verified, [PR])                               # its latest ci-fast was red
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["old"], e["new"], e["prs"], e["left"]) for e in ev],
                         [("release.sync", old, new, [PR], [])])

    def test_branch_conflict_pushes_nothing(self):
        self.branches({"a.txt": "release\n"}, {"p.txt": "p\n"}, {"a.txt": "main\n"})
        pr_before = self.remote(HEAD)
        res, old, wt = self.run_sync()
        self.assertEqual((res["status"], res["files"]), ("conflict", ["a.txt"]))
        self.assertEqual((self.remote(BR), self.remote(HEAD)), (old, pr_before))
        self.assertEqual(git(wt, "rev-parse", "HEAD"), old)                 # aborted: no rebase left in progress
        self.assertEqual(git(wt, "status", "--porcelain"), "")
        self.assertFalse((RS.STRAIGHTEN / f"{V}.sync.json").exists())        # the agent writes it
        self.assertFalse((self.checkout / ".claude/worktrees" / HEAD).exists())

    def test_alembic_fork_pushes_nothing(self):
        # the release chained r1 on m1; main gained m2 on m1 since: no git conflict, two heads
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({VERS + "r1.py": mig("r1", "m1")}, {"p.txt": "p\n"}, {VERS + "m2.py": mig("m2", "m1")})
        pr_before = self.remote(HEAD)
        res, old, wt = self.run_sync()
        self.assertEqual((res["status"], res["head"], res["files"]), ("conflict", old, [VERS + "r1.py"]))
        self.assertIn("2 têtes Alembic après le rebase (m2, r1)", res["why"])
        self.assertEqual((self.remote(BR), self.remote(HEAD)), (old, pr_before))
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "status", "--porcelain")), (old, ""))
        self.assertFalse((RS.STRAIGHTEN / f"{V}.sync.json").exists())        # the agent re-parents
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["new"], e["left"]) for e in ev], [("release.sync", old, [res["why"]])])

    def test_alembic_release_on_mains_head_is_pushed(self):
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        commit(self.seed, VERS + "m2.py", mig("m2", "m1"))
        self.branches({VERS + "r1.py": mig("r1", "m2")}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertEqual(git(self.origin, "rev-parse", f"{BR}^"), self.remote("main"))

    def test_alembic_main_already_forked_is_not_the_releases(self):
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"},
                      {VERS + "m2.py": mig("m2", "m1"), VERS + "m3.py": mig("m3", "m1")})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)

    def test_alembic_unreadable_migration_is_skipped_and_said(self):
        # a real fork, but r1's revision is no literal: ast can't read it, it doesn't count
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({VERS + "r1.py": 'revision = make_id()\ndown_revision = "m1"\n'}, {"p.txt": "p\n"},
                      {VERS + "m2.py": mig("m2", "m1")})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertIn(f"illisible(s) par ast : {VERS}r1.py", self.report()["done"][0]["what"])

    def test_pr_held_by_a_running_session_is_skipped(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        (RS.SESSIONS / "s.json").write_text(json.dumps({"status": "running", "role": "build-1990",
                                                        "scope": {"items": ["issue-1990"]}}))
        pr_before = self.remote(HEAD)
        res, old, _ = self.run_sync(body="Closes #1990")
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertEqual(self.remote(HEAD), pr_before)
        [left] = self.report()["left"]
        self.assertEqual((left["refs"], left["who"]), ([PR], "governor"))
        self.assertIn("session build-1990", left["why"])

    def test_pr_conflict_is_left_with_its_files(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "pr\n"}, {"p.txt": "main\n"})
        pr_before = self.remote(HEAD)
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)                           # the branch still went
        self.assertEqual(self.remote(HEAD), pr_before)
        [left] = self.report()["left"]
        self.assertEqual(left["refs"], [PR])
        self.assertIn("p.txt", left["why"])
        wt = self.checkout / ".claude/worktrees" / HEAD
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "status", "--porcelain")), (pr_before, ""))

    def test_range_diff_change_asks_a_new_review(self):
        # main edits line 1, the PR line 3: it rebases cleanly, but its patch's context changed
        self.branches({"r.txt": "r\n"}, {"a.txt": A.replace("line 3", "pr 3")}, {"a.txt": A.replace("line 1", "main 1")})
        res, _, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertEqual(git(self.origin, "show", f"{HEAD}:a.txt"), A.replace("line 1", "main 1").replace("line 3", "pr 3").strip())
        [left] = self.report()["left"]
        self.assertEqual((left["refs"], left["who"]), ([PR], "governor"))
        self.assertIn("re-revue", left["why"])
        self.assertEqual(self.verified, [])                                 # neither red nor approved


class OpenPrs(unittest.TestCase):
    """A gh that hangs or answers garbage is a RuntimeError: bin/straighten's scan
    skips that sync and still starts the other straighten requests."""

    def test_gh_timeout_or_garbage_is_a_runtime_error(self):
        for effect in (subprocess.TimeoutExpired(["gh"], 60),
                       subprocess.CompletedProcess(["gh"], 0, stdout="<html>", stderr="")):
            with self.subTest(effect=type(effect).__name__), \
                    mock.patch.object(release_sync.subprocess, "run",
                                      side_effect=effect if isinstance(effect, Exception) else None,
                                      return_value=effect), \
                    self.assertRaises(RuntimeError):
                release_sync.open_prs("o/r", BR)



if __name__ == "__main__":
    unittest.main()
