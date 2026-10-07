"""bin/guildery send (proposal 2026-10-07-d12): without --thread only the
governor's mailbox, the only one read, takes a message; any other agent is
refused (exit 2) and nothing is written, so no message is lost in an orphan
mailbox. --thread still reaches a department through the inbox."""
import json
import os
import subprocess
import unittest

from tests.support import ROOT, tmp_home


class Send(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": "ops"}, {"id": "product"}]}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def send(self, *args):
        return subprocess.run([str(ROOT / "bin/guildery"), "send", *args], env=self.env, capture_output=True, text=True)

    def test_other_agent_without_thread_refused(self):
        r = self.send("ops", "les idées A/B sont validées")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertIn("refused: nobody reads ops's mailbox", r.stderr)
        self.assertIn("--thread", r.stderr)
        self.assertIn("guildery tell", r.stderr)
        self.assertFalse((self.home / "runtime/mailboxes/ops").exists())
        self.assertEqual(list((self.home / "bridge/inbox").glob("*.md")), [])

    def test_governor_without_thread_dropped(self):
        r = self.send("governor", "budget relu")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = (self.home / "runtime/mailboxes/governor").glob("*.md")
        self.assertEqual(r.stdout.strip(), str(f))
        self.assertTrue(f.read_text().endswith("---\nbudget relu\n"))

    def test_department_with_thread_reaches_inbox(self):
        r = self.send("ops", "--thread", "proposal-x", "à relire")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = (self.home / "bridge/inbox").glob("*.md")
        text = f.read_text()
        self.assertIn("\nto: ops\n", text)
        self.assertIn("\nthread: proposal-x\n", text)
        self.assertTrue(text.endswith("---\nà relire\n"))
        self.assertFalse((self.home / "runtime/mailboxes/ops").exists())


if __name__ == "__main__":
    unittest.main()
