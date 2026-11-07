"""verify("release") heals the final make ci's own worktree
(improve-2026-10-08-d18): dirty or diverged with no local commit missing from
origin (`git cherry`), it is made again from origin; with one, refused and
left as found. The branch held by another clean worktree with no commit missing
from origin (`git cherry`: at origin's head, behind it after a push, origin
rewritten with the same patches) is detached where it is (improve-2026-10-25-d2);
dirty or with an unpushed commit, refused. Each heal is an event verify.healed.
A throwaway origin and checkout: never the product's, nor the queue."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_config import Config, Refused  # noqa: E402
from guildery.service.verification import Verifier  # noqa: E402

REL = "1.3.14"
BR = f"release/{REL}"


def git(*args, cwd) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Heal(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        git("init", "-q", "--bare", "origin.git", cwd=root)
        self.co = root / "inklyne"
        git("clone", "-q", str(root / "origin.git"), str(self.co), cwd=root)
        (self.co / "app.txt").write_text("v1\n")
        git("add", "app.txt", cwd=self.co)
        git("commit", "-q", "-m", "main", cwd=self.co)
        git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=self.co)
        git("checkout", "-q", "-b", "work", cwd=self.co)
        (self.co / "feature.txt").write_text("feature\n")
        git("add", "feature.txt", cwd=self.co)
        git("commit", "-q", "-m", "feature (#2369)", cwd=self.co)
        git("push", "-q", "origin", f"HEAD:refs/heads/{BR}", cwd=self.co)
        git("checkout", "-q", "--detach", cwd=self.co)
        git("branch", "-q", "-D", "work", cwd=self.co)
        self.events = root / "memory/log/events"
        self.queue = root / "runtime/verify/queue"
        cfg = Config(home=root, state=root, inklyne=self.co, repo="o/inklyne", release_branch=BR, runtime=root / "runtime",
                     logs=root / "runtime/logs", inbox=root / "bridge/inbox", outbox=root / "bridge/outbox", auto_paths=(),
                     max_app_loc=0, max_total_loc=0, max_files=0, catalogue=root / "c.json", routine_runs=root / "r.jsonl")
        self.service = Verifier(cfg, github=FakeGithub("o/inklyne"), git=Git, store=StateStore(root), kick=lambda: None)
        self.wt = self.co / ".claude/worktrees" / f"release-{REL}"

    def prepare(self) -> str:
        """The sha the final make ci is queued on, its worktree prepared (a run already queued answers instead of
        preparing: the queue is emptied between two calls, as the worker would)."""
        for f in self.queue.glob("*.json"):
            f.unlink()
        return self.service.verify("release", REL).queued["sha"]

    def origin(self) -> str:
        return git("rev-parse", f"origin/{BR}", cwd=self.co)

    def rebase_origin(self) -> None:
        """main moves and the release is rebased on it, force-pushed (the tick's sync)."""
        git("fetch", "-q", "origin", cwd=self.co)
        git("checkout", "-q", "--detach", "origin/main", cwd=self.co)
        (self.co / "app.txt").write_text("v2\n")
        git("commit", "-q", "-am", "main moves", cwd=self.co)
        git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=self.co)
        git("cherry-pick", f"origin/{BR}", cwd=self.co)
        git("push", "-q", "-f", "origin", f"HEAD:refs/heads/{BR}", cwd=self.co)
        git("checkout", "-q", "--detach", cwd=self.co)

    def push_origin(self) -> None:
        """The Director pushes a commit onto the release, from elsewhere."""
        git("fetch", "-q", "origin", cwd=self.co)
        git("checkout", "-q", "--detach", f"origin/{BR}", cwd=self.co)
        (self.co / "fix.txt").write_text("director\n")
        git("add", "fix.txt", cwd=self.co)
        git("commit", "-q", "-m", "director's fix", cwd=self.co)
        git("push", "-q", "origin", f"HEAD:refs/heads/{BR}", cwd=self.co)
        git("checkout", "-q", "--detach", cwd=self.co)

    def hold(self) -> Path:
        """A straightening session's worktree on the release branch, at origin's head."""
        other = self.co / f".claude/worktrees/straighten-{REL}"
        git("worktree", "add", "-q", "--track", "-b", BR, str(other), f"origin/{BR}", cwd=self.co)
        return other

    def detached(self, wt: Path) -> bool:
        return subprocess.run(["git", "-C", str(wt), "symbolic-ref", "-q", "HEAD"]).returncode != 0

    def healed(self) -> list[dict]:
        return [json.loads(line) for f in sorted(self.events.glob("*.jsonl")) for line in f.read_text().splitlines()
                if json.loads(line)["kind"] == "verify.healed"]

    def test_diverged_without_local_commit_is_made_again(self):
        self.prepare()
        self.rebase_origin()
        self.assertEqual(self.prepare(), self.origin())
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.wt), BR)
        [ev] = self.healed()
        self.assertEqual(ev["version"], REL)
        self.assertIn("diverged", ev["why"])

    def test_dirty_without_local_commit_is_made_again(self):
        self.prepare()
        (self.wt / "app.txt").write_text("a reverse left staged\n")
        git("add", "app.txt", cwd=self.wt)
        (self.wt / "stray.txt").write_text("x\n")
        self.assertEqual(self.prepare(), self.origin())
        self.assertEqual(git("status", "--porcelain", cwd=self.wt), "")
        self.assertIn("dirty", self.healed()[0]["why"])

    def test_a_local_commit_is_refused_and_kept(self):
        self.prepare()
        (self.wt / "mine.txt").write_text("work\n")
        git("add", "mine.txt", cwd=self.wt)
        git("commit", "-q", "-m", "unpushed", cwd=self.wt)
        mine = git("rev-parse", "HEAD", cwd=self.wt)
        self.rebase_origin()   # diverged, and the commit is nowhere else
        with self.assertRaises(Refused):
            self.prepare()
        (self.wt / "more.txt").write_text("dirty too\n")
        with self.assertRaises(Refused):
            self.prepare()
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.wt), mine)
        self.assertTrue((self.wt / "more.txt").exists())
        self.assertEqual(self.healed(), [])

    def test_branch_held_by_a_clean_worktree_at_origin_is_detached(self):
        other = self.co / ".claude/worktrees/straighten-1.3.14"
        git("worktree", "add", "-q", "--track", "-b", BR, str(other), f"origin/{BR}", cwd=self.co)
        self.assertEqual(self.prepare(), self.origin())
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.wt), BR)
        self.assertEqual(git("rev-parse", "HEAD", cwd=other), self.origin())   # detached where it was
        self.assertNotEqual(subprocess.run(["git", "-C", str(other), "symbolic-ref", "-q", "HEAD"]).returncode, 0)
        self.assertIn("detached", self.healed()[0]["what"])

    def test_branch_held_by_a_dirty_worktree_is_refused(self):
        other = self.co / ".claude/worktrees/straighten-1.3.14"
        git("worktree", "add", "-q", "--track", "-b", BR, str(other), f"origin/{BR}", cwd=self.co)
        (other / "app.txt").write_text("in progress\n")
        with self.assertRaises(Refused):
            self.prepare()
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=other), BR)
        self.assertFalse(self.wt.exists())
        self.assertEqual(self.healed(), [])

    def test_branch_held_by_a_clean_worktree_behind_origin_is_detached(self):
        other = self.hold()
        was = git("rev-parse", "HEAD", cwd=other)
        self.push_origin()
        self.assertEqual(self.prepare(), self.origin())
        self.assertNotEqual(was, self.origin())
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.wt), BR)
        self.assertEqual(git("rev-parse", "HEAD", cwd=other), was)   # detached where it was
        self.assertTrue(self.detached(other))
        [ev] = self.healed()
        self.assertIn("detached", ev["what"])
        self.assertIn(was[:8], ev["what"])

    def test_branch_held_by_a_clean_worktree_origin_rewrote_is_detached(self):
        other = self.hold()
        was = git("rev-parse", "HEAD", cwd=other)
        self.rebase_origin()   # same patch, new commit: git cherry lists it with `-`
        self.assertEqual(self.prepare(), self.origin())
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.wt), BR)
        self.assertEqual(git("rev-parse", "HEAD", cwd=other), was)
        self.assertTrue(self.detached(other))
        whats = [ev["what"] for ev in self.healed()]
        self.assertIn("detached", whats[0])
        self.assertIn("made again from origin", whats[1])

    def test_branch_held_by_a_worktree_with_an_unpushed_commit_is_refused(self):
        other = self.hold()
        (other / "mine.txt").write_text("work\n")
        git("add", "mine.txt", cwd=other)
        git("commit", "-q", "-m", "unpushed", cwd=other)
        mine = git("rev-parse", "HEAD", cwd=other)
        self.push_origin()
        with self.assertRaises(Refused):
            self.prepare()
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=other), BR)
        self.assertEqual(git("rev-parse", "HEAD", cwd=other), mine)
        self.assertFalse(self.wt.exists())
        self.assertEqual(self.healed(), [])


if __name__ == "__main__":
    unittest.main()
