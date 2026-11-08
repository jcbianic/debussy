"""bin/serve-demo: the demo links the Director was sent keep working after the
server restarts (stable token, Director 2026-10-07), and a missing or empty
token never lets a request in."""
import os
import shutil
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

from pathlib import Path

from tests.support import ROOT, tmp_home


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServeDemo(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "bin").mkdir()
        (self.home / "bin/lib").mkdir()
        for name in ("lib/pyrun", "lib/python312"):   # what the launcher runs through
            shutil.copy2(ROOT / "bin" / name, self.home / "bin" / name)
        shutil.copy2(ROOT / "extensions/vpn/serve-demo", self.home / "bin/serve-demo")   # the launcher
        shutil.copytree(ROOT / "core/src", self.home / "src", ignore=shutil.ignore_patterns("__pycache__"))   # the guildery package it imports
        shutil.copytree(ROOT / "extensions/vpn/src", self.home / "extensions/vpn/src", ignore=shutil.ignore_patterns("__pycache__"))   # and the extension's
        review = self.home / "bridge/review"
        review.mkdir(parents=True)
        (review / "pr-1-demo.md").write_text("demo\n")
        (review / "sub").mkdir()
        (review / "sub/hidden.md").write_text("no\n")
        self.port = free_port()
        self.env = {"DEMO_PORT": str(self.port), "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": os.environ["HOME"]}
        self.token_file = self.home / "runtime/serve-demo.token"

    def run_script(self, *args) -> str:
        return subprocess.run([str(self.home / "bin/serve-demo"), *args], env=self.env,
                              capture_output=True, text=True, timeout=20, check=True).stdout

    def start(self):
        p = subprocess.Popen([str(self.home / "bin/serve-demo")], env=self.env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 5)
        self.addCleanup(p.terminate)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.1).close()
                return p
            except OSError:
                time.sleep(0.05)
        self.fail("serve-demo did not listen")

    def status(self, path: str) -> int:
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code

    def test_link_sent_before_a_restart_still_works(self):
        link = self.run_script("links", "pr-1").strip()
        token = link.rsplit("?t=", 1)[1]
        self.assertEqual(self.token_file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.run_script("links").strip(), link)   # same token, no prefix: every file
        first = self.start()
        self.assertEqual(self.status(f"/pr-1-demo.md?t={token}"), 200)
        first.terminate(); first.wait(5)
        self.start()
        self.assertEqual(self.status(f"/pr-1-demo.md?t={token}"), 200)
        self.assertEqual(self.status("/pr-1-demo.md"), 403)
        self.assertEqual(self.status(f"/pr-1-demo.md?t={token[:-1]}x"), 403)
        self.assertEqual(self.status(f"/sub/hidden.md?t={token}"), 404)

    def test_empty_token_file_is_replaced_never_trusted(self):
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text("\n")
        self.start()
        self.assertGreaterEqual(len(self.token_file.read_text().strip()), 16)
        self.assertEqual(self.status("/pr-1-demo.md"), 403)
        self.assertEqual(self.status("/pr-1-demo.md?t="), 403)


if __name__ == "__main__":
    unittest.main()
