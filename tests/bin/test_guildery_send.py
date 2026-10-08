"""bin/guildery send (proposal 2026-10-07-d12): without --thread only the
governor's mailbox, the only one read, takes a message; any other agent is
refused (exit 2) and nothing is written, so no message is lost in an orphan
mailbox. --thread still reaches a department through the inbox.
gov-<id> (chantier 3 of AIR, Director 2026-10-08): the governor's permanent
thread with a department, where only it writes, to that department, up to
GOV_THREAD_MAX messages a Paris day."""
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


class GovThread(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [
            {"id": "governor"}, {"id": "security"}, {"id": "tech"}]}))
        for sid, rec in (("gov1", {"role": "governor"}), ("sec1", {"role": "dept-security", "scope": {"dept": "security"}})):
            (self.home / f"runtime/sessions/{sid}.json").write_text(json.dumps({"id": sid, **rec}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}
        self.inbox = self.home / "bridge/inbox"

    def send(self, sid, *args):
        return subprocess.run([str(ROOT / "bin/guildery"), "send", *args], env=self.env | {"GUILDERY_SESSION_ID": sid},
                              capture_output=True, text=True)

    def test_department_to_department_without_thread_refused(self):
        r = self.send("sec1", "tech", "ton avis sur #12 ?")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused: nobody reads tech's mailbox", r.stderr)
        self.assertFalse((self.home / "runtime/mailboxes/tech").exists())
        self.assertEqual(list(self.inbox.glob("*.md")), [])

    def test_governor_asks_in_its_thread(self):
        r = self.send("gov1", "security", "--thread", "gov-security", "relis improve-x")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = self.inbox.glob("*.md")
        text = f.read_text()
        for line in ("from: governor", "to: security", "thread: gov-security", "channel: console"):
            self.assertIn(f"\n{line}\n", text)

    def test_only_the_governor_writes_there_to_that_department(self):
        for sid, to, thread in (("sec1", "tech", "gov-tech"), ("gov1", "tech", "gov-security"), ("", "security", "gov-security")):
            with self.subTest(sid=sid, to=to, thread=thread):
                r = self.send(sid, to, "--thread", thread, "à relire")
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("is the governor's thread with", r.stderr)
        self.assertEqual(list(self.inbox.glob("*.md")), [])

    def test_cap_counts_the_paris_day_only(self):
        cap = int(subprocess.run(["bash", "-c", f'. "{ROOT}/guildery.conf"; echo "$GOV_THREAD_MAX"'], env=self.env,
                                 capture_output=True, text=True, check=True).stdout)
        old = os.path.getmtime(self.home) - 3 * 86400
        for i in range(cap):   # three days ago: out of today's count
            p = self.inbox / f"processed/old-{i}.md"
            p.write_text("---\nfrom: governor\nthread: gov-security\n---\nhier\n")
            os.utime(p, (old, old))
        for i in range(cap - 1):
            (self.inbox / f"processed/today-{i}.md").write_text("---\nfrom: governor\nthread: gov-security\n---\naujourd'hui\n")
        r = self.send("gov1", "security", "--thread", "gov-security", "la dernière du jour")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.send("gov1", "security", "--thread", "gov-security", "une de trop")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(f"refused: {cap} agent messages in gov-security today (Paris) since the Director's last one (GOV_THREAD_MAX)", r.stderr)
        self.assertEqual(len(list(self.inbox.glob("*.md"))), 1)


if __name__ == "__main__":
    unittest.main()
