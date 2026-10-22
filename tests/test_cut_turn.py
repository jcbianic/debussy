"""A governor conversation turn stopped by its budget cap (improve-2026-10-22-g1):
its messages stay in bridge/inbox/to-governor/, in the tick's seen list, so no
turn takes them again. bin/guildery _finish leaves one mail in the governor's
box naming the session, the thread and those messages, so the next ops run
gives the reply the turn owed (governor.md § Ops runs)."""
import json
import os
import subprocess
import unittest

from tests.support import ROOT, tmp_home

SID = "0123abcd-0000-4000-8000-0123456789ab"


class CutTurn(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        h = self.home
        (h / "runtime/logs").mkdir()
        (h / f"runtime/logs/{SID}.jsonl").write_text("")
        box = h / "bridge/inbox/to-governor"
        box.mkdir()
        (box / "20261022T120000-a.md").write_text(
            "---\nfrom: director\nthread: card-x\nchannel: console\nmessage_id: 20261022T120000-a\n---\nRenomme-la.\n")
        (box / "20261022T120100-b.md").write_text(
            "---\nfrom: director\nthread: dept-governor\nmessage_id: 20261022T120100-b\n---\nEt la release ?\n")
        # The followup tick bin/guildery runs for a governor run: dry, and stopped at step 3.
        (h / "operating/PAUSE").write_text("test\n")
        self.env = {**os.environ, "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "no-secrets.env"),
                    "GUILDERY_CACHE": str(h / "cache"), "PI_CODING_AGENT_DIR": str(h / "omp"),
                    "TICK_DRY_RUN": "1", "TZ": "UTC"}

    def finish(self, **rec) -> list:
        (self.home / f"runtime/sessions/{SID}.json").write_text(json.dumps(
            {"id": SID, "role": "governor", "agent": "omp", "thread": "card-x", "status": "running",
             "budget_usd": 5, "started_at": "2026-10-22T12:00:05+00:00", **rec}))
        r = subprocess.run([str(ROOT / "bin/guildery"), "_finish", SID, "143"], capture_output=True, text=True,
                           env=self.env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))

    def test_cut_before_filing_leaves_one_mail(self):
        mails = self.finish(budget_exceeded=5.13)
        self.assertEqual(len(mails), 1)
        text = mails[0].read_text()
        self.assertIn("from: budget", text)
        self.assertIn(SID[:8], text)
        self.assertIn("`card-x`", text)
        self.assertIn("bridge/inbox/to-governor/20261022T120000-a.md", text)
        self.assertIn("message_id: 20261022T120000-a, channel: console", text)
        self.assertNotIn("20261022T120100-b", text)   # another thread's message: not this turn's

    def test_no_mail_when_nothing_is_owed(self):
        cases = {"not cut": {}, "a department's turn": {"role": "dept-tech", "budget_exceeded": 5.13},
                 "an ops run": {"thread": None, "budget_exceeded": 5.13}}
        for name, rec in cases.items():
            with self.subTest(name):
                self.assertEqual(self.finish(**rec), [])
        # Cut after filing its messages: its reply came before the mv.
        (self.home / "bridge/inbox/to-governor/20261022T120000-a.md").rename(
            self.home / "bridge/inbox/processed/20261022T120000-a.md")
        self.assertEqual(self.finish(budget_exceeded=5.13), [])


if __name__ == "__main__":
    unittest.main()
