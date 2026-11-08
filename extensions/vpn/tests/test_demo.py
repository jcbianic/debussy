"""Demo: the stable token, the links, and which files may be served, on a throwaway home, no socket."""
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path[:0] = [str(ROOT / "core/src"), str(ROOT / "extensions/vpn/src")]

from guildery_vpn.demo import Demo  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        review = self.home / "bridge/review"
        (review / "sub").mkdir(parents=True)
        for name in ("pr-1-demo.md", "pr-2-demo.mp4", "serve.py"):
            (review / name).write_text("x")
        (review / "sub/hidden.md").write_text("no")
        self.demo = Demo(self.home, port=8904, ip=lambda: "10.0.0.5")
        self.token_file = self.home / "runtime/serve-demo.token"


class Token(Case):
    def test_made_once_private_and_kept_across_restarts(self):
        t = self.demo.token()
        self.assertGreaterEqual(len(t), 16)
        self.assertEqual(stat.S_IMODE(self.token_file.stat().st_mode), 0o600)
        self.assertEqual(Demo(self.home).token(), t)

    def test_an_empty_or_short_token_file_is_replaced_never_trusted(self):
        self.token_file.parent.mkdir(parents=True)
        for text in ("\n", "short\n"):
            self.token_file.write_text(text)
            t = Demo(self.home).token()
            self.assertGreaterEqual(len(t), 16)
            self.assertEqual(self.token_file.read_text().strip(), t)

    def test_only_the_secret_gets_in(self):
        t = self.demo.token()
        self.assertTrue(self.demo.allows(t))
        self.assertTrue(self.demo.allows("", t))   # the cookie
        self.assertFalse(self.demo.allows(""))
        self.assertFalse(self.demo.allows(t[:-1] + "x"))
        self.assertFalse(self.demo.allows("", ""))
        self.assertFalse(self.demo.allows("é"))   # not ASCII: refused, not a crash


class Files(Case):
    def test_links_name_every_served_file_or_those_with_a_prefix(self):
        t = self.demo.token()
        self.assertEqual(self.demo.links(["pr-2"]), [f"http://10.0.0.5:8904/pr-2-demo.mp4?t={t}"])
        self.assertEqual([l.split("?")[0].rsplit("/", 1)[1] for l in self.demo.links()], ["pr-1-demo.md", "pr-2-demo.mp4"])   # no .py, no folder

    def test_only_files_directly_in_the_folder_are_served(self):
        self.assertEqual(self.demo.file("/pr-1-demo.md"), (self.home / "bridge/review/pr-1-demo.md").resolve())
        for name in ("/sub/hidden.md", "/sub", "/../../guildery.conf", "/", "/missing"):
            self.assertIsNone(self.demo.file(name), name)


if __name__ == "__main__":
    unittest.main()
