"""bin/console /api/pr « proof » (proposal 2026-10-08-d20): his « Preuve… » on a PR
card is a `preuve:` line read against the catalogue (refused outside it), kept
apart from his verdicts (an approve stands while he asks to see the PR), and,
like a question, sent in the card's conversation so the answer lands in its drawer."""
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class PrProof(unittest.TestCase):
    def setUp(self):
        self.home = home = tmp_home(self)
        for g, v in (("HOME", home), ("INBOX", home / "bridge/inbox"), ("OUTBOX", home / "bridge/outbox"),
                     ("LOG", home / "memory/log"), ("wake", lambda: None)):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def pr(self, **d) -> dict:
        mid = CONSOLE.act("/api/pr", {"pr": 2371, "release": "1.3.14"} | d)["id"]
        [m] = [m for m in CONSOLE.messages() if m["message_id"] == mid]
        return m

    def test_line_outside_catalogue_refused(self):
        for line in ("preuve: capture-magique", "preuve: planche · thèmes violet", "preuve: make-ci", "", "planche"):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "hors du catalogue"):
                CONSOLE.act("/api/pr", {"pr": 2371, "verdict": "proof", "proof": line})
        self.assertEqual(CONSOLE.messages(), [])

    def test_proof_never_replaces_verdict(self):
        self.pr(verdict="approve")
        m = self.pr(verdict="proof", proof="preuve: tests-verts, planche · thèmes sombre · appareils mobile, desktop")
        self.assertEqual(m["proof"], "preuve: tests-verts, planche · thèmes sombre · appareils mobile, desktop")
        verdicts, asks = CONSOLE.pr_verdicts(CONSOLE.messages())
        self.assertEqual(verdicts["2371"]["verdict"], "approve")
        self.assertEqual((asks["2371"]["line"], asks["2371"]["at"]), (m["proof"], m["at"]))
        self.pr(verdict="hold")   # a later verdict still counts, the request stays
        verdicts, asks = CONSOLE.pr_verdicts(CONSOLE.messages())
        self.assertEqual((verdicts["2371"]["verdict"], asks["2371"]["line"]), ("hold", m["proof"]))

    def test_card_thread_kept(self):
        for verdict, extra in (("proof", {"proof": "preuve: planche"}), ("question", {"note": "Can you show me ?"})):
            with self.subTest(verdict=verdict):
                m = self.pr(verdict=verdict, thread="pr-2371-20261008-173500", **extra)
                self.assertEqual((m["thread"], m["channel"]), ("pr-2371-20261008-173500", "console"))
                self.assertEqual(self.pr(verdict=verdict, thread="issue-2371", **extra)["thread"], "pr-2371")
                self.assertEqual(self.pr(verdict=verdict, thread="pr-2372", **extra)["thread"], "pr-2371")
        self.assertEqual(self.pr(verdict="approve", thread="pr-2371")["thread"], "dept-governor")   # a verdict stays in the main chat


if __name__ == "__main__":
    unittest.main()
