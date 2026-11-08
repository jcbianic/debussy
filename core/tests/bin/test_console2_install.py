"""bin/console2 install: the build made in a worktree (core/console2/.output.new) becomes the live core/console2/.output, the previous one
kept as .output.old; no build, no change. (bin/land used to do this swap; a card's agent does it now, between the merge and the restart.)"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT


class Install(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="console2-install-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        (self.home / "core/bin").mkdir(parents=True)
        (self.home / "guildery.conf").write_text("")
        shutil.copy(ROOT / "core/bin/console2", self.home / "core/bin/console2")

    def build(self, tree: Path, text: str):
        out = tree / "core/console2/.output.new/server"
        out.mkdir(parents=True)
        (out / "index.mjs").write_text(text)

    def run_install(self, *args):
        return subprocess.run(["bash", str(self.home / "core/bin/console2"), "install", *args], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(self.tmp)})

    def live(self) -> str:
        return (self.home / "core/console2/.output/server/index.mjs").read_text()

    def test_a_worktree_build_replaces_the_live_one_and_keeps_the_old_one(self):
        wt = self.home / ".worktrees/improve-x"
        self.build(self.home, "live-1")
        self.assertEqual(self.run_install().returncode, 0)
        self.assertEqual(self.live(), "live-1")
        self.build(wt, "from-the-worktree")
        r = self.run_install(str(wt))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.live(), "from-the-worktree")
        self.assertEqual((self.home / "core/console2/.output.old/server/index.mjs").read_text(), "live-1")
        self.assertFalse((wt / "core/console2/.output.new").exists())

    def test_no_build_changes_nothing(self):
        self.build(self.home, "live-1")
        self.run_install()
        r = self.run_install(str(self.tmp / "nowhere"))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.live(), "live-1")


if __name__ == "__main__":
    unittest.main()
