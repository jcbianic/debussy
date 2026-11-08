"""A governor conversation turn stopped by its budget cap (improve-2026-10-22-g1):
its messages stay in bridge/inbox/to-governor/, in the tick's seen list, so no
turn takes them again. When the run ends, the session module's aftermath
(service/_aftermath, `turn-cut`) leaves one mail in the governor's box naming
the session, the thread and those messages, so the next ops run gives the reply
the turn owed (governor.md § Ops runs).
Since proposal 2026-10-31-d14 the cap is Claude Code's (--max-budget-usd): its
stream-json result says it and the run records `budget_exceeded` from it.
(The reading of a Claude run's stream, its cost, turns, tokens and context, is
tests/guildery/test_run_reading.py's.)"""
import unittest

from tests.guildery.session_fixture import Case


class CutTurn(Case):
    def setUp(self):
        super().setUp()
        self.put("bridge/inbox/to-governor/20261022T120000-a.md",
                 "---\nfrom: director\nthread: card-x\nchannel: console\nmessage_id: 20261022T120000-a\n---\nRenomme-la.\n")
        self.put("bridge/inbox/to-governor/20261022T120100-b.md",
                 "---\nfrom: director\nthread: dept-governor\nmessage_id: 20261022T120100-b\n---\nEt la release ?\n")

    def cut(self, name="governor@card-x", role="governor", thread="card-x"):
        """A turn that Claude Code stopped at its cap; the governor's mails afterwards."""
        told = self.start(name, role=role, thread=thread, budget=5)
        self.end(told, cost=5.07, capped=True, rc=1, turns=9)
        return told, self.mails(pat="*-turn-cut-*.md")

    def test_cut_before_filing_leaves_one_mail(self):
        told, mails = self.cut()
        self.assertEqual(len(mails), 1)
        text = mails[0].read_text()
        self.assertIn("from: budget", text)
        self.assertIn(told.session[:8], text)
        self.assertIn("`card-x`", text)
        self.assertIn("bridge/inbox/to-governor/20261022T120000-a.md", text)
        self.assertIn("message_id: 20261022T120000-a, channel: console", text)
        self.assertNotIn("20261022T120100-b", text)   # another thread's message: not this turn's

    def test_the_cap_is_recorded_on_the_run(self):
        """Claude Code stopped the run at --max-budget-usd: the record says so."""
        told, mails = self.cut()
        v = self.svc.get(told.session)
        self.assertEqual((v.run.status, v.run.budget_exceeded, v.run.cost_usd), ("failed", 5.07, 5.07))
        self.assertTrue(v.result.startswith("Stopped: budget cap reached ($5.07 of $5)."), v.result)

    def test_no_mail_when_nothing_is_owed(self):
        cases = {"not cut": None, "a department's turn": ("dept-tech@card-x", "dept-tech", "card-x"),
                 "an ops run": ("governor", "governor", "")}
        for name, args in cases.items():
            with self.subTest(name):
                if args is None:
                    told = self.start("governor@card-y", role="governor", thread="card-y")
                    self.end(told, cost=0.1)
                    mails = self.mails(pat="*-turn-cut-*.md")
                else:
                    _, mails = self.cut(*args)
                self.assertEqual(mails, [])

    def test_no_mail_when_the_messages_were_filed_before_the_cut(self):
        # Cut after filing its messages: its reply came before the mv.
        (self.home / "bridge/inbox/processed").mkdir(parents=True)
        (self.home / "bridge/inbox/to-governor/20261022T120000-a.md").rename(self.home / "bridge/inbox/processed/20261022T120000-a.md")
        _, mails = self.cut()
        self.assertEqual(mails, [])


if __name__ == "__main__":
    unittest.main()
