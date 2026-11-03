"""bin/console /api/pr/diff (proposal 2026-10-06-d49): a PR's diff read from the
inklyne checkout, never GitHub. Open: its base's tip…its head, the head fetched
from pull/<n>/head when the checkout lacks it; merged: its merge commit against
its first parent. Files carry their status, a rename's old path, binary, and
each hunk line its old and new numbers."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_script, ice

CONSOLE = load_script("console")
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()


@ice
class PrDiff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """origin: release/1.0, PR #7's head only under refs/pull/7/head, its squash (#6) on release/1.0."""
        cls.tmp = tempfile.TemporaryDirectory(prefix="guildery-diff-")
        root = Path(cls.tmp.name)
        cls.origin, work = root / "origin.git", root / "work"
        git(root, "init", "-q", "--bare", str(cls.origin))
        git(root, "init", "-q", "-b", "release/1.0", str(work))
        (work / "a.txt").write_text("".join(f"line {i}\n" for i in range(1, 21)))
        (work / "old.txt").write_text("".join(f"keep {i}\n" for i in range(1, 11)))
        (work / "gone.txt").write_text("bye\n")
        git(work, "add", ".")
        git(work, "commit", "-qm", "base")
        git(work, "remote", "add", "origin", str(cls.origin))
        git(work, "switch", "-qc", "feat")
        lines = (work / "a.txt").read_text().splitlines(keepends=True)
        lines[9] = "<script>alert(1)</script>\n"   # line 10 replaced
        (work / "a.txt").write_text("".join(lines))
        git(work, "mv", "old.txt", "new.txt")
        (work / "new.txt").write_text((work / "new.txt").read_text() + "added\n")
        (work / "img.bin").write_bytes(bytes(range(256)))
        git(work, "rm", "-q", "gone.txt")
        git(work, "add", ".")
        git(work, "commit", "-qm", "feat")
        cls.head = git(work, "rev-parse", "HEAD")
        git(work, "push", "-q", "origin", "HEAD:refs/pull/7/head")   # pushed from elsewhere: no branch
        git(work, "switch", "-q", "release/1.0")
        git(work, "merge", "-q", "--squash", "feat")
        git(work, "commit", "-qm", "feat (#6)")
        cls.merge = git(work, "rev-parse", "HEAD")
        git(work, "push", "-q", "origin", "release/1.0")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):   # the checkout as the console's pass leaves it: origin/release/1.0, not #7's head
        tmp = tempfile.TemporaryDirectory(prefix="guildery-checkout-")
        self.addCleanup(tmp.cleanup)
        checkout = Path(tmp.name) / "c"
        git(tmp.name, "clone", "-q", "--no-local", str(self.origin), str(checkout))   # the refs' objects only
        rel = {"branch": "release/1.0", "prs": [
            {"number": 7, "state": "OPEN", "sha": self.head},
            {"number": 6, "state": "MERGED", "merge_sha": self.merge},
            {"number": 8, "state": "OPEN", "sha": "0" * 40}]}
        for p in (mock.patch.dict(CONSOLE.C, {"INKLYNE_DIR": str(checkout)}),
                  mock.patch.dict(CONSOLE.CACHE, {"gh": [rel]}), mock.patch.object(CONSOLE, "DIFF_CACHE", {})):
            p.start()
            self.addCleanup(p.stop)

    def files(self, n, ctx="3"):
        d = CONSOLE.pr_diff(n, ctx)
        self.assertNotIn("error", d)
        return {f["path"]: f for f in d["files"]}

    def test_open_pr_head_fetched_from_pull_ref(self):
        self.assertFalse(CONSOLE.git_has(self.head))
        fs = self.files(7)
        self.assertTrue(CONSOLE.git_has(self.head))
        self.assertEqual(CONSOLE.pr_diff(7, "3")["base"], "origin/release/1.0")
        self.assertEqual({p: (f["status"], f["previous"], f["binary"]) for p, f in fs.items()},
                         {"a.txt": ("M", None, False), "new.txt": ("R", "old.txt", False),
                          "img.bin": ("A", None, True), "gone.txt": ("D", None, False)})
        [h] = fs["a.txt"]["hunks"]
        self.assertTrue(h["header"].startswith("@@ -7,7 +7,7 @@"))
        changed = [(l["t"], l["old"], l["new"], l["text"]) for l in h["lines"] if l["t"] != " "]
        self.assertEqual(changed, [("-", 10, None, "line 10"), ("+", None, 10, "<script>alert(1)</script>")])
        self.assertEqual((h["lines"][-1]["old"], h["lines"][-1]["new"]), (13, 13))
        self.assertEqual((fs["new.txt"]["additions"], fs["new.txt"]["deletions"]), (1, 0))
        self.assertEqual(fs["img.bin"]["hunks"], [])

    def test_merged_pr_from_its_merge_commit(self):
        d = CONSOLE.pr_diff(6, "3")
        self.assertEqual((d["sha"], d["base"]), (self.merge, self.merge + "^1"))
        self.assertEqual(self.files(6).keys(), {"a.txt", "new.txt", "img.bin", "gone.txt"})

    def test_whole_file_context(self):
        [h] = self.files(7, "all")["a.txt"]["hunks"]
        self.assertEqual([l["new"] for l in h["lines"] if l["t"] != "-"], list(range(1, 21)))

    def test_head_nowhere_is_an_error(self):
        self.assertIn("absent du dépôt local", CONSOLE.pr_diff(8, "3")["error"])
        self.assertIn("absente", CONSOLE.pr_diff(99, "3")["error"])


if __name__ == "__main__":
    unittest.main()
