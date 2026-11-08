"""bin/sync against real git repositories in a temp dir (a bare origin, a clone as the home): the launcher, the
checks of what is pushed, the events. No network, no notification (the Director's notice is captured)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import sync as cli  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()


class Sync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.origin, self.home = root / "origin.git", root / "home"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.home)], check=True, capture_output=True)
        git(self.home, "checkout", "-q", "-B", "main")
        (self.home / "guildery.conf").write_text("")
        self.commit("first")
        git(self.home, "push", "-q", "origin", "main")
        self.told = []

    def commit(self, msg):
        (self.home / "f").write_text(msg)
        git(self.home, "add", "-A")
        git(self.home, "commit", "-q", "-m", msg)

    def sync(self, *args):
        return cli.main(list(args), home=self.home, tell=self.told.append)

    def kinds(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(line)["kind"] for line in f.read_text().splitlines()]
        return out

    def test_usage(self):
        self.assertEqual(self.sync("now"), 1)

    def test_nothing_to_push_writes_nothing(self):
        self.assertEqual(self.sync(), 0)
        self.assertEqual(self.kinds(), [])

    def test_pushes_main_from_the_home_or_one_of_its_worktrees(self):
        self.commit("second")
        wt = self.home / ".worktrees/x"
        git(self.home, "worktree", "add", "-q", str(wt), "-b", "x", "main")
        self.assertEqual(cli.main([], home=wt, tell=self.told.append), 0)
        self.assertEqual(git(self.origin, "rev-parse", "main"), git(self.home, "rev-parse", "main"))
        self.assertEqual(self.kinds(), ["sync.ok"])

    def test_a_diverged_origin_is_refused(self):
        self.commit("second")
        other = self.home.parent / "other"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True, capture_output=True)
        (other / "g").write_text("x")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "theirs")
        git(other, "push", "-q", "origin", "main")
        before = git(self.origin, "rev-parse", "main")
        self.assertEqual(self.sync(), 0)
        self.assertEqual(git(self.origin, "rev-parse", "main"), before)
        self.assertEqual(self.kinds(), ["sync.refused"])
        self.assertEqual(len(self.told), 1)

    def test_the_launcher_runs_it(self):
        r = subprocess.run([str(ROOT / "bin/sync"), "x"], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stderr.strip()), (1, "usage: bin/sync"))


if __name__ == "__main__":
    unittest.main()
