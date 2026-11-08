"""bin/notify (a launcher of guildery.api.cli.notify) in a throwaway tree: `bin/push` is a stand-in that keeps what it was
given, nothing leaves the machine. The message goes to the push and to the log line."""
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home


class Notify(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "bin/lib").mkdir(parents=True)
        for lib in ("pyrun", "python312"):
            shutil.copy(ROOT / "bin/lib" / lib, h / "bin/lib" / lib)
        shutil.copy(ROOT / "bin/notify", h / "bin/notify")
        shutil.copy(ROOT / "core/.python-version", h / ".python-version")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")
        (h / "src").symlink_to(ROOT / "core/src")
        (h / "bin/push").write_text('#!/bin/sh\ncat >> "$GUILDERY_HOME/push.in"\n')
        for p in (h / "bin/notify", h / "bin/push"):
            p.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_INSTANCE_CONF", "MODULES_OFF")} | {
            "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "absent.env"), "GUILDERY_CACHE": str(h / "absent/cache")}

    def notify(self, *args, stdin=None):
        return subprocess.run([str(self.home / "bin/notify"), *args], env=self.env, input=stdin, capture_output=True, text=True)

    def log(self):
        f = self.home / "runtime/logs/notify.log"
        return f.read_text() if f.exists() else ""

    def test_a_message_is_pushed_and_logged(self):
        r = self.notify("Bonjour")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / "push.in").read_text(), "Bonjour")
        self.assertIn("[notify:journal] Bonjour", self.log())

    def test_a_message_comes_from_stdin_with_its_frontmatter_kept_for_the_push_only(self):
        r = self.notify(stdin="---\nping: false\n---\nLa réponse\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ping: false", (self.home / "push.in").read_text())   # bin/push reads the same message and decides itself
        self.assertIn("[notify:journal] La réponse", self.log())
        self.assertNotIn("ping: false", self.log())


if __name__ == "__main__":
    unittest.main()
